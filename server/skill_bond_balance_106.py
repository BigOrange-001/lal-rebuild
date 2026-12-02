"""Amplify the magnitude contributed by a bond before generating combined skill rows."""
import re


GAIN = 1.6
# Positions holding the magnitude of a newly added action. Counts, status durations
# and target selection remain discrete. A replaced kit has no common base coefficient.
EXTRA_MAGNITUDES = {
    'damage': (1,), 'burn': (1,), 'caster_hp_shield': (1,), 'caster_ap_shield': (1,),
    'caster_hp_heal': (1,), 'heal_ap': (1,), 'cure': (1,), 'steel': (1,),
    'sunder_percent': (1, 3), 'weak_percent': (1, 3),
    'purify': (), 'dispel_good': (),
}


def amplify(value):
    return round(value * GAIN, 14)


def percent(value):
    return f'{value*100:.2f}'.rstrip('0').rstrip('.')+'%'


def amplify_extra(actions, info):
    for action in actions:
        for index in EXTRA_MAGNITUDES[action[0]]:
            action[index] = amplify(action[index])
    return re.sub(r'([0-9.]+)%', lambda m: percent(amplify(float(m[1])/100)), info)


def team_bonuses(bond):
    for benefit in bond['benefits'].values():
        for key in ('skill_rate', 'passive_skill_rate'):
            if key in benefit:
                benefit[key] = amplify(benefit[key])
    for mechanic in bond.get('mechanism', {}).values():
        if not mechanic.get('replace'):
            mechanic['info'] = amplify_extra(mechanic['actions'], mechanic['info'])


def equipment_bonus(effect):
    if effect['kind'] == 'exclusive':
        effect['info'] = amplify_extra([effect['action']], effect['info'])
        return
    for row in (effect, *effect.get('reworks', {}).values()):
        for key in ('strength', 'skill_budget', 'power_budget'):
            if key in row:
                row[key] = amplify(row[key])
        if row.get('strength',effect['strength']) and not row.get('six_star_component_removed'):
            rate = row.get('strength', effect['strength'])
            row['info'] = re.sub(r'提高[0-9.]+%', '提高'+percent(rate), row['info'])
