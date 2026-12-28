"""Champion Rakan's shared combat rules and native skill execution."""

from combat_math import to_int
from new_skin_bonds_104 import mechanic_value
from power_balance_104 import POWER_STAT_WEIGHTS


CONTROL = frozenset(('stun', 'silence', 'root', 'charm', 'camille_wild', 'ranged_polymorph'))
SHIELD = 'rakanShield'
SHIELD_PREFIX = SHIELD + '_'
DODGE = 'rakanDodge'


def kit_action(unit, slot, ability):
    actions = (unit.get(slot) or {}).get('skills', ())
    return next((a for a in actions if a[:2] == ['manual_ability', 'champion_rakan_' + ability]), None)


def charmed(battle, unit):
    buff = battle._buff(unit, 'charm')
    return buff is not None and buff.round > 0


def free_to_act(battle, unit):
    state = unit.get('_ability', {})
    return (unit.get('hp', 0) > 0 and not battle._rooted(unit) and not charmed(battle, unit)
            and not any(battle._buff(unit, key) for key in ('stun', 'camille_wild'))
            and not (state.get('ranged_polymorph') or state.get('reaction_elise_net')
                     or state.get('master_egg')))


def dodge_points(battle, unit):
    points = battle._buff_value(unit, DODGE)
    action = kit_action(unit, 'skillB', 'plumage')
    return points + (action[7] if action and free_to_act(battle, unit) else 0)


def incoming_damage(battle, unit, amount, damage_type, dot_kind):
    if damage_type in (1, 2, 3, 6, 7, 8):
        charm = battle._buff_value(unit, 'charm')
        if charm:
            amount = to_int(amount * (1 + charm))
    if damage_type in (1, 2, 3) and not dot_kind:
        state = unit.get('_ability', {})
        if state.get('rakan_guard_until', 0) > state.get('serial', 0):
            amount = to_int(amount * .4)
        action = kit_action(unit, 'skillB', 'plumage')
        if action and free_to_act(battle, unit):
            amount = to_int(amount * (1 - action[8]))
    return amount


def _amount(battle, owner, hp_ratio, attack_ratio):
    return to_int(owner['hp_max'] * hp_ratio + to_int(battle._get_damage(owner)) * attack_ratio)


def grant_feather(battle, owner, recipient=None):
    action = kit_action(owner, 'skillB', 'plumage')
    if action and owner['hp'] > 0 and not battle._buff(owner, 'camille_wild'):
        battle._add_buff(recipient or owner, SHIELD, int(action[6]), _amount(battle, owner, *action[4:6]), source=owner)


def _allies(battle, owner):
    roster = battle.a if battle._team_number(owner) == 1 else battle.b
    return [u for u in roster if u['hp'] > 0 and u is not owner]


def _lowest(people):
    return min(people, key=lambda u: u['hp'] / max(1, u['hp_max']), default=None)


def _power(battle, unit):
    weights = battle._config.get('system_simple', {}).get('power', (None, *POWER_STAT_WEIGHTS))[1:5]
    return sum(stat * weight for stat, weight in zip(
        (unit['hp_max'], to_int(battle._get_damage(unit)), battle._get_de_ph(unit), battle._get_de_ma(unit)),
        weights, strict=True,
    ))


def _cast_target(battle, owner, ability):
    if not free_to_act(battle, owner) or battle._buff(owner, 'silence'):
        return None
    foes = battle.opponents(owner)
    if ability == 'entrance':
        if owner.get('battle_form') == 'spec2':
            return _lowest(u for u in _allies(battle, owner) if u['line'] == owner['line'] and battle.hero(u))
        return next((u for u in foes if u['line'] == owner['line']), None)
    if ability == 'quickness':
        can_cross = any(u['line'] == owner['line'] for u in _allies(battle, owner))
        return max((u for u in foes if battle.hero(u) and (can_cross or u['line'] == owner['line'])),
                   key=lambda u: _power(battle, u), default=None)
    return None


def _toward_owner(battle, owner):
    return 1 if battle._team_number(owner) == 1 else -1


def _retreat(battle, owner, ally):
    if ally is not None:
        battle._reline(owner, ally['line'], ally['pos'], ally.get('offset', 0))


def try_aid(battle, ally, before=None):
    if ally['hp'] <= 0 or not battle.hero(ally):
        return
    for owner in _allies(battle, ally):
        action = kit_action(owner, 'skillB', 'plumage')
        if not action or not free_to_act(battle, owner) or owner.get('_rakan_aid_round') == battle.round_index:
            continue
        if before is not None and not ally['hp'] < action[9] * ally['hp_max'] <= before:
            continue
        target = ally
        if owner['line'] != ally['line']:
            local = [u for u in _allies(battle, owner) if u['line'] == owner['line']]
            if not local:
                continue
            target = _lowest(u for u in local if battle.hero(u) and
                             (u['hp'] < action[9] * u['hp_max'] or charmed(battle, u)
                              or any(battle._buff(u, key) for key in ('stun', 'silence', 'root', 'camille_wild'))
                              or u.get('_ability', {}).get('ranged_polymorph'))) or ally
        owner['_rakan_aid_round'] = battle.round_index
        # The aid resolves in its own context, even when an enemy skill caused it.
        with battle.context(owner, 'reaction'):
            _retreat(battle, owner, target)
            battle.add_purify_charges(target, int(action[10]))
            battle.add_purify_charges(owner, int(action[10]))
            battle._add_buff(target, SHIELD, int(action[6]), _amount(battle, owner, *action[11:13]), source=owner)
            if mechanic_value(battle._config, owner, 'summit_feather'):
                grant_feather(battle, owner, target)
            grant_feather(battle, owner)


def after_damage(battle, target, before):
    if 0 < target['hp'] < before:
        try_aid(battle, target, before)


def execute(battle, owner, ability, action):
    selected = _cast_target(battle, owner, ability)
    if selected is None:
        return False
    captain = ability == 'quickness'
    if not captain and owner.get('battle_form') == 'spec2':
        _retreat(battle, owner, selected)
        if owner['hp'] > 0 and not battle._skill_motion_interrupted(owner):
            for partner in (owner, selected):
                state = battle.state(partner)
                state['rakan_guard_until'] = state['serial'] + 1
        return True
    lane = selected['line']
    sign = _toward_owner(battle, owner)
    foes = [u for u in battle.opponents(owner) if u['line'] == lane]
    front = max(foes, key=lambda u: sign * u['pos'])
    front_pos = front['pos']
    rear = min((u for u in foes if battle.hero(u) and battle._get_range(u) >= 500),
               key=lambda u: sign * u['pos'], default=None)
    if captain:
        primary = selected
    else:
        primary = rear or min((u for u in foes if battle.hero(u)), key=lambda u: sign * u['pos'], default=None)
    if not battle._reline(owner, lane, front_pos + sign * 250):
        return battle._skill_motion_interrupted(owner)
    if owner['hp'] <= 0:
        return True

    meeting = battle._get_final_pos(3 - battle._team_number(owner), lane, front_pos + sign * 125)
    dragged = (primary, rear) if captain and rear is not primary else (primary,)
    for foe in dragged:
        if foe is not None and foe['hp'] > 0 and foe['line'] == lane:
            battle._reline(foe, lane, meeting, forced=True)

    victims = [u for u in foes if u['hp'] > 0 and u['line'] == lane
               and (captain or abs(u['pos'] - meeting) <= action[5])]
    for foe in victims:
        if any(foe is u for u in dragged):
            continue
        step = max(0, (front_pos - foe['pos']) * sign)
        if captain:
            step = min(int(action[4]), step)
        if step > 0:
            battle._check_move(foe, True, step, forced=True)

    for foe in victims:
        if owner['hp'] <= 0 or battle._skill_motion_interrupted(owner):
            return True
        if foe['hp'] <= 0 or foe['line'] != lane:
            continue
        raw = _amount(battle, owner, action[6], action[5]) if captain else _amount(battle, owner, action[15] if owner.get('battle_form') == 'spec1' else 0, action[4])
        raw *= battle.hero_output_rate_104(owner) * (battle._context(owner) or {}).get('damage_factor', 1)
        battle._native_damage(owner, foe, 0, 2, raw_override=raw)
        if captain:
            battle.control(owner, foe, 'charm', int(action[7]), action[8])
            if battle._get_range(foe) >= 500:
                battle.control(owner, foe, 'silence', int(action[9]))
        else:
            battle.control(owner, foe, 'stun', int(action[6]))
            battle.control(owner, foe, 'weak', int(action[8]), action[7] / (1 - action[7]))
    if not captain and primary is not None and primary['line'] == lane:
        for _ in range(int(action[14])):
            battle.control(owner, primary, 'curse', 1)
    if owner['hp'] <= 0 or battle._skill_motion_interrupted(owner):
        return True

    if not captain and owner.get('battle_form') == 'spec1':
        return True
    ally = _lowest(u for u in _allies(battle, owner) if u['line'] == lane and (not captain or battle.hero(u)))
    _retreat(battle, owner, ally)
    if owner['hp'] <= 0 or battle._skill_motion_interrupted(owner):
        return True
    for friend in [owner, *_allies(battle, owner)]:
        if friend['line'] != owner['line']:
            continue
        if captain:
            battle.add_purify_charges(friend, int(action[10]))
            battle._injured(friend, _amount(battle, owner, *action[11:13]), 4, source=owner)
            battle._add_buff(friend, SHIELD, int(action[16]), _amount(battle, owner, *action[13:15]), source=owner)
            battle._add_buff(friend, DODGE, int(action[16]), action[15], source=owner)
        elif abs(friend['pos'] - owner['pos']) <= action[13]:
            battle._injured(friend, _amount(battle, owner, *action[9:11]), 4, source=owner)
    if not captain and ally is not None and ally['hp'] > 0:
        battle._add_buff(ally, SHIELD, int(action[8]), _amount(battle, owner, *action[11:13]), source=owner)
    return True
