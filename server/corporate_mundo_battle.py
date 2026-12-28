"""Combat execution for Corporate Mundo (A_1808_6)."""

CC_KINDS = frozenset(('stun', 'silence', 'root', 'charm', 'camille_wild', 'ranged_polymorph'))


def passive_action(unit):
    if unit is None:
        return None
    actions = (unit.get('skillB') or {}).get('skills') or ()
    return actions[0] if actions and actions[0][:2] == ['manual_ability', 'corporate_mundo_passive'] else None


def has_passive(unit):
    return passive_action(unit) is not None


def init_unit(battle, unit):
    for key in tuple(unit):
        if key.startswith('_mundo_'):
            unit.pop(key, None)
    if has_passive(unit):
        unit['_mundo_entry_hp'] = max(1, int(unit.get('hp_max', 1)))
        sync_attack(battle, unit)


def sync_attack(battle, unit):
    # Keep permanent stat gains intact. Replace only our contribution, including
    # when a temporary HP increase expires or the listing threshold is crossed.
    bonus = attack_bonus(battle, unit)
    unit['ap'] += bonus - unit.get('_mundo_panel', 0)
    unit['_mundo_panel'] = bonus


def stacks(unit):
    return int(unit.get('_mundo_stacks', 0))


def is_listed(unit):
    action = passive_action(unit)
    return bool(action and stacks(unit) >= int(action[9]))


def scale_factor(battle, unit):
    action = passive_action(unit)
    if not action:
        return 1.0
    init_scale, step, max_scale = float(action[4]), float(action[5]), float(action[6])
    ult = unit.get('_mundo_ult')
    ult_bonus = float(ult['scale_bonus']) if ult and battle.state(unit)['serial'] <= ult['end_serial'] else 0.0
    return min(max_scale, init_scale + step * stacks(unit) + ult_bonus)


def attack_bonus(battle, unit):
    action = passive_action(unit)
    if not action or unit.get('hp_max', 0) <= 0:
        return 0
    ratio = float(action[8]) if stacks(unit) >= int(action[9]) else float(action[7])
    return int(unit['hp_max'] * ratio)


def blocks_forced_move(battle, unit):
    return has_passive(unit)


def intercept_control(battle, unit, kind):
    if not isinstance(kind, str) or kind not in CC_KINDS:
        return False
    action = passive_action(unit)
    if not action:
        return False
    if unit.get('hp', 0) <= 0:
        return True
    if stacks(unit) < int(action[9]) and unit['hp'] > 1:
        cost = int(unit['hp'] * float(action[13]))
        if cost > 0:
            unit['hp'] = max(1, int(unit['hp']) - cost)
        battle._event('mundo_cc_cost', unit, amount=cost, cc_kind=kind)
    return True


def heartsteel_ready(battle, owner, target):
    action = passive_action(owner)
    if not action or owner.get('hp', 0) <= 0 or target is None or target.get('hp', 0) <= 0:
        return False
    if not battle.hero(target) or battle._team_number(owner) == battle._team_number(target):
        return False
    cd_map = owner.get('_mundo_steel_cd') or {}
    round_now = int(getattr(battle, 'round_index', 0))
    return round_now >= cd_map.get(id(target), -1)


def pick_basic_target(battle, owner, target):
    if not has_passive(owner) or owner.get('_ability_focus') is target:
        return target
    if target is not None and battle._buff(target, 'taunt') is not None:
        return target
    choices = battle.six_star_lane(owner, battle._get_range(owner), front=False)
    for unit in choices:
        if battle._buff(unit, 'taunt') is not None:
            return unit
    for unit in choices:
        if heartsteel_ready(battle, owner, unit):
            return unit
    return target


def pick_slam_target(battle, owner, lane_foes):
    scoped = battle._scoped_taunt_target(owner)
    if scoped is not None and any(unit is scoped for unit in lane_foes):
        return scoped
    reach = battle._get_range(owner)
    in_range = [unit for unit in lane_foes if abs(unit['pos'] - owner['pos']) <= reach]
    taunting = [unit for unit in in_range if battle._buff(unit, 'taunt') is not None]
    if taunting:
        return min(taunting, key=lambda unit: (abs(unit['pos'] - owner['pos']), battle.state(unit)['index']))
    ready = [unit for unit in in_range if heartsteel_ready(battle, owner, unit)]
    if ready:
        return min(ready, key=lambda unit: (abs(unit['pos'] - owner['pos']), battle.state(unit)['index']))
    toward_owner = 1 if battle._team_number(owner) == 1 else -1
    return max(lane_foes, key=lambda unit: (unit['pos'] * toward_owner, -battle.state(unit)['index']))


def try_heartsteel(battle, owner, target):
    action = passive_action(owner)
    if not action or owner.get('hp', 0) <= 0 or target is None:
        return False
    if not battle.hero(target) or battle._team_number(owner) == battle._team_number(target):
        return False
    cd_map = owner.setdefault('_mundo_steel_cd', {})
    round_now = int(getattr(battle, 'round_index', 0))
    if round_now < cd_map.get(id(target), -1):
        return False
    cd_map[id(target)] = round_now + int(action[12])

    raw_dmg = int(owner['hp_max'] * float(action[10]))
    if raw_dmg > 0 and target.get('hp', 0) > 0:
        battle._native_damage(owner, target, 0, 1, raw_override=raw_dmg, no_crit=True, guaranteed=True)
    if owner.get('hp', 0) <= 0:
        return True

    entry_hp = owner.setdefault('_mundo_entry_hp', max(1, int(owner.get('hp_max', 1))))
    gain = int(entry_hp * float(action[11]))
    owner['_mundo_stacks'] = stacks(owner) + 1
    if gain > 0:
        owner['hp_max'] = int(owner['hp_max']) + gain
        owner['hp'] = min(owner['hp_max'], int(owner['hp']) + gain)
        share = int(gain * action[14]) if len(action) > 14 else 0
        if share:
            for ally in battle.ranged_roster(owner):
                if ally is owner or ally['hp'] <= 0 or not battle.hero(ally):
                    continue
                if ally['line'] != owner['line'] and not is_listed(owner):
                    continue
                ally['hp_max'] += share
                ally['hp'] += share
                if has_passive(ally):
                    sync_attack(battle, ally)
    sync_attack(battle, owner)
    battle._event('mundo_steel', owner, target, stacks=owner['_mundo_stacks'], gain=gain)
    return True


def basic_hit(battle, attacker, target):
    if not has_passive(attacker) or attacker.get('hp', 0) <= 0 or target is None:
        return
    with battle.context(attacker, 'passive'):
        ult = attacker.get('_mundo_ult')
        if ult and battle.state(attacker)['serial'] <= ult['end_serial'] and target.get('hp', 0) > 0:
            bonus = int(attacker['hp_max'] * float(ult['basic_hp_ratio']))
            if bonus > 0:
                battle._native_damage(attacker, target, 0, 1, raw_override=bonus, no_crit=True, guaranteed=True)
        try_heartsteel(battle, attacker, target)


def turn_start(battle, owner):
    ult = owner.get('_mundo_ult')
    if not ult:
        return
    serial = battle.state(owner)['serial']
    if serial > ult['end_serial']:
        owner.pop('_mundo_ult', None)
        temp_hp = int(ult.get('temp_hp', 0))
        if temp_hp > 0:
            owner['hp_max'] = max(1, int(owner['hp_max']) - temp_hp)
            owner['hp'] = min(owner['hp_max'], int(owner['hp']))
            sync_attack(battle, owner)
        return
    if owner.get('hp', 0) <= 0:
        return
    lane_foes = [
        unit for unit in battle.opponents(owner)
        if unit.get('hp', 0) > 0 and unit.get('line') == owner.get('line')
    ]
    count = min(int(ult['enemy_cap']), len(lane_foes))
    heal_amt = int(owner['hp_max'] * float(ult['regen']) * (1.0 + float(ult['enemy_bonus']) * count))
    if heal_amt > 0:
        battle._injured(owner, heal_amt, 4, source=owner)
    burn_radius = battle._skill_area_radius(float(ult['burn_radius']))
    burn_dmg = int(owner['hp_max'] * float(ult['burn_ratio']))
    if burn_dmg > 0 and owner.get('hp', 0) > 0:
        with battle.context(owner, 'passive'):
            for foe in lane_foes:
                if owner['hp'] > 0 and foe['hp'] > 0 and abs(foe['pos'] - owner['pos']) <= burn_radius:
                    battle._native_damage(owner, foe, 0, 2, raw_override=burn_dmg, no_crit=True)


def _slam_hit(battle, owner, target, coeff):
    if not target or target.get('hp', 0) <= 0 or owner.get('hp', 0) <= 0:
        return False
    battle._native_damage(owner, target, coeff, 1)
    return bool(battle._ability_last_hit)


def execute(battle, owner, kind, action):
    if owner.get('hp', 0) <= 0:
        return False
    if kind == 'corporate_mundo_slam':
        (heal_ratio, enemy_heal_bonus, enemy_heal_cap, atk_ratio, hp_ratio,
         missing_step_bonus, missing_cap, push_dist, splash_radius, splash_ratio) = action[4:14]
        lane_foes = [
            unit for unit in battle.opponents(owner)
            if unit.get('hp', 0) > 0 and unit.get('line') == owner.get('line')
        ]
        if not lane_foes:
            return False

        count = min(int(enemy_heal_cap), len(lane_foes))
        heal_amt = int(owner['hp_max'] * float(heal_ratio) * (1.0 + float(enemy_heal_bonus) * count))
        if heal_amt > 0:
            battle._injured(owner, heal_amt, 4, source=owner)

        primary = pick_slam_target(battle, owner, lane_foes)
        if abs(primary['pos'] - owner['pos']) > 125 and not battle._rooted(owner):
            battle.dash(owner, primary)
            if owner['hp'] <= 0 or battle._skill_motion_interrupted(owner):
                return True

        missing_pct = max(0.0, (owner['hp_max'] - owner['hp']) / max(1, owner['hp_max']))
        dmg_mult = 1.0 + min(float(missing_cap), int(missing_pct * 10) * float(missing_step_bonus))
        atk_coeff = float(atk_ratio) * dmg_mult
        hp_raw = int(owner['hp_max'] * float(hp_ratio) * dmg_mult)

        start_pos = int(primary['pos'])
        target_team = battle._team_number(primary)
        landed = _slam_hit(battle, owner, primary, atk_coeff)
        if landed and owner['hp'] > 0 and primary.get('hp', 0) > 0 and hp_raw > 0:
            battle._native_damage(owner, primary, 0, 1, raw_override=hp_raw, no_crit=True, guaranteed=True)
        if landed and owner['hp'] > 0:
            try_heartsteel(battle, owner, primary)

        if is_listed(owner) and owner['hp'] > 0:
            moved = False
            if primary.get('hp', 0) > 0 and not battle._buff(primary, 'purify'):
                moved = battle._check_move(primary, False, int(push_dist), forced=True) > 0
            if moved:
                end_pos = int(primary['pos'])
            else:
                away_delta = int(push_dist) if target_team == 1 else -int(push_dist)
                end_pos = max(0, min(battle._LINE_POS, start_pos + away_delta))
            lo, hi = min(start_pos, end_pos), max(start_pos, end_pos)
            area = battle._skill_area_radius(float(splash_radius))
            splash_atk = atk_coeff * float(splash_ratio)
            splash_hp = int(hp_raw * float(splash_ratio))
            for victim in list(battle.opponents(owner)):
                if owner['hp'] <= 0:
                    break
                if victim is primary or victim.get('hp', 0) <= 0 or victim.get('line') != owner.get('line'):
                    continue
                vpos = int(victim['pos'])
                if lo <= vpos <= hi or abs(vpos - end_pos) <= area:
                    splash_hit = _slam_hit(battle, owner, victim, splash_atk)
                    if splash_hit and owner['hp'] > 0 and victim.get('hp', 0) > 0 and splash_hp > 0:
                        battle._native_damage(owner, victim, 0, 1, raw_override=splash_hp, no_crit=True, guaranteed=True)
                    if splash_hit and owner['hp'] > 0:
                        try_heartsteel(battle, owner, victim)
        return True

    if kind == 'corporate_mundo_ult':
        (temp_missing_ratio, instant_missing_heal, instant_max_heal, duration,
         turn_regen, enemy_bonus, enemy_cap, scale_bonus, burn_radius, burn_ratio, basic_hp_ratio) = action[4:15]
        owner.setdefault('_mundo_entry_hp', max(1, int(owner.get('hp_max', 1))))
        old = owner.pop('_mundo_ult', None)
        if old and int(old.get('temp_hp', 0)) > 0:
            owner['hp_max'] = max(1, int(owner['hp_max']) - int(old['temp_hp']))
            owner['hp'] = min(owner['hp_max'], int(owner['hp']))

        missing = max(0, int(owner['hp_max']) - int(owner['hp']))
        temp_hp = int(missing * float(temp_missing_ratio))
        if temp_hp > 0:
            owner['hp_max'] = int(owner['hp_max']) + temp_hp
            owner['hp'] = min(owner['hp_max'], int(owner['hp']) + temp_hp)
        sync_attack(battle, owner)

        lane_foes = [
            unit for unit in battle.opponents(owner)
            if unit.get('hp', 0) > 0 and unit.get('line') == owner.get('line')
        ]
        count = min(int(enemy_cap), len(lane_foes))
        mult = 1.0 + float(enemy_bonus) * count
        heal_amt = int((missing * float(instant_missing_heal) + owner['hp_max'] * float(instant_max_heal)) * mult)
        if heal_amt > 0:
            battle._injured(owner, heal_amt, 4, source=owner)

        serial = battle.state(owner)['serial']
        owner['_mundo_ult'] = {
            'end_serial': serial + int(duration),
            'temp_hp': temp_hp,
            'regen': float(turn_regen),
            'enemy_bonus': float(enemy_bonus),
            'enemy_cap': int(enemy_cap),
            'scale_bonus': float(scale_bonus),
            'burn_radius': float(burn_radius),
            'burn_ratio': float(burn_ratio),
            'basic_hp_ratio': float(basic_hp_ratio),
        }
        return True

    return False
