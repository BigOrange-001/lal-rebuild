"""Independent equipment channel used by both offline battle engines.

Snapshots carry no executable code. Entries are generated from owned relics;
the Abyss mode builds clean standardized snapshots without this channel.
"""
from contextlib import contextmanager
from combat_math import to_int


DERIVED_ORIGINS = ('relic_reflect', 'relic_burst')


def effects(unit):
    if not unit or unit.get('abyss_standardized'): return []
    return unit.get('equip_passives') or []


def effect(unit, kind):
    return next((e for e in effects(unit) if e['id']==kind),None)


def trace(battle, event, owner, target=None, **fields):
    if not hasattr(battle,'equip_events'): battle.equip_events=[]
    battle.equip_events.append({'event':event,'round':battle.round_index,
        'owner':owner.get('_owner_token',owner.get('aid')),
        'target':(target or owner).get('_owner_token',(target or owner).get('aid')),**fields})


@contextmanager
def origin(battle, name):
    previous = getattr(battle,'_equip_origin',None)
    battle._equip_origin = name
    try: yield
    finally: battle._equip_origin = previous


def initialize(battle):
    if getattr(battle,'_equip_initialized',False): return
    battle._equip_initialized = True
    battle.equip_events = []
    for roster in (battle.a,battle.b):
        for unit in roster: unit['_team'] = roster
        captains = [u for u in roster if u.get('leader') and u.get('hp',0)>0]
        for captain in captains:
            for kind in (15,16,37,38):
                affix = effect(captain,kind)
                if not affix: continue
                value = affix['value']
                for target in roster:
                    if target.get('abyss_standardized'): continue
                    if kind==15:
                        target['_equip_reduction'] = 1-(1-target.get('_equip_reduction',0))*(1-value)
                    elif kind==16:
                        target['ap'] = int(target['ap']*(1+value))
                    elif kind==37:
                        target['hp_max'] = int(target['hp_max']*(1+value))
                        target['hp'] = min(target['hp_max'],int(target['hp']*(1+value)))
                    else:
                        stats = target.setdefault('new_4attrs',{})
                        for key in ('hit','crit'):
                            stats[key] = int(stats.get(key,0)*(1+value))
                    trace(battle,'captain_aura',captain,target,kind=kind,value=value)
        for unit in roster:
            for affix in effects(unit):
                kind = affix['id']
                if kind==1:
                    shield(battle,unit,unit,int(unit['hp_max']*affix['value']),3,'entry_shield')
                elif kind==19 and unit.get('leader') and unit.get('leader_skill'):
                    preparation = int((unit['leader_skill'].get('pl') or [0])[0])
                    unit['_skill_cd_leader'] = max(0,preparation-2)
                    trace(battle,'leader_preparation',unit,value=unit['_skill_cd_leader'])
                elif kind==28 and unit.get('skill'):
                    unit['_skill_cd'] = 0
                    trace(battle,'normal_preparation',unit,value=0)
                elif kind==29:
                    for _ in range(2):
                        battle._add_buff(unit,'purify',1,0,source=unit)
                    shield(battle,unit,unit,int(unit['hp_max']*affix['value']),2,'purify_shield')


def shield(battle, source, target, amount, duration, event):
    with origin(battle,'relic_shield'):
        battle._add_buff(target,'shield',duration,amount,source=source)
    trace(battle,event,source,target,amount=amount,duration=duration)


def amplify_healing(source, amount):
    affix = effect(source,14)
    return int(amount*(1+affix['value'])) if affix else amount


def amplify_shield(source, kind, amount):
    return amplify_healing(source,amount) if kind=='shield' else amount


def active_normal(battle, source):
    stack = getattr(battle,'_equip_casts',[])
    manual = getattr(battle,'_context',lambda owner:None)(source)
    if manual and manual.get('kind')!='active':return None
    if source and stack and stack[-1]['owner'] is source and stack[-1]['slot']=='skill' and not source.get('abyss_standardized'):
        return stack[-1]
    return None


@contextmanager
def casting(battle, owner, slot):
    if not hasattr(battle,'_equip_casts'): battle._equip_casts=[]
    affix = (owner.get(slot) or {}).get('abyss_relic_A')
    entry = {'owner':owner,'slot':slot,'affix':affix,'hit':set()}
    capture = slot=='skill' and (affix or effect(owner,28))
    existing = {id(v) for u in battle.a+battle.b for v in (u.get('_ability') or {}).values() if isinstance(v,dict)} if capture else set()
    battle._equip_casts.append(entry)
    try: yield
    finally:
        if capture:
            for unit in battle.a+battle.b:
                for key,value in (unit.get('_ability') or {}).items():
                    if isinstance(value,dict) and id(value) not in existing and (
                        (unit is owner and key in ('zone','channel')) or
                        (isinstance(key,tuple) and key[0]=='bomb' and value.get('owner') is owner)):
                        value['_equip_affix'] = entry['affix']
                        value['_equip_hits'] = entry['hit']
        battle._equip_casts.pop()


@contextmanager
def delayed_cast(battle, owner, data):
    if '_equip_affix' not in data:
        yield
        return
    if not hasattr(battle,'_equip_casts'):battle._equip_casts=[]
    battle._equip_casts.append({'owner':owner,'slot':'skill','affix':data['_equip_affix'],
                               'hit':data.setdefault('_equip_hits',set()),'delayed':True})
    try: yield
    finally: battle._equip_casts.pop()


def conversion(battle, source):
    ctx = active_normal(battle,source)
    affix = ctx['affix'] if ctx else None
    return affix['value'] if affix and affix['id']==20 else 0


def penetration(battle, source):
    ctx = active_normal(battle,source)
    affix = ctx['affix'] if ctx else None
    return affix['value'] if affix and affix['id']==24 else 0


def roster_for(battle, unit):
    return battle.a if battle._team_number(unit)==1 else battle.b


def modify_damage(battle, source, target, amount, damage_type, dot_kind, is_crit=False, derived=False):
    before = amount
    derived_relic = getattr(battle,'_equip_origin',None) in DERIVED_ORIGINS
    direct = damage_type in (1,2,3) and not dot_kind
    if source and not derived_relic:
        round_index = battle.round_index
        ctx = active_normal(battle,source) if direct else None
        affix = effect(source,2)
        if affix and round_index==0: amount = to_int(amount*(1+affix['value']))
        affix = effect(source,26)
        if affix and round_index>=1: amount = to_int(amount*(1+affix['value']*min(4,round_index)))
        affix = effect(source,28)
        if affix and round_index==0 and ctx: amount = to_int(amount*(1+affix['value']))
        teamwork, lone = effect(source,17), effect(source,25)
        if teamwork or lone:
            count = sum(u is not source and u.get('hp',0)>0 and u.get('line')==source.get('line')
                        for u in roster_for(battle,source))
            if teamwork and count: amount = to_int(amount*(1+teamwork['value']*count))
            if lone and not count: amount = to_int(amount*(1+lone['value']))
        affix = effect(source,31)
        if affix and battle._buff_value(source,'shield')>0: amount = to_int(amount*(1+affix['value']))
        affix = effect(source,35)
        if affix:
            hp_max = source['hp_max']
            steps = min(9,max(0,int((hp_max-max(0,source['hp']))*10//max(1,hp_max))))
            if steps: amount = to_int(amount*(1+affix['value']*steps))
        affix = effect(source,40)
        if affix and (stacks := min(4,source.get('_equip_ally_deaths',0))):
            amount = to_int(amount*(1+affix['value']*stacks))
        affix = effect(source,33)
        if affix and is_crit and direct: amount = to_int(amount*(1+affix['value']))
        affix = ctx['affix'] if ctx else None
        if affix:
            ratio = target.get('hp',0)/max(1,target.get('hp_max',1))
            if affix['id']==8 and ratio>.5 or affix['id']==9 and ratio<.5:
                amount = to_int(amount*(1+affix['value']))
    reduction = target.get('_equip_reduction',0) if not target.get('abyss_standardized') else 0
    amount = to_int(amount*(1-reduction)) if reduction else amount
    affix = effect(target,34)
    if affix and direct and not derived and not derived_relic and source is not None and battle._team_number(source)!=battle._team_number(target):
        cap = to_int(target['hp_max']*.3)
        if amount>cap: amount = cap+to_int((amount-cap)*(1-affix['value']))
    if amount!=before:trace(battle,'damage_adjust',source or target,target,before=before,after=amount)
    return amount


def shield_multiplier(source):
    affix = effect(source,12)
    return 1+affix['value'] if affix else 1


def use_round_charge(battle, owner, key, limit):
    state = owner.setdefault(key,{'round':-1,'count':0})
    if state['round']!=battle.round_index: state.update(round=battle.round_index,count=0)
    if state['count']>=limit: return False
    state['count'] += 1
    return True


def turn_regen(battle, unit):
    affix = effect(unit,36)
    if not affix or unit['hp']<=0: return
    amount = int(max(0,unit['hp_max']-unit['hp'])*affix['value'])
    if amount>0:
        with origin(battle,'relic_regen'):
            healed = -battle._injured(unit,amount,4,source=unit)
        trace(battle,'turn_regen',unit,amount=amount,healed=healed)


def on_event(battle, owner, event, source=None, target=None, amount=0, overheal=0, *, shield_hit=False):
    if not owner: return
    if event=='death' and owner.get('hp',0)<=0:
        on_death(battle,owner)
        return
    if owner.get('hp',0)<=0: return
    if event=='dodge':
        affix = effect(owner,6)
        if affix and use_round_charge(battle,owner,'_equip_dodge',2):
            shield(battle,owner,owner,int(owner['hp_max']*affix['value']),2,'dodge_shield')
    elif event=='heal_done' and overheal>0 and target and target['hp']>0 and getattr(battle,'_equip_origin',None)!='relic_shield':
        affix = effect(owner,30)
        if affix:
            value = min(int(target['hp_max']*affix['cap_rate']),int(overheal*affix['value']))
            if value>0: shield(battle,owner,target,value,2,'overheal_shield')
    elif event=='shield_break' and shield_hit and source and source['hp']>0 and battle._team_number(source)!=battle._team_number(owner):
        affix = effect(owner,32)
        if affix and getattr(battle,'_equip_origin',None) not in DERIVED_ORIGINS and use_round_charge(battle,owner,'_equip_burst',1):
            burst = int(owner['hp_max']*affix['value'])
            if burst>0:
                trace(battle,'shield_burst',owner,source,amount=burst,source_tag='relic_burst')
                with origin(battle,'relic_burst'):
                    battle._injured(source,burst,3,source=owner,derived=True)
    elif event=='kill' and target and battle._team_number(target)!=battle._team_number(owner):
        affix = effect(owner,27)
        if affix and use_round_charge(battle,owner,'_equip_triumph',1):
            raw_heal = int(owner['hp_max']*affix['value'])
            with origin(battle,'relic_triumph'):
                healed = -battle._injured(owner,raw_heal,4,source=owner)
            if owner.get('skill'):
                context = active_normal(battle,owner)
                if (owner.get('_equip_rearming_normal') and context and not context.get('delayed')
                        and getattr(battle,'_equip_origin',None) not in DERIVED_ORIGINS):
                    owner['_equip_cd_refund'] = owner.get('_equip_cd_refund',0)+1
                else:
                    owner['_skill_cd'] = max(-1,int(owner.get('_skill_cd',0))-1)
            trace(battle,'triumph',owner,amount=raw_heal,healed=healed)


def on_death(battle, owner):
    allies = [ally for ally in roster_for(battle,owner) if ally is not owner and ally['hp']>0]
    affix = effect(owner,39)
    if affix and not owner.get('_equip_martyr_used'):
        owner['_equip_martyr_used'] = True
        amount = int(owner['hp_max']*affix['value'])
        for ally in allies:
            if ally['hp']<=0: continue
            with origin(battle,'relic_martyr'):
                battle._injured(ally,amount,4,source=owner)
            if ally['hp']>0: battle._add_buff(ally,'purify',1,0,source=owner)
        trace(battle,'martyrdom',owner,amount=amount,allies=len(allies))
    for ally in allies:
        stacks = ally.get('_equip_ally_deaths',0)
        if ally['hp']>0 and stacks<4 and effect(ally,40):
            ally['_equip_ally_deaths'] = stacks+1
            trace(battle,'blood_oath',ally,owner,stacks=stacks+1)


def revive(battle, target):
    affix = effect(target,4)
    if not affix or target.get('_equip_revived'): return False
    target['_equip_revived'] = True
    target['hp'] = max(1,int(target['hp_max']*affix['value']))
    battle._remove_all_debuff(target)
    trace(battle,'revive',target,amount=target['hp'])
    return True


def after_damage(battle, source, target, health_damage, shield_damage, damage_type, dot_kind):
    total = max(0,health_damage)+max(0,shield_damage)
    affix = effect(target,3)
    if affix and not target.get('_equip_recovered') and 0<target.get('hp',0)<target['hp_max']*.5:
        target['_equip_recovered'] = True
        amount = target['hp_max']-target['hp']
        target['hp'] = target['hp_max']
        trace(battle,'full_recovery',target,amount=amount)
        if affix['shield_rate']:
            shield(battle,target,target,int(target['hp_max']*affix['shield_rate']),3,'recovery_shield')
    if source is None or total<=0: return
    affix = effect(source,7)
    if affix and source.get('hp',0)>0:
        amount = int(total*affix['value'])
        with origin(battle,'relic_lifesteal'):
            healed = -battle._injured(source,amount,4,source=source)
        trace(battle,'lifesteal',source,amount=amount,healed=healed,source_tag='relic_lifesteal')
    affix = effect(target,5)
    derived_relic = getattr(battle,'_equip_origin',None) in DERIVED_ORIGINS
    if (affix and damage_type in (1,2,3) and not dot_kind and not derived_relic and
        source.get('hp',0)>0 and battle._team_number(source)!=battle._team_number(target)):
        amount = int(total*affix['value'])
        trace(battle,'reflect',target,source,amount=amount,source_tag='relic_reflect')
        with origin(battle,'relic_reflect'):
            battle._injured(source,amount,3,source=target,derived=True)
    if derived_relic: return
    ctx = active_normal(battle,source)
    affix = ctx['affix'] if ctx else None
    if (not affix or dot_kind or damage_type not in (1,2,3) or
        id(target) in ctx['hit'] or target.get('hp',0)<=0): return
    ctx['hit'].add(id(target))
    kind = affix['id']
    if kind in (10,11):
        # Dedicated DOT layers avoid poison's unrelated native hpMax term.
        dot = {'kind':'burn' if kind==10 else 'poison', 'source':source,
               'amount':int(battle._ap_with_talent(source)*affix['value']), 'left':2}
        if battle._status_immune(target):return
        if getattr(battle, 'six_batch_kayle_immune', lambda unit, kind: False)(target, dot['kind']):return
        if getattr(battle,'yasuo_immune',lambda unit,kind:False)(target,dot['kind']):return
        if battle._buff(target,'purify'):
            # Match native debuff admission via the ordinary buff guard.
            if battle._buff(target,'purify'): battle._remove_buff(target,'purify',consume=True)
            return
        from battle_engine import _Buff
        rows = target.setdefault('_relic_dots', [])
        for existing in rows:
            if existing['kind'] == dot['kind'] and existing['source'] is source:
                existing.update(amount=dot['amount'], left=dot['left'])
                break
        else:
            dot['seq'] = _Buff.next_sequence()
            rows.append(dot)
        battle._status_received(target,dot['kind'])
        trace(battle,'normal_dot',source,target,kind=dot['kind'],amount=dot['amount'],duration=2)
    elif kind==13 and battle.rng.get_random(1000000)<int(affix['value']*1000000):
        battle._add_buff(target,'stun',1,0,source=source)
        trace(battle,'normal_stun',source,target,duration=1)
    elif kind==21:
        apply_status(battle,source,target,'sunder',2,affix['value']/(1-affix['value']))
        trace(battle,'normal_sunder',source,target,duration=2,rate=affix['value'])
    elif kind in (22,23) and battle.rng.get_random(1000000)<int(affix['value']*1000000):
        status = 'silence' if kind==22 else 'curse'
        apply_status(battle,source,target,status,1,0)
        trace(battle,'normal_'+status,source,target,**({'duration':1} if kind==22 else {'layers':1}))


def apply_status(battle, source, target, status, duration, value):
    if battle._status_immune(target): return
    with origin(battle,'relic_status'):
        battle._add_buff(target,status,duration,value,source=source)


def tick_dots(battle, unit):
    for dot in list(unit.get('_relic_dots',[])):
        if unit.get('hp',0)<=0: break
        if not any(active is dot for active in unit.get('_relic_dots',[])):continue
        trace(battle,'dot_tick',dot['source'],unit,kind=dot['kind'],amount=dot['amount'])
        battle._injured(unit,dot['amount'],6 if dot['kind']=='poison' else 7,
                        source=dot['source'],dot_kind=dot['kind'])
        dot['left'] -= 1
        if dot['left']<=0 and dot in unit.get('_relic_dots',[]): unit['_relic_dots'].remove(dot)


def summon_panel(owner, panel):
    affix = effect(owner,18)
    return {key:int(value*(1+affix['value'])) for key,value in panel.items()} if affix else panel
