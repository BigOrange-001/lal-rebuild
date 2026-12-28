"""Reference execution for Champion Camille and Golden Rain."""

from mod_policy import base_aid
from new_skin_bonds_104 import equipment_mechanic_value, mechanic_value
from rune_wars_volibear_battle import unstoppable

WILD = 'camille_wild'


def kit_action(unit, slot, ability):
    for action in (unit.get(slot) or {}).get('skills', ()):
        if action[:2] == ['manual_ability', 'champion_camille_' + ability]:
            return action
    return None


def trigger_fmvp(battle, unit, before):
    action = kit_action(unit, 'skillB', 'fmvp')
    if not action or battle._buff(unit, WILD) is not None:
        return
    if unit.get('_camille_fmvp_fired') and unit.get('_skill_cd_b', -1) >= 0:
        return
    health = unit['hp_max']
    threshold, shield, turns, charges = action[4:8]
    if not before > health * threshold >= unit['hp'] > 0:
        return
    unit['_camille_fmvp_fired'] = True
    unit['_skill_cd_b'] = unit['skillB']['pl'][1]
    battle._add_buff(unit, 'purify', 0, charges)
    battle._add_buff(unit, 'bless', turns, 1)
    shield_ratio = equipment_mechanic_value(battle._config, unit, 'camille_fmvp_shield_ratio', shield)
    battle._add_buff(unit, 'shield', turns, int(health * shield_ratio), source=unit)
    return True


def summit_rain(battle, unit):
    if unit['hp'] <= 0 or not mechanic_value(battle._config, unit, 'summit_fmvp_rain'):
        return
    # Just one trophy responds, without consuming its regular action.
    trophies = (ally for ally in unit.get('_team', ()) if ally['hp'] > 0
                and not battle._buff(ally, WILD) and kit_action(ally, 'skill', 'rain'))
    trophy = min(trophies, key=lambda ally: ally['hp'] / ally['hp_max'], default=None)
    if trophy:
        execute(battle, trophy, 'rain', kit_action(trophy, 'skill', 'rain'))


def execute(battle, owner, ability, action):
    if ability == 'fmvp':
        return False
    if ability == 'rain':
        champion, ratio, charges = action[4:7]
        allies = owner.get('_team', ())
        for target in (owner, *(unit for unit in allies if unit is not owner and
                                base_aid(battle._config, unit['aid']) == champion)):
            if target['hp'] > 0:
                battle._injured(target, int(target['hp_max'] * ratio), 4, source=owner, fixed_recovery=True)
                battle._add_buff(target, 'purify', 0, charges)
                if target is not owner:
                    strong = mechanic_value(battle._config, target, 'camille_rain_strong', 0)
                    if strong > 0:
                        battle._add_buff(target, 'strong', 1, strong, source=owner)
        battle._add_buff(owner, 'bless', 0)
        return True

    if battle._rooted(owner):
        return False
    foes = battle.opponents(owner)
    if not foes:
        return False
    if ability == 'smite':
        allies = owner.get('_team') or (battle.a if battle._team_number(owner) == 1 else battle.b)
        solo = not any(unit is not owner and unit.get('hp', 0) > 0 and unit.get('line') == owner['line']
                       for unit in allies)
        pool = [unit for unit in foes if unit['line'] == owner['line']] if solo else foes
        if not pool:
            return False
        heroes = [unit for unit in pool if battle._get_type(unit) == 1 and not battle._buff(unit, 'summon')]
        target = max(heroes or pool, key=lambda unit: unit['hp_max'])
        ratio, turns, forms = action[4:7]
        battle._add_buff(target, WILD, turns)
        if battle._buff(target, WILD) is not None:
            battle.state(target).pop('channel', None)
            battle.six_next_interrupt(target)
            target['_camille_wild_card'] = forms.get(target['aid'].rsplit('_', 1)[-1])
        battle.dash(owner, target)
        battle._fixed_true_damage(owner, target, target['hp_max'] * ratio)
        return True

    trophy_aid, p_atk, p_hp, t_atk, t_hp, radius, extra, stun, lifetime = action[4:13]
    heroes = [unit for unit in foes if battle._get_type(unit) == 1 and not battle._buff(unit, 'summon')]
    if owner.get('battle_form') == 'spec2':
        heroes = [h for h in heroes if h['line'] == owner['line']]
        if not heroes:
            return False
    target = max(heroes or foes, key=battle._get_damage)
    original_pos = owner['pos']
    trophy_life = int(mechanic_value(battle._config, owner, 'camille_trophy_lifetime', lifetime))
    trophy = battle._spawn_summon(owner, trophy_aid, 1, trophy_life, bounded=True, skill_level=1)
    if trophy is None:
        return False
    trophy['_skill_cd'] = trophy['skill']['pl'][0]
    trophy['pos'] = original_pos
    trophy['ap'] = trophy['range'] = 0
    trophy['new_4attrs'] = dict.fromkeys(('hit', 'flee', 'crit', 'tough'), 0)
    trophy.pop('_equip_reduction', None)
    panel = battle._summon_panel_snapshot(owner)
    trophy['hp'] = trophy['hp_max'] = panel['hp_max']
    trophy['de_ph'], trophy['de_ma'] = panel['de_ph'], panel['de_ma']
    enemy_side = battle._team_number(target)
    toward_owner = 1 if enemy_side == 2 else -1
    lane = [unit for unit in foes if unit['line'] == target['line']]
    front = max(lane, key=lambda unit: unit['pos'] * toward_owner)
    # Approach from in front of the existing front rank, leaving space for
    # the pull to respect the opposing formation's native movement clamp.
    if not battle._reline(owner, target['line'], front['pos'] + toward_owner * 250):
        return True
    if front is not target and not battle._buff(target, 'purify') and not unstoppable(battle, target):
        battle._reline(target, target['line'], front['pos'] + toward_owner * 125, forced=True)
    battle.control(owner, target, 'stun', stun)
    nearby = sorted((unit for unit in lane if unit is not target and abs(unit['pos'] - target['pos']) <= radius),
                    key=lambda unit: abs(unit['pos'] - target['pos']))
    targets = [target] if owner.get("battle_form") == "spec1" else [target, *nearby[:extra]]
    for kind, attack_ratio, health_ratio in ((1, p_atk, p_hp), (3, t_atk, t_hp)):
        if kind == 3 and owner.get('battle_form') == 'spec2':
            for ally in owner['_team']:
                if owner['hp'] > 0 and ally['hp'] > 0 and ally['line'] == owner['line']:
                    battle.ranged_shield(owner, ally, owner['hp_max'] * action[13])
            break
        for victim in targets:
            if owner['hp'] > 0 and victim['hp'] > 0:
                if attack_ratio > 0:
                    battle.hit(owner, victim, attack_ratio, kind)
                if owner['hp'] > 0 and victim['hp'] > 0 and health_ratio > 0:
                    # Percentage-HP damage cannot crit unless explicitly declared.
                    hp_ratio = victim['hp_max'] * health_ratio / max(1, battle._get_damage(owner))
                    battle.hit(owner, victim, hp_ratio, kind, no_crit=True)
    return True
