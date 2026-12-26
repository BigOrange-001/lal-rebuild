"""Quality-aware roster bonds; definitions are shared with the AIR client."""
from __future__ import annotations

import copy
import hashlib
import itertools
from pathlib import Path
import json

PLAN = Path(__file__).resolve().parents[1] / 'config/reconstruction/bonds-1.0.4.json'
MAIN = ('hp', 'ap', 'de_ph', 'de_ma')
SECONDARY = ('hit', 'flee', 'crit', 'tough')
SKILL_SLOTS = {'skill': 10, 'leader_skill': 11, 'skillB': 13}


def extend_action_metadata(row):
    """Keep optional per-action metadata aligned after appended mechanics."""
    for key, default in (('actionTargetPolicies', None), ('actionTargetLocks', None),
                         ('actionTargetGroups', None), ('actionTargetMaxTargets', 1),
                         ('actionTargetPolicyArgs', None)):
        values = row.get(key)
        if isinstance(values, list):
            values.extend([default] * (len(row['skill']) - len(values)))


def candidates(cfg, profile, lineup=None):
    from mod_policy import channel_enabled
    teams = profile.get('team', [])
    index = int(profile.get('attrs', {}).get('team_num', 0))
    ids = list(lineup if lineup is not None else (teams[index] if 0 <= index < len(teams) else []))
    for node, value in profile.get('attrs', {}).get('dn', {}).items():
        definition = cfg.get('system_simple', {}).get('dn', {}).get(str(node), [])
        if len(definition) > 5 and definition[5] == 'all' and isinstance(value, list) and len(value) > 1 and int(value[0]) > 0:
            ids.append(value[1])
    return [str(profile['avatars'][iid].get('aid', iid)).split('|')[0]
            for iid in dict.fromkeys(i for i in ids if isinstance(i, str)) if iid in profile.get('avatars', {})
            and channel_enabled(cfg, str(profile['avatars'][iid].get('aid', iid)).split('|')[0], 'usage.destiny')]


def active_bonds(cfg, aid, aids):
    from mod_policy import channel_enabled
    if not channel_enabled(cfg, aid, 'usage.destiny'):
        return []
    aids = [a for a in aids if channel_enabled(cfg, a, 'usage.destiny')]
    family, quality = aid.rsplit('_', 1)
    quality = int(quality)
    result = []
    for bond in cfg.get('system_simple', {}).get('bonds_104', []):
        if family not in bond['families']:
            continue
        # Exactly matching quality, with only the explicitly permitted blue /
        # minimum-purple substitution. No orange/purple or skin/base bridging.
        levels = [quality] + ([4] if quality == 5 and bond['minimum_quality'][family] == 5 else [])
        for level in levels:
            required = [f'{member}_{5 if level == 4 and bond["minimum_quality"][member] == 5 else level}'
                        for member in bond['families']]
            if aid in required and all(member in aids for member in required):
                result.append(bond)
                break
    return result


def profile_bonds(cfg, profile, iid, *, hero_only=False):
    if hero_only:
        return []
    from squad_roster import hero_position
    position = hero_position(profile, iid)
    if position is None:
        return []
    lineup = profile['team'][position[0]]
    aid = str(profile['avatars'][iid].get('aid', iid)).split('|')[0]
    return active_bonds(cfg, aid, candidates(cfg, profile, lineup))


def apply_stats(stats, aid, bonds):
    family, quality = aid.rsplit('_', 1)
    for bond in bonds:
        benefit = bond['benefits'][family]
        rates = {**benefit.get('stats', {}), **benefit.get('stats_by_quality', {}).get(quality, {})}
        for key, rate in rates.items():
            stats[key] = int(round(float(stats[key]) * (1 + rate), 5))
        for key, amount in benefit.get('flat_by_quality', {}).get(quality, {}).items():
            stats[key] = int(stats.get(key, 0)) + amount


def skill_ids(cfg, aid, bonds):
    key = '|'.join(sorted(bond['id'] for bond in bonds if not bond.get('runtime_only')))
    simple = cfg.get('system_simple', {})
    variants = simple.get('bond_skill_variants_104', {}).get(aid, {}).get(key, {})
    sources = simple.get('bond_skill_sources_104', {}).get(aid, {})
    pl = cfg.get('avatar', {}).get(aid, {}).get('pl', [])
    # An explicit Mod skill replacement wins for that slot. Never overwrite it
    # with a variant generated from the pre-patch skill definition.
    return {field: sid for field, sid in variants.items()
            if len(pl) > SKILL_SLOTS[field]
            and sources.get(field) == pl[SKILL_SLOTS[field]]}


def _scale_skill(source, factor, *, passive=False):
    from skill_balance_overlay import _action_paths, _get, _set
    from captain_strength import _EXTRA_PATHS, _update_growth
    row = copy.deepcopy(source)
    paths = set()
    changes = {}
    from skill_balance_overlay import _pct
    from captain_strength import _update_text, _update_manual_text
    for index, action in enumerate(row.get('skill', [])):
        damage, _, defense = _action_paths(action)
        extras = [] if action[0] == 'push' else list(_EXTRA_PATHS.get(action[0], ()))
        if action[0] == 'mod_step' or action[0]=='manual_ability' and str(action[1]).startswith('skin2_'):
            from skill_output_104 import output_paths
            extras.extend(output_paths(action))
            # Bonds strengthen numeric buffs too; the global 80% output pass
            # intentionally excludes them and is not the bond magnitude map.
            if action[1] == 'buff':
                extras.extend((i,) for i in (5,6,7,18,19) if i < len(action))
        if action[0] == 'manual_ability' and str(action[1]).startswith('six_') and (passive or not str(action[1]).endswith('_p')):
            extras.extend((i,) for i in range(4, len(action)))
        if action[0] == 'cure' and row.get('sixStarExactHeal105') and len(action) == 4:
            extras.append((2,))
        if action[0] in ('heal_ap', 'heal_max_hp'):
            extras.append((1,))
        for path in set(damage + defense + extras):
            # Wild Growth adds a fixed 30% layer. Only its healing and impact scale with the bond.
            if action[:2] == ['manual_ability', 'six_ranged_lulu_c'] and path == (4,):
                continue
            before = _get(action,path)
            changes.setdefault(_pct(before),set()).add(_pct(before*factor))
            _set(action, path, before * factor)
            paths.add((index, *path))
    _update_growth(row, paths, factor)
    if not passive and any(a[0] == 'manual_ability' for a in row.get('skill', [])) and not row.get('skin_revision_v2_104'):
        row['manualDamageMultiplier'] = row.get('manualDamageMultiplier', 1) * factor
        row['manualEffectMultiplier'] = row.get('manualEffectMultiplier', 1) * factor
    kinds = [a[1] for a in row.get('skill',[]) if a[0]=='manual_ability']
    if kinds:
        from skill_description_104 import scale_manual_output_text
        scale_manual_output_text(row,kinds[0],factor,all_effects=True)
    else:
        _update_text(row,changes,set())
    return row


def apply_bonds_104(document):
    cfg = document.get('cfg', document)
    simple = cfg['system_simple']
    if simple.get('bonds_schema') == '1.0.4':
        return document
    plan = json.loads(PLAN.read_text('utf-8'))
    definitions = copy.deepcopy(plan['bonds'])
    heroes = cfg['avatar']
    variants = {}
    sources = {}
    from skill_bond_balance_106 import team_bonuses
    for bond in definitions:
        team_bonuses(bond)
        skins=set(simple.get('skin_hero_ids',[]))
        categories={any(a.startswith(family+'_') for a in skins) for family in bond['families']}
        if len(categories)>1:
            raise ValueError('Mixed ordinary/skin bond: '+bond['name'])
        bond['minimum_quality'] = {family: min(int(aid.rsplit('_', 1)[1]) for aid in heroes if aid.rsplit('_', 1)[0] == family)
                                   for family in bond['families']}
        count = len(bond['families'])
        for family, benefit in bond['benefits'].items():
            if 'secondary' in benefit:
                keys = benefit.pop('secondary')
                budget = {2: 6000, 3: 10000, 4: 15000, 5: 20000}[count]
                rows = {int(aid.rsplit('_', 1)[1]): row for aid, row in heroes.items() if aid.rsplit('_', 1)[0] == family}
                reference = rows.get(6, rows[max(rows)])['pl']
                reference_total = sum(float(reference[i]) for i in (0, 2, 4, 6))
                benefit['flat_by_quality'] = {}
                for quality, row in rows.items():
                    ratio = sum(float(row['pl'][i]) for i in (0, 2, 4, 6)) / max(1, reference_total)
                    total = round(budget * ratio)
                    benefit['flat_by_quality'][str(quality)] = {key: total // len(keys) + int(i < total % len(keys)) for i, key in enumerate(keys)}
    simple['bonds_104'] = definitions
    simple['purple_bonds'] = []
    for aid, hero in heroes.items():
        family = aid.rsplit('_', 1)[0]
        related = [b for b in definitions if family in b['families']]
        if not related:
            continue
        variants[aid] = {}
        slots = {'skill': 10, 'leader_skill': 11}
        if len(hero['pl']) > 13 and hero['pl'][13] and any(
                b['benefits'][family].get('passive_skill_rate') for b in related):
            slots['skillB'] = 13
        sources[aid] = {field: hero['pl'][slot] for field, slot in slots.items()}
        for count in range(1, len(related) + 1):
            for selected in itertools.combinations(related, count):
                key = '|'.join(sorted(b['id'] for b in selected))
                replacements = {}
                mechanics = [b for b in selected if b.get('focus') == family]
                strongest = max(mechanics, key=lambda b: (len(b['families']), b['id']), default=None)
                for field, slot in slots.items():
                    rate_key = 'passive_skill_rate' if field == 'skillB' else 'skill_rate'
                    factor = 1.0
                    for bond in selected:
                        factor *= 1 + bond['benefits'][family].get(rate_key, 0)
                    uses_mechanism = strongest and (slot == 10 or (slot == 11 and len(strongest['families']) >= 4))
                    source = cfg['skill'].get(hero['pl'][slot])
                    if not source:
                        continue
                    row = copy.deepcopy(source)
                    if uses_mechanism and source.get('skin_revision_v2_104'):
                        from skin_revision_104 import update_bond_mechanism
                        update_bond_mechanism(row,strongest,slot)
                    elif uses_mechanism:
                        mechanism = strongest['mechanism']['normal' if slot == 10 else 'captain']
                        if mechanism.get('replace'):
                            row['skill'] = copy.deepcopy(mechanism['actions'])
                            row['pl'] = copy.deepcopy(mechanism['pl'])
                            row['skillUp'] = copy.deepcopy(mechanism.get('upgrades'))
                            row.pop('skillUpPaths', None)
                            for attr in list(row):
                                if attr.startswith(('action', 'sixStar')) or attr == 'rankFixedPaths105' or attr in ('rankInfoTemplate', 'manualDamageMultiplier', 'manualEffectMultiplier', 'manualSummonPolicy', 'manualClonePolicy', 'captainSummonMultiplier', 'chainDot', 'modEffectSequence', 'modCondition', 'modPassiveTrigger', 'builtin_native_source_104'):
                                    row.pop(attr, None)
                            row['actionTargetPolicies'] = copy.deepcopy(mechanism['policies'])
                            row['actionTargetMaxTargets'] = copy.deepcopy(mechanism['caps'])
                            if mechanism.get('policy_args'):
                                row['actionTargetPolicyArgs'] = copy.deepcopy(mechanism['policy_args'])
                        else:
                            offset = len(row['skill'])
                            row['skill'].extend(copy.deepcopy(mechanism['actions']))
                            for attr, source_key, default in (('actionTargetPolicies', 'policies', None), ('actionTargetMaxTargets', 'caps', 1)):
                                values = list(row.get(attr) or [])
                                values.extend([default] * (offset - len(values)))
                                row[attr] = values + copy.deepcopy(mechanism[source_key])
                        row['name'] = mechanism['name']
                        row['info'] = ('' if mechanism.get('replace') else row.get('info', '') + '\n') + mechanism['info']
                        if mechanism.get('replace'):
                            row.pop('rankInfoTemplate', None)
                            row.pop('rankDisplayFactors104',None)
                        elif row.get('rankInfoTemplate'):
                            row['rankInfoTemplate'] += '\n'+mechanism['info']
                    if factor != 1:
                        row = _scale_skill(row, factor, passive=field == 'skillB')
                    if factor == 1 and not uses_mechanism:
                        continue
                    sid = 'S_7' + str(int(hashlib.sha256(f'{aid}:{key}:{slot}'.encode()).hexdigest()[:12], 16)) + '_' + aid.rsplit('_', 1)[1]
                    if sid in cfg['skill']:
                        raise ValueError('bond skill ID collision: ' + sid)
                    extend_action_metadata(row)
                    # Mechanism whitelist checks must still recognize native
                    # turret skills even when no manual policy is attached.
                    row['equipment_source_skill_104'] = source.get('equipment_source_skill_104', source['id'])
                    for policy_key in ('manualClonePolicy', 'manualSummonPolicy'):
                        if isinstance(row.get(policy_key), dict):
                            row['equipment_source_skill_104'] = row[policy_key]['skillId']
                            row[policy_key]['skillId'] = sid
                    row['id'] = sid
                    row['bond_power_rate_104'] = factor * (1 + {2:.25,3:.32,4:.44,5:.56}[len(strongest['families'])] if uses_mechanism else 1)
                    cfg['skill'][sid] = row
                    replacements[field] = sid
                variants[aid][key] = replacements
    simple['bond_skill_variants_104'] = variants
    simple['bond_skill_sources_104'] = sources
    simple['bonds_schema'] = '1.0.4'
    return document
