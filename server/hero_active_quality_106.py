"""Share final hero skills across rarities while retaining passive unlocks and true captains."""

import copy
import json
import re
from pathlib import Path

from captain_strength import _EXTRA_PATHS, _update_growth
from skill_balance_overlay import _action_paths, _get, _set


ORDINARY_CAPTAIN_RATE = 0.75
TRUE_PREFIXES = ('真-', '真·')
# Direct coefficients on manually implemented actions. Wukong uses the manual
# damage/effect multipliers instead of inline coefficients.
MANUAL_COEFFICIENTS = {
    'six_gangplank_c': (4,), 'six_yi_c': (4, 5), 'six_blitz_c': (4,),
    'six_akali_c': (4,), 'six_sona_c': (4, 5, 6), 'six_nami_c': (4, 5, 6),
}


def _captain_text(text):
    # Damage-based recovery and relative damage bonuses already act on the
    # reduced hit. Dynamic rank tokens read directly from the scaled actions.
    pattern = r'(?P<derived>本次伤害总量的|本次伤害提高)?(?P<pct>\d+(?:\.\d+)?)%|\{linear:(?P<linear>[\d.]+)\}'

    def scale(match):
        if match['derived']:
            return match[0]
        if match['linear']:
            return '{linear:' + str(round(float(match['linear']) * ORDINARY_CAPTAIN_RATE, 10)) + '}'
        return f"{float(match['pct']) * ORDINARY_CAPTAIN_RATE:.2f}".rstrip('0').rstrip('.') + '%'

    return re.sub(pattern, scale, text)


def _ordinary_captain(skills, source_id, sid):
    source = skills[source_id]
    row = copy.deepcopy(source)
    row.update(id=sid, name=source['name'][2:], captainMagnitude106=ORDINARY_CAPTAIN_RATE,
               equipment_source_skill_104=source.get('equipment_source_skill_104') or source_id)
    scaled = set()
    for index, action in enumerate(row['skill']):
        kind = action[0]
        damage, _, defense = _action_paths(action)
        paths = set(damage + defense) | set(_EXTRA_PATHS.get(kind, ()))
        if kind == 'push':
            paths.discard((1,))
        if kind == 'manual_ability':
            if action[1].startswith('six_'):
                paths.update((k,) for k in MANUAL_COEFFICIENTS[action[1]])
            else:
                for setting in ('manualDamageMultiplier', 'manualEffectMultiplier'):
                    row[setting] = row.get(setting, 1) * ORDINARY_CAPTAIN_RATE
                    growth = row.get('rankSettingGrowth104', {}).get(setting)
                    if growth:
                        row['rankSettingGrowth104'][setting] = [value * ORDINARY_CAPTAIN_RATE for value in growth]
        for path in paths:
            _set(action, path, _get(action, path) * ORDINARY_CAPTAIN_RATE)
            scaled.add((index, *path))
    _update_growth(row, scaled, ORDINARY_CAPTAIN_RATE)
    for key in ('info', 'rankInfoTemplate'):
        if row.get(key):
            row[key] = _captain_text(row[key])
    template = row.get('rankInfoTemplate')
    if template:
        # Render from the coefficients, so a rounded six-star tooltip never
        # supplies the input to the ordinary captain calculation (e.g. Ezreal's third hit).
        def rank_value(match):
            kind, action, position = match.groups()
            value = row['skill'][int(action)][int(position)]
            if kind == 'flat':
                return str(round(value))
            percent = value * 100
            return f'{percent:.2f}'.rstrip('0').rstrip('.') + '%'

        description = re.sub(r'\{(rank|flat):(\d+):(\d+)\}', rank_value, template)
        row['info'] = re.sub(r'\{linear:([\d.]+)\}',
                             lambda m: f'{float(m[1]):.2f}'.rstrip('0').rstrip('.') + '%', description)
    skills[sid] = row
    return sid


SLOTS = {'skill': 10, 'leader_skill': 11, 'skillB': 13}


def load_skill_bindings():
    path = Path(__file__).resolve().parents[1] / 'config/reconstruction/hero-skill-bindings-106.json'
    return json.loads(path.read_text(encoding='utf-8-sig'))


def remove_legacy_passive_slots(cfg, removed):
    # Preserve the original unlocks. A new passive on the same card is valid.
    for aid, old_skill in removed.items():
        panel = cfg['avatar'].get(aid, {}).get('pl', ())
        if len(panel) > 13 and panel[13] == old_skill:
            panel[13] = None


def bind_skill_effects(cfg, effects):
    skills, simple = cfg['skill'], cfg['system_simple']
    # Only the art lookup uses the template card. Combat events belong to
    # skill definitions, including skills not currently in any hero's slots.
    for aid, card in cfg['avatar'].items():
        if aid.startswith('A_1') and aid.endswith('_6') and len(aid) == 8:
            for sid in card['pl'][10:12]:
                if sid in skills:
                    skills[sid]['castArt106'] = int(aid[2:6])
    for sid, key in effects.items():
        if sid in skills and skills[sid]['skill'][0][0] != 'manual_ability':
            skills[sid]['battleEffect106'] = key

    def inherit(source, row):
        if source in skills:
            for key in ('battleEffect106', 'castArt106'):
                if key in skills[source]:
                    row[key] = skills[source][key]

    # Process equipment first, since relics can copy an equipment variant.
    for variants in simple['equipment_skill_variants_104'].values():
        for source, copies in variants.items():
            for sid in copies.values():
                inherit(source, skills[sid])
    for row in skills.values():
        if 'relic_source_skill' in row:
            inherit(row['relic_source_skill'], row)


def synchronize_hero_kits(document):
    cfg = document['cfg']
    avatars, skills, simple = cfg['avatar'], cfg['skill'], cfg['system_simple']
    sources = simple['bond_skill_sources_104']
    variants = simple['bond_skill_variants_104']

    def ordinary_copy(original, key):
        # Keep the existing ordinary captain IDs for saves and equipment data.
        sid = f'S_9894{key}_5'
        if sid not in skills:
            _ordinary_captain(skills, original, sid)
        return sid

    for low, card in avatars.items():
        family, _, quality = low.rpartition('_')
        high = family + '_6'
        if quality not in ('1', '2', '3', '4', '5') or not family.startswith('A_1') or high not in avatars:
            continue
        template = avatars[high]
        if template.get('development_status_105') == 'abandoned':
            continue
        panel, final = card['pl'], template['pl']
        if not final[10] or not final[11]:
            continue
        for key in ('ranged_skill', 'tipTerms105'):
            if key in template:
                card[key] = copy.deepcopy(template[key])
            else:
                card.pop(key, None)
        ordinary = (skills[final[11]]['name'].startswith(TRUE_PREFIXES)
                    and not skills[panel[11]]['name'].startswith(TRUE_PREFIXES))
        panel[10:12] = final[10:12]
        if ordinary:
            panel[11] = ordinary_copy(final[11], family[2:])
        if len(panel) > 13 and panel[13] and len(final) > 13 and final[13]:
            panel[13] = final[13]
            card['skill_diff'] = template.get('skill_diff', 0)

        # A variant is valid only for the original skill it was authored for.
        if low not in sources and high not in sources:
            continue
        current = sources.get(high, {})
        active = {field: panel[i] for field, i in SLOTS.items()
                  if i < len(panel) and panel[i] and current.get(field) == final[i]}
        sources[low] = active
        merged = {}
        for key in sorted(variants.get(low, {}).keys() | variants.get(high, {}).keys()):
            replacements = variants.get(high, {}).get(key, {})
            selected = {k: v for k, v in replacements.items() if k in active}
            captain = selected.get('leader_skill')
            if ordinary and captain and skills[captain]['name'].startswith(TRUE_PREFIXES):
                selected['leader_skill'] = ordinary_copy(captain, captain.split('_')[1])
            merged[key] = selected
        variants[low] = merged
