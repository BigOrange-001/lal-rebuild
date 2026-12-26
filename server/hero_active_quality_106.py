"""Bind playable five-star heroes to the final six-star active skills and bond variants."""

import copy
import re

from captain_strength import _EXTRA_PATHS, _update_growth
from panel_balance_106 import ROLES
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
        # supplies the input to the five-star calculation (e.g. Ezreal's third hit).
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


def active_kit_quality(aid):
    """Resolve active-skill tier without changing the unit's actual star or attributes."""
    if isinstance(aid, str) and len(aid) == 8 and aid.startswith('A_') and aid[2:6].isdigit():
        if aid[-2:] == '_5' and int(aid[2:6]) in ROLES:
            return '6'
    return str(aid).rsplit('_', 1)[-1]


def synchronize_five_star_kits(document):
    cfg = document['cfg']
    avatars, skills, simple = cfg['avatar'], cfg['skill'], cfg['system_simple']
    sources = simple['bond_skill_sources_104']
    variants = simple['bond_skill_variants_104']
    for number in ROLES:
        low, high = f'A_{number}_5', f'A_{number}_6'
        if low not in avatars or high not in avatars or avatars[high].get('development_status_105') == 'abandoned':
            continue
        five, six = avatars[low]['pl'], avatars[high]['pl']
        avatars[low]['activeKitQuality106'] = 6
        if 'ranged_skill' in avatars[high]:
            avatars[low]['ranged_skill'] = avatars[high]['ranged_skill']
        old_name = skills[five[11]]['name']
        five[10:12] = six[10:12]
        captain = skills[six[11]]
        ordinary = captain['name'].startswith(TRUE_PREFIXES) and not old_name.startswith(TRUE_PREFIXES)
        if ordinary:
            five[11] = _ordinary_captain(skills, six[11], f'S_9894{number}_5')
        # Match the six-star resolver's source check. A later replacement may
        # have invalidated a generated variant on the six-star hero as well.
        current = sources.get(high, {})
        active = {field: five[slot] for field, slot in (('skill', 10), ('leader_skill', 11))
                  if current.get(field) == six[slot]}
        if low in sources or high in sources:
            old_sources = sources.get(low, {})
            old_variants = variants.get(low, {})
            sources[low] = {**old_sources, **active}
            merged = {}
            for bond in sorted(old_variants.keys() | variants.get(high, {}).keys()):
                row = old_variants.get(bond, {})
                kept = {'skillB': row['skillB']} if 'skillB' in row else {}
                replacements = variants.get(high, {}).get(bond, {})
                selected = {k: v for k, v in replacements.items() if k in active}
                variant = selected.get('leader_skill')
                if ordinary and variant and skills[variant]['name'].startswith(TRUE_PREFIXES):
                    sid = f"S_9894{variant.split('_')[1]}_5"
                    if sid not in skills:
                        _ordinary_captain(skills, variant, sid)
                    selected['leader_skill'] = sid
                merged[bond] = {**kept, **selected}
            variants[low] = merged
