"""Empyrean Varus's combat state. A chain cast owns its frontier and visited set."""

from champion_kaisa_battle import _add_purify
from new_skin_bonds_104 import equipment_mechanic_value, mechanic_value


def has_passive(unit):
    actions = (unit.get('skillB') or {}).get('skills') or []
    return bool(actions and actions[0][:2] == ['manual_ability', 'empyrean_judgment'])


def foes(battle, owner):
    roster = battle.b if battle._team_number(owner) == 1 else battle.a
    return [unit for unit in roster if unit['hp'] > 0]


def nearest(battle, units, origin):
    def distance(unit):
        return ((unit['pos'] - origin['pos']) ** 2 + (300 * (unit['line'] - origin['line'])) ** 2,
                battle.state(unit)['index'])
    return sorted(units, key=distance)


def mark(battle, owner, target):
    if not has_passive(owner):
        return
    if owner.get('skill'):
        owner.setdefault('_skill_cd', owner['skill']['pl'][0])
        battle.ranged_cd(owner, '_skill_cd', 1)
    if target['hp'] <= 0:
        return
    marks = battle.state(target).setdefault('empyrean_marks', [])
    if len(marks) < 3:
        marks.append(owner)


def defense(battle, unit, value, magic):
    state = battle.state(unit)
    if state.get('empyrean_channel'):
        value = int(value * 1.5)
    if magic and state.get('empyrean_marks'):
        reduction = sum(battle._get_damage(owner) * .16 for owner in state['empyrean_marks'])
        value -= int(min(max(0, value) * .9, reduction))
    return value


def after_damage(battle, source, target, taken, killed):
    state = battle.state(target)
    if taken and source and battle._team_number(source) != battle._team_number(target) and has_passive(source):
        state.setdefault('empyrean_contributors', {})[id(source)] = source
    if killed:
        for owner in state.pop('empyrean_contributors', {}).values():
            if owner['hp'] > 0:
                st = battle.state(owner)
                awake_turns = int(mechanic_value(battle._config, owner, 'varus_awake_turns', 2))
                st['empyrean_awake'] = st['serial'] + awake_turns
        state.pop('empyrean_marks', None)
        state.pop('empyrean_channel', None)
        state.pop('empyrean_chains', None)


def basic(battle, owner, target, focus=False):
    st = battle.state(owner)
    if st.get('empyrean_channel') or st.get('ranged_disarm'):
        return
    empowered = not focus and st.get('empyrean_awake', -1) >= st['serial']
    lane = nearest(battle, [u for u in foes(battle, owner) if u is not target and u['line'] == owner['line']], owner)
    victims = [(target, 1)] + ([(lane[0], .5)] if empowered and lane else [])
    for _ in range(2 if empowered else 1):
        for victim, scale in victims:
            if owner['hp'] <= 0 or victim['hp'] <= 0:
                continue
            before = victim['hp']
            battle._native_damage(owner, victim, scale, 2, no_crit_raw=before * .2 * scale)
            if battle._ability_last_hit:
                mark(battle, owner, victim)
                battle._book_attack_effects(owner, victim, max(0, before - victim['hp']))


def link(battle, owner, origin, target, initial):
    battle._event('empyrean_chain', owner, target, origin=battle.state(origin)['index'])
    battle._native_damage(owner, target, 1.75, 2)
    if not battle._ability_last_hit:
        return False
    if target['hp'] > 0:
        if initial:
            battle._remove_all_good(target)
        battle.control(owner, target, 'curse', 1)
        battle.control(owner, target, 'stun', 1)
    mark(battle, owner, target)
    return True


def execute(battle, owner, kind, action):
    st = battle.state(owner)
    pool = foes(battle, owner)
    if kind == 'empyrean_pierce':
        if st.get('empyrean_channel') or not any(u['line'] == owner['line'] for u in pool):
            return False
        st['empyrean_channel'] = action[4]
        charges = int(mechanic_value(battle._config, owner, 'varus_pierce_purify', 1))
        _add_purify(battle, owner, charges)
        return True
    if kind == 'empyrean_chains' and pool:
        target = nearest(battle, pool, owner)[0]
        if link(battle, owner, owner, target, True):
            st.setdefault('empyrean_chains', []).append(({id(target)}, [target]))
        return True
    return False


def turn_start(battle, owner):
    st = battle.state(owner)
    # The generic turn selects a new lane only after turn-start effects.
    # Match the client's forced victory transfer before releasing the arrow.
    if owner['hp'] > 0 and st.get('empyrean_channel'):
        lanes = {unit['line'] for unit in foes(battle, owner)}
        if lanes and owner['line'] not in lanes:
            destination = min(lanes, key=lambda line: (abs(line - owner['line']), line))
            battle._reline(owner, destination, forced=True)
    power = st.pop('empyrean_channel', None)
    if owner['hp'] <= 0:
        return
    if power:
        lane = [u for u in foes(battle, owner) if u['line'] == owner['line']]
        direction = -1 if battle._team_number(owner) == 1 else 1
        lane.sort(key=lambda u: (direction * u['pos'], battle.state(u)['index']))
        with battle.context(owner, 'active'):
            for i, target in enumerate(lane):
                if target['hp'] <= 0 or owner['hp'] <= 0:
                    continue
                battle._native_damage(owner, target, power * (.5 if i else 1), 1)
                if battle._ability_last_hit and target['hp'] > 0:
                    stacks = len(battle.state(target).pop('empyrean_marks', []))
                    if stacks:
                        mark_ratio = equipment_mechanic_value(battle._config, owner, 'varus_mark_detonate_ratio', .12)
                        battle._injured(target, int((target['hp_max'] - target['hp']) * mark_ratio * stacks), 3, source=owner)
    for visited, wave in st.pop('empyrean_chains', []):
        upcoming = []
        attempted = set(visited)
        with battle.context(owner, 'active'):
            for origin in wave:
                fresh = [u for u in foes(battle, owner) if id(u) not in attempted]
                for target in nearest(battle, fresh, origin)[:2]:
                    if owner['hp'] <= 0 or target['hp'] <= 0:
                        continue
                    attempted.add(id(target))
                    if link(battle, owner, origin, target, False):
                        visited.add(id(target))
                        upcoming.append(target)
        if upcoming:
            st.setdefault('empyrean_chains', []).append((visited, upcoming))

