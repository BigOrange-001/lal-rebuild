"""Combat logic mirrored in siege_forms_107.aspart."""

from skill_effects import passive_effect, skill_effect
from six_star_battle_105 import configure_turret


def opening(b):
    for owner in tuple(b.a+b.b):
        effect = passive_effect(owner)
        if effect == 'siege_heimer_p':
            _deploy(b, owner, _inherit(owner))
        elif effect == 'siege_orianna_p':
            _link(b, owner)


def _inherit(owner):
    normal = owner.get('skill')
    return normal['skills'][0][4] if skill_effect(normal) == 'siege_heimer_n' else 1.1


def _deploy(b, owner, ratio):
    tower = b._spawn_summon(owner, 'A_2001_4', ratio, 9999, action_type=1)
    if tower:
        configure_turret(tower)
        tower.update(_siege_grade=1, _siege_shots=0, _siege_boost=0, _turret=True,
                     manual_attack_range=b._LINE_POS)
    return tower


def victory_target(b, unit):
    # GameMap counts all living units, including passengers that cannot be targeted.
    origin = unit['line']
    if unit['hp'] <= 0 or b._kaisa_lane_sides.get(origin) != {1, 2}:
        return None
    opponents = b.b if b._team_number(unit) == 1 else b.a
    enemies = {u['line'] for u in opponents if u['hp'] > 0}
    if origin in enemies:
        return None
    allies = {u['line'] for u in b.ranged_roster(unit) if u['hp'] > 0}
    valid = enemies.intersection(allies) - b._kaisa_closed_lanes
    return min(valid, key=lambda dest: (abs(dest - origin), dest), default=None)


def end_action(b):
    # GameMap.checkLineLose runs on death, not on an ordinary lane change.
    # Check after reactions and revives, including natural summon expiration.
    if len(b._kaisa_lane_sides) < 2:
        return
    fallen = set()
    for unit in b.a + b.b:
        if unit['hp'] <= 0 and not unit.get('_lane_loss_checked'):
            unit['_lane_loss_checked'] = True
            fallen.add((unit['line'], b._team_number(unit)))
    for origin, losing_team in sorted(fallen):
        winners = b.a if losing_team == 2 else b.b
        survivors = [u for u in winners if u['hp'] > 0 and u['line'] == origin]
        if not survivors:
            continue
        destination = victory_target(b, survivors[0])
        if destination is None:
            continue
        # GameMap.relineAvatar transfers the whole winning lane together, before
        # another hero can act or release a queued skill on an empty lane.
        b._kaisa_closed_lanes.add(origin)
        for unit in survivors:
            if unit['hp'] > 0 and b._get_action_type(unit) != 3:
                b._reline(unit, destination, forced=True)
        # GameMap.retireClosedLineSummons removes stationary leftovers silently.
        for unit in survivors:
            if unit['line'] == origin and (unit.get('summon_owner') or b._get_action_type(unit) == 3):
                unit['hp'] = 0


def _laser(b, tower, ratio):
    if tower['hp'] > 0:
        with b.context(tower, 'response'):
            for foe in b.ranged_foes(tower):
                b.ranged_hit(tower, foe, ratio)


def _extra(b, tower):
    target = next(iter(b.ranged_foes(tower)), None)
    if target and tower['hp'] > 0:
        b._basic_attack(tower, target)


def turret_hit(b, tower, primary):
    if tower['hp'] <= 0 or not tower.get('_siege_grade'):
        return
    grade = 3 if tower['_siege_boost'] else tower['_siege_grade']
    if grade >= 2:
        with b.context(tower, 'response'):
            for foe in b.ranged_foes(tower):
                if foe is not primary and (foe['pos']-primary['pos'])*(1 if b._team_number(tower)==1 else -1)<=0:
                    b.ranged_hit(tower, foe, .75)
    if grade == 3:
        tower['_siege_shots'] += 1
        if tower['_siege_shots'] % 2 == 0:
            _laser(b, tower, 1.5)


def after_turret_action(b, tower):
    if tower.get('_siege_boost') and tower['hp'] > 0:
        if not b._buff(tower, 'stun') and not b._buff(tower, 'camille_wild'):
            _extra(b, tower)
        tower['_siege_boost'] -= 1


def _heimer(b, owner, captain, values):
    targets = b.six_star_lane(owner, front=True)
    if not targets:
        return False
    if not captain:
        for foe in targets[:3]:
            b.ranged_hit(owner, foe, values[1])
    if owner['hp'] <= 0:
        return True
    towers = [unit for unit in b.ranged_roster(owner) if unit.get('_siege_grade')
              and unit.get('summon_owner_token') == owner.get('_owner_token') and unit['hp'] > 0]
    for turret in towers:
        if turret['line'] == owner['line']:
            if captain:
                turret['hp'] = turret['hp_max']
            else:
                b.ranged_heal(owner, turret, int(turret['hp_max'] * .3))
    if len(towers) < 2:
        for _ in range(2-len(towers) if captain else 1):
            new = _deploy(b, owner, _inherit(owner) if captain else values[0])
            if new:
                towers.append(new)
    elif not captain:
        local = [tower for tower in towers if tower['line'] == owner['line']]
        low = min(local, key=lambda t:t['_siege_grade'], default=None)
        if low and low['_siege_grade'] < 3:
            low['_siege_grade'] += 1
        else:
            for tower in local:
                _extra(b, tower)
    if captain:
        for tower in towers:
            if tower['line'] == owner['line']:
                tower['_siege_boost'] = 2
                _laser(b, tower, values[0])
    return True


def _explode(b, owner, unit):
    if owner['hp'] <= 0 or b._buff(owner, 'camille_wild'):
        return
    bonus = min(unit['hp_max']*.10, 2*b._get_damage(owner))
    with b.context(owner, 'response'):
        for enemy in b.ranged_foes(owner, unit, 450):
            b.ranged_hit(owner, enemy, 1.2, bonus=int(bonus))


def summon_death(b, unit):
    if not unit.get('summon_owner') or unit.get('_siege_spent') or unit['hp'] > 0:
        return
    unit['_siege_spent'] = True
    for ally in tuple(b.ranged_roster(unit)):
        if ally['hp'] <= 0 or ally['line'] != unit['line']:
            continue
        # The bomb belongs to its caster even when stolen by a hero without
        # Explosives Expert. Never detonate a bomb twice for the same caster.
        if unit.get('_siege_bomb') is ally or (passive_effect(ally) == 'six_batch_ziggs_p'
                                               and ally.get('battle_form') == 'spec2'):
            _explode(b, ally, unit)


def _ziggs(b, owner, captain, values):
    if captain:
        lanes = {u['line'] for u in b.ranged_roster(owner) if u['hp'] > 0}
        for lane in sorted(lanes):
            targets = b.candidates(owner, 3-b._team_number(owner), lane, owner['pos'],
                                   b._LINE_POS, 1, order='front')
            if not targets:
                continue
            first = targets[0]
            for enemy in b.ranged_foes(owner, first, 400):
                ratio = values[0] if enemy is first else values[1]
                b.ranged_hit(owner, enemy, b._true_skill_coefficient(ratio), 3)
        for unit in tuple(b.ranged_roster(owner)):
            if unit.get('summon_owner') and unit['hp'] > 0:
                _explode(b, owner, unit)
        return True
    targets = b.six_star_lane(owner, front=True)
    if not targets:
        return False
    first = targets[0]
    for foe in b.ranged_foes(owner, first, 400):
        b.ranged_hit(owner, foe, values[0] if foe is first else values[1])
    if owner['hp'] > 0:
        bomb = b._spawn_summon(owner, 'A_2003_3', .25, 99, action_type=3,
                               position_anchor=first, spawn_distance=-125)
        if bomb:
            bomb.update(skill=None, skillB=None, leader_skill=None, book_skill=None,
                        manualActionTypeOverride=3, _siege_bomb=owner,
                        _siege_due=b.round_index+1)
    return True


def _link(b, owner, refresh=False):
    state = b.state(owner)
    host = state.get('siege_host')
    if refresh or not host or host['hp'] <= 0 or host['line'] != owner['line']:
        enemies = b.ranged_foes(owner)
        host = max((u for u in enemies if b.hero(u)),
                   key=lambda u: (b._get_damage(u), -b.state(u)['index']), default=None)
        state['siege_host'] = host
    return host


def cooperate(b, actor):
    if actor['hp'] <= 0 or not b.hero(actor):
        return
    for owner in tuple(b.opponent_observers(actor)):
        if (owner['line'] != actor['line'] or passive_effect(owner) != 'siege_orianna_p'
                or b._buff(owner, 'camille_wild') or _link(b, owner) is not actor):
            continue
        state = b.state(owner)
        targets = b.ranged_foes(owner, actor, 350) if state.get('siege_over', -1) >= state['serial'] else [actor]
        with b.context(owner, 'response'):
            for target in targets:
                b.ranged_hit(owner, target, owner['skillB']['skills'][0][4])


def _orianna(b, owner, captain, values):
    state = b.state(owner)
    old = _link(b, owner) if passive_effect(owner) == 'siege_orianna_p' else None
    host = _link(b, owner, refresh=not captain) or next(iter(b.ranged_foes(owner)), None)
    if not host:
        return False
    if captain:
        state['siege_over'] = state['serial'] + 1
        for target in b.ranged_foes(owner, host, 600):
            delta = abs(target['pos']-host['pos'])
            if delta:
                b._check_move(target, (target['pos'] < host['pos']) == (b._team_number(target)==2),
                              delta, forced=True)
            if b.ranged_hit(owner, target, values[0]):
                b.ranged_status(owner, target, 'stun', 1)
    else:
        if b.ranged_hit(owner, host, values[0]) and host['hp'] > 0:
            b.ranged_status(owner, host, 'sunder', 2, .30)
        if old is host:
            for target in b.ranged_foes(owner, host, 350):
                b.ranged_hit(owner, target, values[1])
    return True


def cast(b, owner, kind, values):
    _, family, slot = kind.split('_')
    if slot == 'p':
        return False
    return {'heimer':_heimer, 'orianna':_orianna, 'ziggs':_ziggs}[family](b, owner, slot=='c', values)
