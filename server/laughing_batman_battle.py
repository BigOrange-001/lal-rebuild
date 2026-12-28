"""Ranked attacks, damage ledger and summon behavior for Laughing Batman."""

from rune_wars_volibear_battle import blocks_shield
from new_skin_bonds_104 import equipment_mechanic_value, mechanic_value


def armor(unit):
    actions = ((unit or {}).get('skillB') or {}).get('skills') or ()
    return actions[0] if actions and actions[0][:2] == ['manual_ability', 'laughing_batman_armor'] else None


def secondary(battle, owner, amount):
    action = armor(owner)
    return amount * action[4] if action and not battle._buff(owner, 'camille_wild') else amount


def defense(battle, owner, value):
    action = armor(owner)
    if not action or battle._buff(owner, 'camille_wild'):
        return value
    bonus = action[11] * (2 if owner['hp'] < owner['hp_max'] * action[12] else 1)
    return int(value * (1 + bonus))


def shield_at_turn_start(battle, owner):
    if not (action := armor(owner)) or battle._buff(owner, 'camille_wild') or blocks_shield(battle, owner):
        return
    if battle._buff(owner, 'evil'):
        battle._remove_buff(owner, 'evil')
        return
    from battle_engine import _Buff
    shield_ratio = equipment_mechanic_value(battle._config, owner, 'batman_shield_ratio', action[5])
    owner.setdefault('_buffs', {})['laughing_batman_shield'] = _Buff(
        'shield', 1, int(owner['hp_max'] * shield_ratio), owner)


def record_damage(battle, source, target, taken):
    if not taken:
        return
    if source is not None and battle._team_number(source) != battle._team_number(target):
        source['_laughing_batman_damage_dealt'] = source.get('_laughing_batman_damage_dealt', 0) + taken
    if action := armor(target):
        target['_laughing_batman_damage_taken'] = min(
            int(target['hp_max'] * action[6]), target.get('_laughing_batman_damage_taken', 0) + taken)


def before_action(battle, owner):
    if not (action := armor(owner)) or battle._buff(owner, 'camille_wild'):
        return
    recorded = owner.pop('_laughing_batman_damage_taken', 0)
    amount = int(recorded * action[7])
    tick = int(recorded * action[10])
    if not amount and not tick:
        return
    heroes = (unit for unit in battle.opponents(owner) if battle.hero(unit))
    targets = sorted(heroes, key=lambda unit: (-unit.get('_laughing_batman_damage_dealt', 0),
                                              battle.state(unit)['index']))[:1 if owner.get('battle_form') == 'spec1' else 2]
    for target in targets:
        if owner['hp'] <= 0:
            break
        if amount:
            battle._injured(target, amount, 3, source=owner, derived=True)
        if target['hp'] > 0:
            if owner.get('battle_form') == 'spec2':
                battle.ranged_status(owner, target, 'weak', 1, .5)
                continue
            for _ in range(action[8]):
                battle._add_buff(target, 'curse', 0, 1, source=owner)
            for kind, damage_type in (('poison', 6), ('burn', 7)):
                battle._add_manual_skill_dot(target, 'laughing_batman_armor', kind, tick,
                                             0, action[9], owner, damage_type, True)


def uses_ability(owner, ability):
    actions = (owner.get('skill') or {}).get('skills') or ()
    return bool(actions and actions[0][:2] == ['manual_ability', 'laughing_batman_' + ability])


def execute(battle, owner, kind, action):
    foes = battle.opponents(owner)
    lane = [target for target in foes if target['line'] == owner['line']]
    if kind == 'grenade':
        coefficient, reduction, sunder, poison, duration, ticks = action[4:10]
        direction = 1 if battle._team_number(owner) == 2 else -1
        rear = {}
        for target in foes:
            current = rear.get(target['line'])
            if current is None or direction * target['pos'] > direction * current['pos']:
                rear[target['line']] = target
        for target in (rear[line_id] for line_id in sorted(rear)):
            if battle.hit(owner, target, coefficient, 3) and target['hp'] > 0:
                heal_turns = int(mechanic_value(battle._config, owner, 'batman_heal_cut_turns', duration))
                target['_laughing_batman_heal_cut'] = target.get('_mod_owner_turn', 0) + heal_turns, reduction
                battle._add_buff(target, 'sunder', duration, sunder, source=owner)
                battle._add_manual_skill_dot(target, 'laughing_batman_grenade', 'poison',
                                             battle._get_damage(owner) * poison, 0, ticks, owner, 6, True)
        return bool(rear)
    if kind == 'car':
        coefficient, scale, lifetime, aid = action[4:8]
        bat_scale = mechanic_value(battle._config, owner, 'batman_bat_scale', scale)
        for target in lane:
            battle.hit(owner, target, coefficient, 1)
        lanes = sorted({target['line'] for target in battle.opponents(owner)})[:3]
        if not lanes:
            return True
        # The simulator has no lane winners. Use remaining enemies to identify fighting lanes.
        fill_lane = min(lanes, key=lambda line_id: abs(line_id - owner['line']))
        lanes.extend([fill_lane] * (3 - len(lanes)))
        for line_id in lanes:
            bat = battle._spawn_summon(owner, aid, bat_scale, lifetime, skill_level=1,
                                       position_anchor={'line': line_id, 'pos': owner['pos']})
            if bat is not None:
                bat['_skill_cd'] = bat['skill']['pl'][0]
        return True
    if kind == 'explosion' and lane and not battle._rooted(owner):
        flat, duration, radius, coefficient = action[4:8]
        team = battle._team_number(owner)
        front = max(lane, key=lambda target: target['pos'] * (1 if team == 1 else -1))
        for ally in owner['_team']:
            if ally['hp'] > 0 and ally['line'] == owner['line']:
                for buff in ('critup', 'hitup'):
                    battle._add_buff(ally, buff, duration, flat, source=owner)
        battle.dash(owner, front)
        for target in battle.enemies(owner, radius, center=front, maximum=-1):
            battle.hit(owner, target, coefficient, 2)
        owner['hp'] = 0
        battle.death(owner)
        return True
    return False
