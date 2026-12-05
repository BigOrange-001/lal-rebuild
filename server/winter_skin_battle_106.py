"""December spectral Fiddlesticks, DJ Sona and Annie battle rules."""
from battle_engine import _DEBUFFS
from december_battle_106 import coefficient


def allies(battle, owner, lane=False):
    return [unit for unit in owner['_team'] if unit['hp'] > 0 and (not lane or unit['line'] == owner['line'])]


def melodies(battle, dj):
    battle._reading_dj_stats = True
    try:
        values = {key: getattr(battle, '_get_' + key)(dj) for key in ('hit', 'crit', 'tough', 'flee')}
    finally:
        battle._reading_dj_stats = False
    keys = sorted(values, key=values.get, reverse=True)
    count = 1 + battle.state(dj).get('dj_unlock', 0)
    return {key: values[key] for key in keys[:count]}


def aura(battle, unit, key):
    if getattr(battle, '_reading_dj_stats', False):
        return 0
    return sum(int(melodies(battle, dj).get(key, 0) / 2) for dj in unit.get('_team', ())
               if dj is not unit and dj.get('aid') == 'A_1228_6' and dj.get('skillB')
               and dj['line'] == unit['line'] and dj['hp'] > 0)


def interrupt(battle, unit):
    if battle.state(unit).pop('fiddle_drain', False):
        unit['_skill_cd'] = 1


def cast(battle, owner, kind, skill):
    state = battle.state(owner)
    foes = battle.opponents(owner)
    if kind.startswith(('dec_hunter_', 'dec_idol_')):
        return tour_cast(battle,owner,kind,skill)
    if kind == 'dec_fiddle_n':
        if state.get('fiddle_drain') or not foes:
            return False
        state['fiddle_drain'] = (coefficient(skill,4,1.75),coefficient(skill,5,.5))
        owner['_ability_cd_override'] = -1
    elif kind == 'dec_fiddle_c':
        battle._remove_all_debuff(owner)
        state['fiddle_ghost'] = True
    elif kind == 'dec_dj_n':
        team = allies(battle, owner)
        lane = allies(battle, owner, True)
        for key in melodies(battle, owner):
            if key == 'hit':
                for unit in team:
                    receipt = {}
                    battle._injured(unit, int(battle._get_damage(owner)*coefficient(skill,4,1.2)), 4, source=owner, receipt=receipt)
                    shield = receipt.get('healing_overflow', 0)//2
                    if shield:
                        battle._add_buff(unit, 'shield', 2, shield, source=owner)
            elif key == 'crit':
                battle.state(max(lane, key=battle._get_damage))['dj_crit'] = 2
            elif key == 'tough':
                target = min(team, key=lambda u: u['hp']/u['hp_max'])
                battle.add_purify_charges(target, 3)
                battle._add_buff(target, 'bless', -1)
            else:
                for unit in lane:
                    unit['_dj_dodge'] = True
    elif kind == 'dec_dj_c':
        if state.get('dj_unlock', 0) < 3:
            state['dj_unlock'] = state.get('dj_unlock', 0) + 1
        else:
            for unit in foes:
                battle._native_damage(owner, unit, battle._true_skill_coefficient(coefficient(skill,4,5.2)), 3)
                if unit['hp'] > 0:
                    battle._add_buff(unit, 'stun', 2, source=owner)
    elif kind == 'skin2_1221_1':
        lane = [u for u in foes if u['line'] == owner['line']]
        if not lane:
            return False
        values = battle.master_skin_values(skill)
        pet = state.get('tibbers')
        if pet and pet['hp'] > 0:
            battle._injured(pet, int(pet['hp_max'] * values['petHeal']), 4, source=owner)
        else:
            pet = battle._spawn_summon(owner, battle.six_star_row(skill)['skin_v2_summon_id'], values['petPanel'], 9999)
            state['tibbers'] = pet
        for unit in (owner, pet):
            if unit and unit['hp'] > 0:
                battle._add_buff(unit, 'shield', 3, unit['hp_max']*.35, source=owner)
        for unit in lane:
            battle._native_damage(owner, unit, values['hit'], 2)
        living = [u for u in lane if u['hp'] > 0]
        if living:
            battle._add_buff(min(living, key=lambda u: abs(u['pos']-owner['pos'])), 'stun', 1, source=owner)
    else:
        return False
    return True


def event(battle, owner, name, target, overflow):
    state = battle.state(owner)
    if owner['aid'] == 'A_1218_6' or state.get('fiddle_drain') or state.get('fiddle_ghost'):
        if name == 'death':
            interrupt(battle, owner)
            state.pop('fiddle_ghost', None)
        elif name == 'turn_end' and state.get('fiddle_drain') and owner['hp'] > 0:
            damage, recovery = state['fiddle_drain']
            total = 0
            for unit in battle.opponents(owner):
                if owner['hp'] <= 0 or not state.get('fiddle_drain'):
                    break
                before = unit['hp']
                battle._native_damage(owner, unit, damage, 2)
                total += max(0, before-max(0, unit['hp']))
            if total and owner['hp'] > 0:
                battle._injured(owner, int(total*recovery), 4, source=owner)
        elif name == 'turn_start' and state.pop('fiddle_ghost', False) and owner['hp'] > 0:
            for unit in battle.opponents(owner):
                if unit['hp']*2 > unit['hp_max']:
                    battle._remove_buff(unit, 'shield')
                    battle._add_buff(unit, 'curse', 1, source=owner)
                else:
                    battle._native_damage(owner, unit, battle._true_skill_coefficient(1.2), 3)
                    if unit['hp'] > 0:
                        battle._add_buff(unit, 'silence', 2, source=owner)
        elif name == 'healed' and overflow and has_passive(owner,'dec_fiddle_p') and not state.get('fiddle_sharing'):
            state['fiddle_sharing'] = True
            try:
                for unit in allies(battle, owner, True):
                    if unit is owner:
                        continue
                    if unit['hp'] >= unit['hp_max']:
                        battle.add_purify_charges(unit, 1)
                    else:
                        battle._injured(unit, overflow//2, 4, source=owner, fixed_recovery=True)
            finally:
                del state['fiddle_sharing']
    elif name == 'basic_attack' and owner['aid'] == 'A_1228_6' and owner.get('skillB') and target and not getattr(battle, '_dj_focus', False):
        lane_focus(battle, owner, target)


def has_passive(unit, kind):
    return has_skill(unit, 'skillB', kind)


def has_skill(unit, slot, kind):
    actions = (unit.get(slot) or {}).get('skills') or []
    return bool(actions and actions[0][:2] == ['manual_ability',kind])


def idol_response(battle, owner, target):
    before = target['hp']
    with battle.context(owner, 'passive'):
        for _ in range(2):
            if min(owner['hp'],target['hp']) > 0:
                battle._native_damage(owner,target,1.75,2)
    amount = int(.66 * max(0,before-max(0,target['hp'])))
    if amount:
        for ally in allies(battle,owner,True):
            battle._injured(ally,amount,4,source=owner,fixed_recovery=True)


def lane_focus(battle, owner, target):
    previous = getattr(battle, '_dj_focus', False)
    battle._dj_focus = True
    try:
        for ally in allies(battle, owner, True):
            if target['hp'] <= 0:
                break
            if has_passive(ally,'dec_idol_p'):
                idol_response(battle, ally, target)
            elif abs(ally['pos']-target['pos']) <= battle._get_range(ally):
                battle._basic_attack(ally, target, focus=True)
    finally:
        battle._dj_focus = previous


def hunter_knock(battle, owner, target):
    if target['hp'] <= 0:
        return
    battle._check_move(target,False,150,forced=True)
    if target['pos'] == (battle._LINE_POS if battle._team_number(target)==1 else 0):
        battle._native_damage(owner,target,1.8,1)
        if target['hp'] > 0:
            battle.control(owner,target,'stun',1)


def tour_clone(battle, owner, lane, hunter, ratio):
    unit = battle._spawn_summon(owner,owner['aid'],ratio,4 if hunter else 2,
                               position_anchor={'line':lane,'pos':owner['pos']},spawn_distance=0)
    if unit:
        unit['leader_skill'] = None
        unit['skill'] = owner.get('skill') if hunter else None
        unit['skillB'] = owner.get('skillB') if hunter else None
        if hunter and lane==owner['line']:
            side=battle._team_number(owner)
            unit['pos']=battle._get_final_pos(side,lane,owner['pos']+(125 if side==1 else -125))
    return unit


def tour_cast(battle, owner, kind, skill):
    if kind.endswith('_p'):
        return False
    if kind=='dec_hunter_c':
        battle.add_purify_charges(owner,2)
        lanes=sorted(battle.kaisa_open_lanes() | {owner['line']})
        return tour_clone(battle,owner,lanes[lanes.index(owner['line'])-1],True,coefficient(skill,4,1.1)) is not None
    if kind=='dec_idol_c':
        heroes=[u for u in battle.opponents(owner) if battle.hero(u)]
        if not heroes:
            return False
        target=max(heroes,key=lambda u:u.get('_tour_output',0))
        for member in allies(battle,owner,True):
            if not member.get('summon_owner') and battle._get_type(member)!=2:
                tour_clone(battle,member,member['line'],False,coefficient(skill,4,.35))
                if member['line']!=target['line']:
                    dst=target['line']
                    battle._reline(member,dst,battle._get_final_pos(battle._team_number(member),dst,member['pos']))
    else:
        lane=battle.candidates(owner,3-battle._team_number(owner),owner['line'],owner['pos'],battle._LINE_POS,-1,order='front')
        if not lane:
            return False
        target=lane[0]
        if kind=='dec_hunter_n':
            for shot in range(3):
                if target['hp']<=0 or owner['hp']<=0:
                    break
                damage = coefficient(skill,4,.75) * (coefficient(skill,5,1) if shot==2 else 1)
                battle._native_damage(owner,target,battle._true_skill_coefficient(damage),3)
                if battle._ability_last_hit and has_passive(owner,'dec_hunter_p'):
                    hunter_knock(battle,owner,target)
            return True
        battle._native_damage(owner,target,battle._true_skill_coefficient(coefficient(skill,4,1)),3)
    if target['hp']>0:
        battle._check_move(target,True,500,forced=True)
        if kind=='dec_idol_n':
            battle._strip_earliest_good(target)
            battle._strip_earliest_good(target)
            battle._add_buff(target,'sunder',1,1,source=owner)
        lane_focus(battle,owner,target)
    return True
