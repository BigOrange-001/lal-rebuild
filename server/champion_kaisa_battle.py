"""Reference and full-simulator execution for Champion Kai'Sa."""

from combat_math import to_int
from new_skin_bonds_104 import equipment_mechanic_value, mechanic_value


def kit_action(unit, slot, ability):
    for action in (unit.get(slot) or {}).get('skills', ()):
        if action[:2] == ['manual_ability', 'champion_kaisa_' + ability]:
            return action
    return None


def calibrate(battle, unit):
    if unit is None:
        return None
    action = kit_action(unit, 'skillB', 'wings')
    if not action:
        return None
    state = unit.setdefault('_champ_kaisa', {})
    if 'stance' not in state:
        entry_ap = max(1, int((unit.get('_ability') or {}).get('entry_ap') or unit.get('ap', 0)))
        hp_max = int(unit.get('hp_max', 0))
        ratio_need, g_def, g_shield, g_weak, b_stat, b_sunder, b_burst = action[4:11]
        if hp_max >= entry_ap * float(ratio_need):
            state.update(
                stance='guard',
                def_bonus=float(g_def),
                shield_bonus=float(g_shield),
                weak=float(g_weak),
                hit_bonus=0,
                crit_bonus=0,
                sunder=0.0,
                burst=0.0,
            )
        else:
            state.update(
                stance='blade',
                def_bonus=0.0,
                shield_bonus=0.0,
                weak=0.0,
                hit_bonus=int(b_stat),
                crit_bonus=int(b_stat),
                sunder=float(b_sunder),
                burst=float(b_burst),
            )
    return state


def defense_factor(battle, unit):
    st = calibrate(battle, unit)
    return 1.0 + st['def_bonus'] if st and st['def_bonus'] else 1.0


def flat_secondary(battle, unit, key):
    st = calibrate(battle, unit)
    if not st:
        return 0
    if key == 'hit':
        return st['hit_bonus']
    if key == 'crit':
        return st['crit_bonus']
    return 0


def shield_factor(battle, source):
    st = calibrate(battle, source)
    return 1.0 + st['shield_bonus'] if st and st['shield_bonus'] else 1.0


def tick_unit(battle, unit):
    beacons = unit.get('_champ_kaisa_beacons')
    if beacons:
        for key, entry in list(beacons.items()):
            if entry['rounds'] <= 0:
                del beacons[key]
            else:
                entry['rounds'] -= 1
    ck = unit.get('_champ_kaisa')
    if ck and ck.get('share_rounds', -1) >= 0:
        if ck['share_rounds'] <= 0:
            ck['share_rounds'] = -1
        else:
            ck['share_rounds'] -= 1


def incoming_damage(battle, target, amount, damage_type, source, derived=False):
    if amount <= 0 or source is None or damage_type not in (1, 2, 3, 6, 7):
        return amount
    if battle._team_number(source) == battle._team_number(target):
        return amount
    beacons = source.get('_champ_kaisa_beacons')
    if beacons:
        reduce_rate = max((float(entry.get('reduce', 0.0)) for entry in beacons.values()), default=0.0)
        if reduce_rate > 0:
            amount = to_int(amount * (1.0 - reduce_rate))
    if damage_type in (1, 2, 3) and not derived and not getattr(battle, '_champ_kaisa_sharing', False):
        roster = battle.a if battle._team_number(target) == 1 else battle.b
        for ally in roster:
            if (ally is target or ally.get('hp', 0) <= 0 or ally.get('line') != target.get('line')
                    or battle._buff(ally, 'camille_wild') is not None):
                continue
            ck = ally.get('_champ_kaisa')
            if ck and ck.get('share_rounds', -1) >= 0:
                transfer = to_int(amount * float(ck.get('share_rate', 0.30)))
                if transfer > 0:
                    amount -= transfer
                    battle._champ_kaisa_sharing = True
                    try:
                        battle._injured(ally, transfer, damage_type=8, source=source, derived=True)
                    finally:
                        battle._champ_kaisa_sharing = False
                break
    return amount


def _add_purify(battle, target, charges):
    if charges <= 0 or target.get('hp', 0) <= 0:
        return
    if hasattr(battle, 'add_purify_charges'):
        battle.add_purify_charges(target, charges)
    else:
        battle._add_buff(target, 'purify', 0, charges)


def _add_curse(battle, owner, target, layers):
    if layers <= 0 or target.get('hp', 0) <= 0:
        return
    for _ in range(int(layers)):
        if target.get('hp', 0) <= 0:
            break
        _apply_debuff(battle, owner, target, 'curse', 1, 0)


def _apply_debuff(battle, owner, target, kind, turns, value=0):
    if target.get('hp', 0) <= 0:
        return
    if hasattr(battle, 'control'):
        battle.control(owner, target, kind, turns, value)
    else:
        battle._add_buff(target, kind, turns, value, source=owner)


def _hit(battle, owner, target, ratio, damage_type, *, no_crit=False, sure_hit=False):
    if owner.get('hp', 0) <= 0 or target.get('hp', 0) <= 0 or ratio <= 0:
        return False
    if sure_hit:
        owner['_champ_kaisa_sure_hit'] = True
    try:
        if hasattr(battle, 'hit'):
            return battle.hit(owner, target, ratio, damage_type, no_crit=no_crit)
        dealt = battle._native_damage(owner, target, ratio, damage_type, no_crit=no_crit)
        return dealt > 0
    finally:
        if sure_hit:
            owner.pop('_champ_kaisa_sure_hit', None)


def apply_stance_debuff(battle, owner, target, turns=2):
    st = calibrate(battle, owner)
    if not st or target.get('hp', 0) <= 0 or owner.get('hp', 0) <= 0:
        return
    if st['stance'] == 'guard' and st['weak'] > 0:
        _apply_debuff(battle, owner, target, 'weak', turns, st['weak'])
    elif st['stance'] == 'blade' and st['sunder'] > 0:
        _apply_debuff(battle, owner, target, 'sunder', turns, st['sunder'])


def detonate_beacon(battle, owner, target, p_action=None):
    owner_key = id(owner)
    beacons = target.get('_champ_kaisa_beacons') or {}
    if owner_key not in beacons:
        return False
    p_action = p_action or kit_action(owner, 'skillB', 'wings')
    if not p_action or owner.get('hp', 0) <= 0 or battle._buff(owner, 'camille_wild') is not None:
        return False
    beacons.pop(owner_key, None)
    heal_hp, heal_ap, stun_turns, curse_layers = p_action[19:23]
    heal_hp = equipment_mechanic_value(battle._config, owner, 'kaisa_beacon_heal_hp', float(heal_hp))
    heal_ap = equipment_mechanic_value(battle._config, owner, 'kaisa_beacon_heal_ap', float(heal_ap))
    team_num = battle._team_number(owner)
    roster = battle.a if team_num == 1 else battle.b
    foes = battle.b if team_num == 1 else battle.a
    heal_amt = to_int(owner['hp_max'] * heal_hp + battle._get_damage(owner) * heal_ap)
    for ally in list(roster):
        if owner.get('battle_form')!='spec2' and ally.get('hp', 0) > 0 and ally.get('line') == target.get('line'):
            battle._injured(ally, heal_amt, 4, source=owner)
    if target.get('hp', 0) > 0:
        already_cc = battle._buff(target, 'stun') is not None or battle._buff(target, 'camille_wild') is not None
        if not already_cc:
            _apply_debuff(battle, owner, target, 'stun', int(stun_turns), 0)
        else:
            toward_owner = 1 if team_num == 1 else -1
            lane_foes = [
                u for u in foes
                if u.get('hp', 0) > 0 and u is not target and u.get('line') == target.get('line')
                and battle._buff(u, 'stun') is None and battle._buff(u, 'camille_wild') is None
            ]
            lane_heroes = [u for u in lane_foes if battle._get_type(u) == 1 and not battle._buff(u, 'summon')]
            pool = lane_heroes or lane_foes
            if pool:
                secondary = max(pool, key=lambda u: u['pos'] * toward_owner)
                _apply_debuff(battle, owner, secondary, 'stun', int(stun_turns), 0)
            else:
                _add_curse(battle, owner, target, int(curse_layers))
    st = calibrate(battle, owner)
    round_now = int(getattr(battle, 'round_index', 0))
    burst_marks = target.setdefault('_champ_kaisa_burst_round', {})
    if (st and st['stance'] == 'blade' and st['burst'] > 0
            and target.get('hp', 0) > 0 and owner.get('hp', 0) > 0
            and burst_marks.get(owner_key) != round_now):
        burst_marks[owner_key] = round_now
        _hit(battle, owner, target, st['burst'], 2)
    return True


def apply_beacon(battle, owner, target, duration=2):
    if owner.get('hp', 0) <= 0:
        return
    p_action = kit_action(owner, 'skillB', 'wings')
    if p_action:
        detonate_beacon(battle, owner, target, p_action)
    if owner.get('hp', 0) <= 0 or target.get('hp', 0) <= 0:
        return
    reduce_rate = float(p_action[17]) if p_action else 0.15
    cap = int(p_action[18]) if p_action else 2
    owner_key = id(owner)
    foes = battle.b if battle._team_number(owner) == 1 else battle.a
    holders = [
        u for u in foes
        if u.get('hp', 0) > 0 and u is not target and owner_key in (u.get('_champ_kaisa_beacons') or {})
    ]
    while len(holders) >= cap:
        oldest = min(holders, key=lambda u: u['_champ_kaisa_beacons'][owner_key]['seq'])
        oldest['_champ_kaisa_beacons'].pop(owner_key, None)
        holders.remove(oldest)
    seq = getattr(battle, '_champ_kaisa_seq', 0) + 1
    battle._champ_kaisa_seq = seq
    target.setdefault('_champ_kaisa_beacons', {})[owner_key] = {
        'owner': owner,
        'rounds': int(duration),
        'reduce': reduce_rate,
        'seq': seq,
    }


def detonate_lane_beacon(battle, kaisa, lane, p_action=None, max_seq=None):
    if kaisa.get('hp', 0) <= 0 or battle._buff(kaisa, 'camille_wild') is not None:
        return False
    p_action = p_action or kit_action(kaisa, 'skillB', 'wings')
    if not p_action:
        return False
    team_num = battle._team_number(kaisa)
    foes = battle.b if team_num == 1 else battle.a
    toward_kaisa = 1 if team_num == 1 else -1
    owner_key = id(kaisa)
    marked = [
        u for u in foes
        if u.get('hp', 0) > 0 and u.get('line') == lane
        and owner_key in (u.get('_champ_kaisa_beacons') or {})
        and (max_seq is None or u['_champ_kaisa_beacons'][owner_key]['seq'] <= max_seq)
    ]
    if not marked:
        return False
    victim = max(marked, key=lambda u: u['pos'] * toward_kaisa)
    if hasattr(battle, 'context'):
        with battle.context(kaisa, 'passive'):
            return detonate_beacon(battle, kaisa, victim, p_action)
    return detonate_beacon(battle, kaisa, victim, p_action)


def flush_queued_detonations(battle, ctx):
    queued = ctx.get('champ_kaisa_detonates')
    if not queued:
        return
    ctx['champ_kaisa_detonates'] = []
    for kaisa, lane, max_seq, p_action in queued:
        detonate_lane_beacon(battle, kaisa, lane, p_action, max_seq)


def on_unit_relined(battle, mover, old_line, new_line, forced=False):
    if forced or old_line == new_line or mover.get('hp', 0) <= 0:
        return
    if battle._get_type(mover) != 1 or battle._buff(mover, 'summon') is not None:
        return
    if getattr(battle, '_champ_kaisa_escort_busy', False):
        return
    team_num = battle._team_number(mover)
    roster = battle.a if team_num == 1 else battle.b
    round_now = int(getattr(battle, 'round_index', 0))
    active_ctx = battle._context(mover) if hasattr(battle, '_context') else None
    defer = active_ctx is not None and active_ctx.get('kind') == 'active'
    max_seq = getattr(battle, '_champ_kaisa_seq', 0)
    battle._champ_kaisa_escort_busy = True
    try:
        for kaisa in list(roster):
            if kaisa.get('hp', 0) <= 0 or battle._buff(kaisa, 'camille_wild') is not None:
                continue
            p_action = kit_action(kaisa, 'skillB', 'wings')
            if not p_action:
                continue
            calibrate(battle, kaisa)
            ck = kaisa['_champ_kaisa']
            if ck.get('escort_round') != round_now:
                ck['escort_round'] = round_now
                ck['escort_count'] = 0
            cap = int(mechanic_value(battle._config, kaisa, 'champ_kaisa_escort_cap', p_action[11]))
            if ck['escort_count'] >= cap:
                continue
            ck['escort_count'] += 1
            purify_n, sh_hp, sh_ap, steel_val, turns = p_action[12:17]
            steel_turns = int(mechanic_value(battle._config, kaisa, 'champ_kaisa_escort_steel_turns', turns))
            shield_val = to_int(kaisa['hp_max'] * float(sh_hp) + battle._get_damage(kaisa) * float(sh_ap))
            if mover.get('hp', 0) > 0:
                _add_purify(battle, mover, int(purify_n))
                battle._add_buff(mover, 'shield', int(turns), shield_val, source=kaisa)
            remainers = [
                u for u in roster
                if u is not mover and u.get('hp', 0) > 0 and u.get('line') == old_line
            ]
            if remainers:
                rear = min(remainers, key=lambda u: u['hp'] / max(1, u['hp_max']))
                battle._add_buff(rear, 'shield', int(turns), shield_val, source=kaisa)
                battle._add_buff(rear, 'steel', steel_turns, float(steel_val), source=kaisa)
            if defer:
                active_ctx.setdefault('champ_kaisa_detonates', []).append((kaisa, new_line, max_seq, p_action))
            else:
                detonate_lane_beacon(battle, kaisa, new_line, p_action, max_seq)
    finally:
        battle._champ_kaisa_escort_busy = False


def execute(battle, owner, ability, action):
    if ability == 'wings' or owner.get('hp', 0) <= 0:
        return False
    foes = [u for u in battle.opponents(owner) if u.get('hp', 0) > 0]
    if not foes:
        return False
    st = calibrate(battle, owner)
    team_num = battle._team_number(owner)
    toward_owner = 1 if team_num == 1 else -1

    if ability == 'seeker':
        sh_hp, sh_ap, stand_dist, radius, max_lane, phys_atk, push_dist, lance_atk, curse_n, duration = action[4:14]
        sh_val = to_int(owner['hp_max'] * float(sh_hp) + battle._get_damage(owner) * float(sh_ap))
        battle._add_buff(owner, 'shield', int(duration), sh_val, source=owner)

        lane_foes = [u for u in foes if u.get('line') == owner.get('line') and u.get('hp', 0) > 0]
        if lane_foes and owner.get('battle_form')!='spec1':
            front = max(lane_foes, key=lambda u: u['pos'] * toward_owner)
            if not battle._rooted(owner):
                dest = max(0, min(battle._LINE_POS, front['pos'] + toward_owner * int(stand_dist)))
                battle._reline(owner, owner['line'], dest)
                if battle._skill_motion_interrupted(owner):
                    return True
            nearby = sorted(
                (u for u in lane_foes if u is not front and abs(u['pos'] - front['pos']) <= radius),
                key=lambda u: abs(u['pos'] - front['pos']),
            )
            victims = [front, *nearby[:max(0, int(max_lane) - 1)]]
            for victim in victims:
                if owner.get('hp', 0) > 0 and victim.get('hp', 0) > 0:
                    hit = _hit(battle, owner, victim, float(phys_atk), 1)
                    if owner.get('battle_form')!='spec2' and victim.get('hp', 0) > 0 and push_dist > 0 and not battle._buff(victim, 'purify'):
                        battle._check_move(victim, False, int(push_dist), forced=True)
                    if hit:
                        detonate_beacon(battle, owner, victim)

        if owner.get('hp', 0) <= 0:
            return True
        foes = [u for u in battle.opponents(owner) if u.get('hp', 0) > 0]
        if foes:
            other_foes = [u for u in foes if u.get('line') != owner.get('line')]
            pool = other_foes or foes
            heroes = [u for u in pool if battle._get_type(u) == 1 and not battle._buff(u, 'summon')]
            candidates = heroes or pool
            unmarked = [u for u in candidates if id(owner) not in (u.get('_champ_kaisa_beacons') or {})]
            lance_target = max(unmarked or candidates, key=battle._get_damage)
            lance_hit = _hit(battle, owner, lance_target, float(lance_atk), 2, sure_hit=True)
            if lance_hit and owner.get('hp', 0) > 0:
                if lance_target.get('hp', 0) > 0:
                    _add_curse(battle, owner, lance_target, int(curse_n))
                apply_beacon(battle, owner, lance_target, int(duration))
                if owner.get('hp', 0) > 0 and lance_target.get('hp', 0) > 0:
                    apply_stance_debuff(battle, owner, lance_target, int(duration))
        return True

    if ability == 'apex':
        if battle._rooted(owner):
            return False
        (land_dist, gather_dist, max_foes, mag_atk, mag_hp, duration, purify_n,
         ally_sh_hp, ally_sh_ap, share_rate, strong_val, hit_val, flee_val) = action[4:17]
        roster = battle.a if team_num == 1 else battle.b
        solo = not any(u is not owner and u.get('hp', 0) > 0 and u.get('line') == owner.get('line') for u in roster)
        if solo:
            pool = [u for u in foes if u.get('line') == owner.get('line')]
            if not pool:
                return False
        else:
            other_foes = [u for u in foes if u.get('line') != owner.get('line')]
            pool = other_foes or foes
        heroes = [u for u in pool if battle._get_type(u) == 1 and not battle._buff(u, 'summon')]
        candidates = heroes or pool
        marked = [u for u in candidates if id(owner) in (u.get('_champ_kaisa_beacons') or {})]
        primary = max(marked or candidates, key=battle._get_damage)

        target_lane = primary['line']
        lane_foes = [u for u in foes if u.get('hp', 0) > 0 and u.get('line') == target_lane]
        front = max(lane_foes, key=lambda u: u['pos'] * toward_owner)
        dest = max(0, min(battle._LINE_POS, front['pos'] + toward_owner * int(land_dist)))
        if not battle._reline(owner, target_lane, dest):
            return False
        if owner.get('hp', 0) <= 0:
            return True

        lane_foes = [u for u in battle.opponents(owner) if u.get('hp', 0) > 0 and u.get('line') == target_lane]
        if lane_foes:
            front = max(lane_foes, key=lambda u: u['pos'] * toward_owner)
            for foe in lane_foes:
                if foe is not front and not battle._buff(foe, 'purify'):
                    gap = abs(front['pos'] - foe['pos'])
                    step = min(int(gather_dist), gap)
                    if step > 0:
                        battle._check_move(foe, True, step, forced=True)
            ordered = sorted(lane_foes, key=lambda u: -u['pos'] * toward_owner)
            victims = [primary, *(u for u in ordered if u is not primary)][:int(max_foes)] if primary in ordered else ordered[:int(max_foes)]
            for victim in victims:
                if owner.get('hp', 0) > 0 and victim.get('hp', 0) > 0:
                    hit = mag_atk > 0 and _hit(battle, owner, victim, float(mag_atk), 2)
                    if owner.get('hp', 0) > 0 and victim.get('hp', 0) > 0 and mag_hp > 0:
                        hp_ratio = owner['hp_max'] * float(mag_hp) / max(1, battle._get_damage(owner))
                        hit = _hit(battle, owner, victim, hp_ratio, 2, no_crit=True) or hit
                    if hit:
                        apply_beacon(battle, owner, victim, int(duration))
            if owner.get('hp', 0) > 0 and primary.get('hp', 0) > 0:
                apply_stance_debuff(battle, owner, primary, int(duration))

        if owner.get('hp', 0) <= 0:
            return True
        lane_allies = [u for u in roster if u.get('hp', 0) > 0 and u.get('line') == owner.get('line')]
        sh_val = to_int(owner['hp_max'] * float(ally_sh_hp) + battle._get_damage(owner) * float(ally_sh_ap))
        is_guard = st and st['stance'] == 'guard'
        for ally in lane_allies:
            _add_purify(battle, ally, int(purify_n))
            battle._add_buff(ally, 'shield', int(duration), sh_val, source=owner)
            if not is_guard:
                battle._add_buff(ally, 'strong', int(duration), float(strong_val), source=owner)
                battle._add_buff(ally, 'hitup', int(duration), int(hit_val), source=owner)
        if is_guard:
            battle._add_buff(owner, 'taunt', int(duration), 0, source=owner)
            battle._add_buff(owner, 'bless', int(duration), 1, source=owner)
            owner.setdefault('_champ_kaisa', {}).update(share_rounds=int(duration), share_rate=float(share_rate))
        else:
            battle._add_buff(owner, 'fleeup', int(duration), int(flee_val), source=owner)
        return True
    return False
