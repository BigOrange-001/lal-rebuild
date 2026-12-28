"""December spectral Fiddlesticks, DJ Sona and Annie battle rules."""
from form_group_c import form_c
from battle_engine import _DEBUFFS
from december_battle_106 import coefficient
from new_skin_bonds_104 import mechanic_value


def allies(battle, owner, lane=False):
    return [unit for unit in owner['_team'] if unit['hp'] > 0 and (not lane or unit['line'] == owner['line'])]


def melody_count(battle, dj):
    opening = int(mechanic_value(battle._config, dj, 'dj_opening_melodies', 1))
    return opening + battle.state(dj).get('dj_unlock', 0)


def melodies(battle, dj):
    battle._reading_dj_stats = True
    try:
        values = {key: getattr(battle, '_get_' + key)(dj) for key in ('hit', 'crit', 'tough', 'flee')}
    finally:
        battle._reading_dj_stats = False
    keys = sorted(values, key=values.get, reverse=True)
    count = melody_count(battle, dj)
    return {key: values[key] for key in keys[:count]}


def aura(battle, unit, key):
    if getattr(battle, '_reading_dj_stats', False):
        return 0
    return sum(int(melodies(battle, dj).get(key, 0) * (.7 if dj.get('battle_form') == 'spec2' else .5)) for dj in unit.get('_team', ())
               if dj is not unit and has_passive(dj, 'dec_dj_p')
               and dj['line'] == unit['line'] and dj['hp'] > 0)


def interrupt(battle, unit):
    if battle.state(unit).pop('fiddle_drain', False):
        unit['_skill_cd'] = 1


def tibbers_hit(battle, pet, target):
    owner = battle.state(pet).pop('tibbers_command')
    if owner['hp'] <= 0 or not has_skill(owner, 'skill', 'skin2_1221_0'):
        return
    spec = battle.six_star_row(owner['skill']).get('annie_companion_105', {})
    values = dict(zip(spec.get('keys', ()), spec.get('values', ())))
    if values.get('command') and target['hp'] > 0:
        with battle.context(owner, 'passive'):
            battle._native_damage(owner, target, values['command'], 2)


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
        songs = melodies(battle, owner)
        if owner.get('battle_form') == 'spec1':
            songs = [state.get('solo_melody', next(iter(songs)))]
        for key in songs:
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
        if melody_count(battle, owner) < 4:
            state['dj_unlock'] = state.get('dj_unlock', 0) + 1
        else:
            for unit in foes:
                battle._native_damage(owner, unit, battle._true_skill_coefficient(coefficient(skill,4,5.2)), 3)
                if unit['hp'] > 0:
                    battle._add_buff(unit, 'stun', 2, source=owner)
    elif kind == 'skin2_1221_0':
        lane = battle.six_star_lane(owner, front=True)
        if not lane:
            return False
        values = battle.master_skin_values(skill)
        for target, key in zip(lane, ('hit',) if owner.get('battle_form') == 'spec2' else ('hit', 'splash')):
            battle._native_damage(owner, target, values[key], 2)
            if owner.get('battle_form') == 'spec2' and battle._ability_last_hit and target['hp'] > 0:
                battle.control(owner, target, 'stun', 1)
        pet = state.get('tibbers')
        if pet and pet['hp'] > 0:
            battle.state(pet)['tibbers_command'] = owner
            pet['_ability_focus'] = lane[0]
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
    if has_passive(owner, 'dec_fiddle_p') or state.get('fiddle_drain') or state.get('fiddle_ghost'):
        if name == 'death':
            interrupt(battle, owner)
            state.pop('fiddle_ghost', None)
        elif name == 'turn_end' and state.get('fiddle_drain') and owner['hp'] > 0:
            damage, recovery = state['fiddle_drain']
            total = 0
            enemies=battle.opponents(owner)
            if form_c(owner)==1:
                enemies=sorted((u for u in enemies if battle.hero(u)), key=lambda u:u['hp']/u['hp_max'])[:1]
            for unit in enemies:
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
                    battle._native_damage(owner, unit, battle._true_skill_coefficient(2.4), 3)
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
                        battle._injured(unit, int(overflow*(.9 if form_c(owner)==2 else .5)), 4, source=owner, fixed_recovery=True)
            finally:
                del state['fiddle_sharing']
    elif name == 'basic_attack' and has_passive(owner, 'dec_dj_p') and owner.get('battle_form') != 'spec2' and target and not getattr(battle, '_dj_focus', False):
        lane_focus(battle, owner, target)


def has_passive(unit, kind):
    return has_skill(unit, 'skillB', kind)


def has_skill(unit, slot, kind):
    actions = (unit.get(slot) or {}).get('skills') or []
    return bool(actions and actions[0][:2] == ['manual_ability',kind])


def idol_response(battle, owner, target):
    before = target['hp']
    with battle.context(owner, 'passive'):
        solo = owner.get('battle_form') == 'spec1'
        for _ in range(3 if solo else 2):
            if min(owner['hp'],target['hp']) > 0:
                battle._native_damage(owner,target,2.5 if solo else 1.75,2)
    if solo:
        return
    amount = int((.9 if owner.get('battle_form') == 'spec2' else .66) * max(0,before-max(0,target['hp'])))
    if amount:
        for ally in allies(battle,owner,True):
            battle._injured(ally,amount,4,source=owner,fixed_recovery=True)


def lane_focus(battle, owner, target):
    battle._focus_fire(allies(battle, owner, True), target)


def hunter_knock(battle, owner, target, heavy=False):
    if owner.get('battle_form')=='spec1' or target['hp'] <= 0:
        return
    battle._check_move(target,False,800 if heavy else 150,forced=True)
    if target['pos'] == (battle._LINE_POS if battle._team_number(target)==1 else 0):
        battle._native_damage(owner,target,8 if heavy else 1.8,1)
        if target['hp'] > 0:
            battle.control(owner,target,'stun',1)


def tour_clone(battle, owner, lane, hunter, ratio):
    unit = battle._spawn_summon(owner,owner['aid'],ratio,4 if hunter else 2,
                               position_anchor={'line':lane,'pos':owner['pos']},spawn_distance=0)
    if unit:
        unit['leader_skill'] = None
        unit['skill'] = owner.get('skill') if hunter else None
        if hunter: unit['battle_form'] = owner.get('battle_form')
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
            for shot in range(1 if owner.get('battle_form')=='spec2' else 3):
                if target['hp']<=0 or owner['hp']<=0:
                    break
                damage = coefficient(skill,4,.75) * (coefficient(skill,5,1) if shot==2 else 1)
                battle._native_damage(owner,target,battle._true_skill_coefficient(damage),3)
                if battle._ability_last_hit and has_passive(owner,'dec_hunter_p'):
                    hunter_knock(battle,owner,target,owner.get('battle_form')=='spec2')
            return True
        battle._native_damage(owner,target,battle._true_skill_coefficient(coefficient(skill,4,1)),3)
    if target['hp']>0:
        from hero_adjustment_battle_107 import pull
        front = battle.six_star_lane(owner, front=True)
        if front:
            pull(battle, owner, target, 500, front[0])
        if kind=='dec_idol_n':
            if owner.get('battle_form') == 'spec2':
                for ally in allies(battle, owner, True):
                    battle._add_buff(ally, 'strong', 1, .6, source=owner)
            else:
                battle._remove_all_good(target, 2)
            battle._add_buff(target,'sunder',1,1,source=owner)
        lane_focus(battle,owner,target)
    return True


def annie_status(battle, owner, kind):
    """Resolve the original skin's post-application callback once per chain."""
    if kind not in _DEBUFFS and kind != 'exposed':
        return
    if not has_passive(owner, 'skin2_1221_2') or owner['hp'] <= 0 or battle._buff(owner, 'camille_wild'):
        return
    state = battle.state(owner)
    spec = battle.six_star_row(owner['skillB']).get('annie_core_105')
    if not spec or state.get('annie_next', 0) > state['serial']:
        return
    state['annie_next'] = state['serial'] + spec['cooldown'] + 1
    with battle.context(owner, 'passive'):
        team = allies(battle, owner)
        for unit in team:
            battle._remove_all_debuff(unit)
            s = battle.state(unit)
            s['annie_until'] = max(s.get('annie_until', 0), s['serial'] + spec['purify_rounds'])
        if owner.get('battle_form') == 'spec1':
            for unit in team:
                if battle.hero(unit):
                    battle.ranged_heal(owner, unit, owner['hp_max'] * .25)
                    battle.ranged_shield(owner, unit, owner['hp_max'] * .25)
            return
        for foe in battle.opponents(owner):
            for key in ('weak', 'sunder'):
                value = spec[key]
                battle._add_buff(foe, key, spec['debuff_rounds'], value / (1 - value), source=owner)
            battle._add_manual_skill_dot(foe, 'annie_core_105_' + str(state['index']), 'poison',
                                         int(battle._get_damage(owner)*spec['poison_ap']), 0,
                                         spec['debuff_rounds'], owner, 6, True)
            if spec.get('stun_enabled'):
                battle._add_buff(foe, 'stun', spec['control_rounds'], source=owner)
            battle._add_buff(foe, 'silence', spec['control_rounds'], source=owner)


def exposed(battle, target):
    state = battle.state(target)
    mark = state.get('apple_exposed')
    return mark if mark and mark[0]['hp'] > 0 and state['serial'] < mark[1] else None


def apple_cast(battle, owner, kind, skill):
    lane = battle.six_star_lane(owner, front=True)
    values = battle.master_skin_values(skill)
    if kind == 'skin2_1204_0':
        if not lane:
            return False
        target = max(lane, key=lambda u: abs(u['pos']-owner['pos']))
        if owner.get('battle_form') != 'spec1':
            battle.ranged_pull(target, owner['pos'], battle._LINE_POS)
        battle._native_damage(owner, target, values['hit'], 1)
        if battle._ability_last_hit and target['hp'] > 0:
            if owner.get('battle_form') != 'spec2':
                battle.control(owner, target, 'stun', 1)
            state = battle.state(target)
            if state['serial'] >= state.get('annie_until', 0):
                state['apple_exposed'] = (owner, state['serial'] + 2, values['exposedAmp'])
                annie_status(battle, target, 'exposed')
    else:
        for ally in allies(battle, owner, True):
            battle.add_purify_charges(ally, 1)
            battle.ranged_shield(owner, ally, battle._get_damage(owner)*values['shield'])
        for target in lane:
            battle._native_damage(owner, target, values['hit'], 2)
            mark = exposed(battle, target)
            if mark and mark[0] is owner:
                battle.control(owner, target, 'silence', 1)
    return True


def apple_incoming(battle, source, target, amount):
    mark = exposed(battle, target)
    if mark:
        amount *= 1 + mark[2]
    mark = exposed(battle, source)
    if mark:
        owner = mark[0]
        battle.state(source).pop('apple_exposed', None)
        if not has_passive(owner, 'skin2_1204_2'):
            return amount
        values = battle.master_skin_values(owner['skillB'])
        recipients = allies(battle, owner, True) if owner.get('battle_form') == 'spec1' else [target]
        for ally in recipients:
            battle._add_buff(ally, 'shield', 1, battle._get_damage(owner)*values['shield'], source=owner)
    return amount


def apple_death(battle, unit):
    mark = exposed(battle, unit)
    if mark:
        owner = mark[0]
        battle.state(unit).pop('apple_exposed', None)
        if not has_passive(owner, 'skin2_1204_2'):
            return
        ally = battle.ranged_low(allies(battle, owner, True))
        if ally:
            values = battle.master_skin_values(owner['skillB'])
            battle.ranged_heal(owner, ally, battle._get_damage(owner)*values['heal'])
