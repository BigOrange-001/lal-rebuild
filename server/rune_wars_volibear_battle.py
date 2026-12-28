"""Combat execution for Rune Wars Volibear (A_1809_6)."""

UNSTOPPABLE_IMMUNITIES = frozenset(('weak', 'stun', 'silence', 'root', 'push', 'pull'))


def passive_action(unit):
    if unit is None:
        return None
    actions = (unit.get('skillB') or {}).get('skills') or ()
    return actions[0] if actions and actions[0][:2] == ['manual_ability', 'rune_wars_volibear_passive'] else None


def has_passive(unit):
    return passive_action(unit) is not None


def surge_stacks(unit):
    return int(unit.get('_voli_surge', 0))


def ult_active(battle, unit):
    ult = unit.get('_voli_ult')
    return bool(ult and battle.state(unit)['serial'] <= ult['end_serial'])


def init_unit(battle, unit):
    for key in tuple(unit):
        if key.startswith('_voli_'):
            unit.pop(key, None)
    if has_passive(unit):
        unit['_voli_surge'] = 0


def opening(battle):
    for unit in battle.a + battle.b:
        if has_passive(unit) and unit.get('hp', 0) > 0:
            grant_rune_shield(battle, unit)


def grant_rune_shield(battle, unit):
    action = passive_action(unit)
    if not action or unit.get('hp', 0) <= 0:
        return 0
    if blocks_shield(battle, unit):
        return 0
    def_sum = max(0, int(battle._get_de_ph(unit)) + int(battle._get_de_ma(unit)))
    amount = int(def_sum * float(action[5]))
    if amount > 0:
        battle._add_buff(unit, 'shield', int(action[6]), amount, source=unit)
        battle._event('voli_shield', unit, amount=amount)
    return amount


def defense_value(battle, unit, value):
    action = passive_action(unit)
    if not action or unit.get('hp', 0) <= 0:
        return value
    bonus = float(action[7]) if battle._buff_value(unit, 'shield') > 0 else 0.0
    ult = unit.get('_voli_ult')
    if ult and battle.state(unit)['serial'] <= ult['end_serial']:
        bonus += float(ult['def_bonus'])
    return int(value * (1.0 + bonus))


def attack_bonus(battle, unit):
    action = passive_action(unit)
    if not action or unit.get('hp', 0) <= 0:
        return 0
    def_sum = max(0, int(battle._get_de_ph(unit)) + int(battle._get_de_ma(unit)))
    return int(def_sum * float(action[8]))


def scale_factor(battle, unit):
    action = passive_action(unit)
    if not action:
        return 1.0
    if ult_active(battle, unit):
        return float(unit['_voli_ult']['scale'])
    return float(action[4])


def incoming_damage(battle, unit, amount, damage_type, dot_kind):
    if dot_kind or not (1 <= int(damage_type) <= 3):
        return amount
    if getattr(battle, '_equip_origin', None) == 'relic_reflect':
        return amount
    if ult_active(battle, unit):
        return int(amount * round(1.0 - float(unit['_voli_ult']['dr']), 10))
    return amount


def unstoppable(battle, unit):
    ult = unit.get('_voli_ult')
    return bool(ult and has_passive(unit) and battle.state(unit)['serial'] <= ult['unstoppable_end_serial'])


def intercept_control(battle, unit, kind):
    if not isinstance(kind, str) or kind not in UNSTOPPABLE_IMMUNITIES:
        return False
    if not unstoppable(battle, unit):
        return False
    battle._event('voli_unstoppable', unit, cc_kind=kind)
    return True


def blocks_shield(battle, unit):
    until = unit.get('_voli_no_shield_until')
    return bool(until is not None and battle.state(unit)['serial'] <= int(until))


def apply_no_shield(battle, target, rounds):
    if not target or target.get('hp', 0) <= 0:
        return
    until = battle.state(target)['serial'] + int(rounds)
    prev = target.get('_voli_no_shield_until')
    target['_voli_no_shield_until'] = max(int(prev), until) if prev is not None else until
    battle._event('voli_no_shield', target, until=target['_voli_no_shield_until'])


def infinite_range(battle, unit):
    return bool(unit.get('_voli_infinite_range'))


def trigger_lightning_chain(battle, owner, primary):
    action = passive_action(owner)
    if not action or owner.get('hp', 0) <= 0 or primary is None:
        return 0
    max_stacks = int(action[9])
    stacks = surge_stacks(owner)
    base_bounces, base_range, step_bounces, step_range = int(action[10]), float(action[11]), int(action[12]), float(action[13])
    atk_coeff, def_ratio, shield_mult = float(action[14]), float(action[15]), float(action[16])

    others = [
        unit for unit in battle.opponents(owner)
        if unit is not primary and unit.get('hp', 0) > 0 and unit.get('line') == owner.get('line')
    ]
    others.sort(key=lambda u: (abs(int(u['pos']) - int(primary['pos'])), battle.state(u)['index']))
    if stacks >= max_stacks:
        chained = others
    else:
        chain_radius = battle._skill_area_radius(base_range + step_range * stacks)
        bounce_cap = base_bounces + step_bounces * stacks
        chained = [u for u in others if abs(int(u['pos']) - int(primary['pos'])) <= chain_radius][:bounce_cap]

    targets = [primary] if primary.get('hp', 0) > 0 else []
    targets.extend(chained)
    if not targets:
        return 0

    def_base = int(battle._get_damage(owner))
    def_raw = int((int(battle._get_de_ph(owner)) + int(battle._get_de_ma(owner))) * def_ratio)
    ctx = battle._context(owner)
    prev_mult = ctx.get('voli_shield_mult') if ctx is not None else None
    if ctx is not None:
        ctx['voli_shield_mult'] = shield_mult
    hits = 0
    try:
        for victim in targets:
            if owner.get('hp', 0) <= 0:
                break
            if victim.get('hp', 0) <= 0:
                continue
            battle._native_damage(owner, victim, atk_coeff, 2, defense_base=def_base, guaranteed=True)
            if battle._ability_last_hit:
                hits += 1
            if owner.get('hp', 0) > 0 and victim.get('hp', 0) > 0 and def_raw > 0:
                battle._native_damage(owner, victim, 0, 2, raw_override=def_raw, defense_base=def_base, no_crit=True, guaranteed=True)
        battle._event('voli_chain', owner, primary, targets=len(targets), stacks=stacks)
    finally:
        if ctx is not None:
            if prev_mult is None:
                ctx.pop('voli_shield_mult', None)
            else:
                ctx['voli_shield_mult'] = prev_mult
    return hits


def basic_hit(battle, attacker, target):
    if not has_passive(attacker) or attacker.get('hp', 0) <= 0 or target is None:
        return
    if not ult_active(battle, attacker):
        return
    with battle.context(attacker, 'passive'):
        trigger_lightning_chain(battle, attacker, target)


def turn_start(battle, owner):
    owner.pop('_voli_infinite_range', None)
    ult = owner.get('_voli_ult')
    if ult and battle.state(owner)['serial'] > ult['end_serial']:
        owner.pop('_voli_ult', None)


def _direct_hit(battle, owner, target, coeff, damage_type=1, defense_base=None):
    if not target or target.get('hp', 0) <= 0 or owner.get('hp', 0) <= 0:
        return False
    if defense_base is None:
        defense_base = int(battle._get_damage(owner))
    battle._native_damage(owner, target, coeff, damage_type, defense_base=defense_base)
    return bool(battle._ability_last_hit)


def execute(battle, owner, kind, action):
    if owner.get('hp', 0) <= 0:
        return False
    lane_foes = [
        unit for unit in battle.opponents(owner)
        if unit.get('hp', 0) > 0 and unit.get('line') == owner.get('line')
    ]
    if not lane_foes:
        return False

    toward_owner = 1 if battle._team_number(owner) == 1 else -1
    primary = max(lane_foes, key=lambda unit: (unit['pos'] * toward_owner, -battle.state(unit)['index']))

    if kind == 'rune_wars_volibear_slam':
        (atk_coeff, chase_step_bonus, chase_cap, stun1_dist, stun2_dist,
         wound_rounds, wound_atk, wound_def_sum, wound_thp) = action[4:13]
        grant_rune_shield(battle, owner)

        before_pos = int(owner['pos'])
        if abs(int(primary['pos']) - before_pos) > 125:
            dest = int(primary['pos']) + (125 if battle._team_number(owner) == 1 else -125)
            owner['pos'] = max(0, min(battle._LINE_POS, dest))
        chase_dist = abs(int(owner['pos']) - before_pos)
        chase_mult = 1.0 + min(float(chase_cap), int(chase_dist // 100) * float(chase_step_bonus))
        stun_rounds = 2 if chase_dist >= int(stun2_dist) else (1 if chase_dist >= int(stun1_dist) else 0)

        token = owner.get('_owner_token') or id(owner)
        wound_map = primary.get('_voli_wound') or {}
        wounded = wound_map.get(token, -1) >= battle.state(primary)['serial']

        landed = _direct_hit(battle, owner, primary, float(atk_coeff) * chase_mult, 1)
        if landed and owner.get('hp', 0) > 0:
            if wounded and primary.get('hp', 0) > 0 and owner.get('battle_form') != 'spec2':
                extra_landed = _direct_hit(battle, owner, primary, float(wound_atk), 1)
                if extra_landed and owner.get('hp', 0) > 0 and primary.get('hp', 0) > 0:
                    def_base = int(battle._get_damage(owner))
                    def_sum = int(battle._get_de_ph(owner)) + int(battle._get_de_ma(owner))
                    raw_extra = int(def_sum * float(wound_def_sum) + int(primary['hp_max']) * float(wound_thp))
                    if raw_extra > 0:
                        battle._native_damage(owner, primary, 0, 1, raw_override=raw_extra, defense_base=def_base, no_crit=True, guaranteed=True)
            primary.setdefault('_voli_wound', {})[token] = battle.state(primary)['serial'] + int(wound_rounds)
            if stun_rounds > 0 and primary.get('hp', 0) > 0:
                battle.control(owner, primary, 'stun', stun_rounds)
            if owner.get('hp', 0) > 0 and owner.get('battle_form') != 'spec1':
                trigger_lightning_chain(battle, owner, primary)

        p_action = passive_action(owner)
        if p_action and owner.get('hp', 0) > 0:
            max_stacks = int(p_action[9])
            owner['_voli_surge'] = min(max_stacks, surge_stacks(owner) + 1)
        battle._event('voli_slam', owner, primary, chase=chase_dist, wounded=wounded, stun=stun_rounds)
        return True

    if kind == 'rune_wars_volibear_ult':
        (duration, def_bonus, dr, scale, radius_raw, atk_coeff, def_ratio, push_dist, no_shield_rounds) = action[4:13]
        unstoppable_duration = int(action[13]) if len(action) > 13 else int(duration)
        serial = battle.state(owner)['serial']
        owner['_voli_ult'] = {
            'end_serial': serial + int(duration),
            'unstoppable_end_serial': serial + unstoppable_duration,
            'def_bonus': float(def_bonus),
            'dr': float(dr),
            'scale': float(scale),
        }
        owner['_voli_infinite_range'] = True
        grant_rune_shield(battle, owner)

        if abs(int(primary['pos']) - int(owner['pos'])) > 125:
            dest = int(primary['pos']) + (125 if battle._team_number(owner) == 1 else -125)
            owner['pos'] = max(0, min(battle._LINE_POS, dest))

        for foe in lane_foes:
            apply_no_shield(battle, foe, int(no_shield_rounds))

        area = battle._skill_area_radius(float(radius_raw))
        impact_pos = int(primary['pos'])
        hit_foes = [
            foe for foe in lane_foes
            if foe.get('hp', 0) > 0 and abs(int(foe['pos']) - impact_pos) <= area
        ]
        def_base = int(battle._get_damage(owner))
        def_sum = int(battle._get_de_ph(owner)) + int(battle._get_de_ma(owner))
        def_raw = int(def_sum * float(def_ratio))

        for foe in hit_foes:
            if owner.get('hp', 0) <= 0:
                break
            if foe.get('hp', 0) <= 0:
                continue
            hit = _direct_hit(battle, owner, foe, float(atk_coeff), 2, defense_base=def_base)
            if hit and owner.get('hp', 0) > 0 and foe.get('hp', 0) > 0 and def_raw > 0:
                battle._native_damage(owner, foe, 0, 2, raw_override=def_raw, defense_base=def_base, no_crit=True, guaranteed=True)
            if hit and foe.get('hp', 0) > 0 and not battle._buff(foe, 'purify'):
                battle._check_move(foe, False, int(push_dist), forced=True)

        battle._event('voli_ult', owner, primary, hit_count=len(hit_foes))
        return True

    return False
