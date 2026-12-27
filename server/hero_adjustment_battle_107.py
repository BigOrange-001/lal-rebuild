"""Lane-locked skill sequences shared by base, bonded and equipped cards."""
from skill_effects import passive_effect
from six_star_followup_battle_105 import percent_debuff


def pull(b, owner, victim, distance, front):
    if victim is not front:
        distance = min(distance, abs(victim['pos'] - front['pos']))
    if distance > 0:
        b._check_move(victim, True, distance, forced=True)


def execute(b, owner, skill, kind):
    steps = skill['skills']
    lane = b.six_star_lane(owner, abs(skill['pl'][2]), front=True)
    if not lane:
        return False
    front = lane[0]
    state = b.state(owner)
    ctx = b._context(owner)

    def strike(unit, index, forced_crit=False):
        if owner['hp'] <= 0 or unit['hp'] <= 0 or b._skill_motion_interrupted(owner):
            return False
        step = steps[index]
        dtype = 3 if step[0]=='true_damage' else step[2]
        ratio = b._true_skill_coefficient(step[1]) if dtype==3 else step[1]
        previous = ctx.get('six_force_crit', False)
        ctx['six_force_crit'] = forced_crit or previous
        try:
            b._native_damage(owner, unit, ratio, dtype)
            return b._ability_last_hit
        finally:
            ctx['six_force_crit'] = previous

    def heroes(reach):
        return [u for u in b.six_star_lane(owner,reach,front=True,forward=True) if b.hero(u)]

    first = owner.get('battle_form') == 'spec1'
    second = owner.get('battle_form') == 'spec2'
    allies = [u for u in owner.get('_team', ()) if u['hp'] > 0 and u['line'] == owner['line']]
    if kind == 'jarvan_b':
        for unit in allies if first else [owner]:
            b._add_buff(unit,'strong',2,steps[3][1],source=owner)
        if not b.dash(owner,front) or b._skill_motion_interrupted(owner): return True
        landed = strike(front,1)
        if first:
            for unit in allies:
                if b.hero(unit) and unit['hp'] > 0:
                    b._add_buff(unit,'shield',2,int(owner['hp_max']*.25),source=owner)
        elif landed: b.control(owner,front,'stun',1)
    elif kind == 'xin_b':
        for n in range(2,5):
            if front['hp'] <= 0 or owner['hp'] <= 0: break
            b._native_damage(owner,front,steps[0][n],1)
            if first and n == 2 and b._ability_last_hit and front['hp'] > 0:
                b.control(owner,front,'stun',1)
        if second and owner['hp'] > 0:
            b._injured(owner,int(steps[2][1]*b._get_damage(owner)+.06*owner['hp_max']),4,source=owner)
    elif kind == 'pantheon_b':
        for unit in b.six_star_lane(owner,front=True): strike(unit,0)
        if second:
            choices = [u for u in b.six_star_lane(owner,front=True) if b.hero(u)]
            if choices: strike(min(choices,key=lambda u:u['hp']/u['hp_max']),2)
        else:
            if front['hp'] > 0 and (not b.dash(owner,front) or b._skill_motion_interrupted(owner)): return True
            b._add_buff(owner,'shield',2,int(steps[4][1]*owner['hp_max']),source=owner)
            b._add_buff(owner,'steel',2,steps[5][1],source=owner)
            others = [u for u in allies if u is not owner and b.hero(u) and u['hp'] > 0]
            if others:
                ally = min(others,key=lambda u:u['pos'] if b._team_number(owner)==1 else -u['pos'])
                b._add_buff(ally,'shield',2,int(.45*owner['hp_max']),source=owner)
    elif kind == 'katarina_b':
        if first:
            target = min((u for u in b.six_star_lane(owner,front=True) if b.hero(u)),
                         key=lambda u:u['hp']/u['hp_max'],default=front)
            if not b.dash(owner,target) or b._skill_motion_interrupted(owner): return True
            strike(target,2)
            if owner['hp'] > 0: b._add_buff(owner,'steel',2,steps[3][1],source=owner)
        else:
            for unit in b.six_star_lane(owner,front=True)[:4]: strike(unit,0)
    elif kind == 'kennen_b':
        if first:
            for unit in b.six_star_lane(owner,front=True)[:2]:
                if strike(unit,2) and unit['hp'] > 0: b.control(owner,unit,'stun',1)
        else:
            for n in range(3): strike(front,n)
    elif kind == 'talon':
        b._add_buff(owner,'strong',2,steps[0][1],source=owner)
        choices = [u for u in lane if b.hero(u)]
        primary = max(choices,key=lambda u:(b._has_manual_dot_kind(u,'bleed') or bool(b._buff(u,'bleed')),b._get_damage(u)),default=front)
        b._native_damage(owner,primary,b.six_star_row(skill)['talonPrimary107'],steps[1][2])
        visited = [primary]
        for _ in range(2):
            available = [u for u in b.six_star_lane(owner,front=True) if all(u is not v for v in visited)]
            if not available: break
            previous = visited[-1]
            victim = min(available,key=lambda u:abs(u['pos']-previous['pos']))
            visited.append(victim)
            strike(victim,1)
    elif kind == 'evelynn':
        for _ in range(2):
            targets = b.six_star_lane(owner,abs(skill['pl'][2]))
            if not targets or owner['hp']<=0: break
            victim = min(targets,key=lambda u:u['hp']/u['hp_max'])
            before = victim['hp']
            if not first and not second: b.control(owner,victim,'sunder',2,percent_debuff(steps[1][3]))
            if strike(victim,2) and first and victim['hp']>0:
                b._add_manual_skill_dot(victim,(owner['_owner_token'],'evelynn'),'poison',
                                        b._get_damage(owner)*1.5,0,3,owner,2,False)
            strike(victim,3)
            lost = max(0,before-max(0,victim['hp']))
            recipient = owner
            if second:
                recipient = min((u for u in allies if b.hero(u) and u['hp']>0),
                                key=lambda u:u['hp']/u['hp_max'],default=owner)
            if lost and owner['hp']>0:
                b._injured(recipient,int(lost*steps[4][1]),4,source=owner)
            if second and owner['hp']>0: b._add_buff(recipient,'purify',1,source=owner)
            if second or victim['hp']>0: break
    elif kind == 'graves':
        b._add_buff(owner,'strong',1,steps[0][1],source=owner)
        nearby = [u for u in b.six_star_lane(owner,front=True) if u is not front and abs(u['pos']-front['pos'])<=350]
        strike(front,1)
        for unit in nearby[:2]: strike(unit,2)
        b._add_buff(owner,'armor',2,steps[4][1],source=owner)
    elif kind == 'snake_p':
        cursed = [u for u in lane if b._buff(u,'curse')]
        if not cursed or owner.get('_skill_cd',0)>=0: return False
        victim = min(cursed,key=lambda u:u['hp']/u['hp_max'])
        b._native_damage(owner,victim,steps[0][5],2)
    elif kind == 'snake_c':
        snake = next((u for u in owner['_team'] if u['hp'] > 0 and u['aid'] == 'A_2904007_6'
                      and u.get('summon_owner_token') == owner.get('_owner_token')), None)
        if snake is None or snake['line'] != owner['line']:
            previous_snake = snake
            snake = b._spawn_summon(owner,'A_2904007_6',.75,5,spawn_distance=0,skill_level=1)
            if snake:
                if previous_snake:
                    previous_snake['hp'] = 0
                snake['_effect_summon_owner'] = owner.get('_owner_token')
                if owner.get('skill'):
                    snake['_effect_summon_family'] = owner['skill']['skid']+':0'
        hit, heal, wave, shield, recovery = steps[0][4:9]
        for foe in lane: b._native_damage(owner,foe,hit,2)
        allies = [u for u in owner['_team'] if u['hp']>0 and u['line']==owner['line']]
        for ally in allies: b._injured(ally,int(b._get_damage(owner)*heal),4,source=owner)
        if snake and snake['hp']>0:
            for foe in lane:
                if foe['hp']>0 and b._buff(foe,'curse'): b._native_damage(owner,foe,wave,2)
            for ally in allies: b._add_buff(ally,'shield',2,b._get_damage(owner)*shield,source=owner)
            b._injured(snake,int(snake['hp_max']*recovery),4,source=owner)
    elif kind == 'mushroom':
        old = state.get('iron_mushroom')
        summon = steps[0]
        unit = b._spawn_summon(owner,summon[2],summon[1],summon[3],skill_level=1,spawn_distance=0)
        if not unit: return False
        if old and old['hp']>0: old['hp']=0
        state['iron_mushroom'] = unit
        unit['_iron_mushroom'] = True
        unit['range'] = 1500
    else:
        if kind == 'shaco' and len(steps)>3:
            b.six_batch_execute(owner,'six_batch_shaco_box',dict(skill,skills=[steps[3]]))
        if kind == 'rengar_c':
            b._add_buff(owner,'strong',2,steps[0][1],source=owner)
            b._add_buff(owner,'hitup',2,steps[1][2],source=owner)
        if kind == 'rengar_n' and first:
            front = max((u for u in b.six_star_lane(owner,1100,front=True) if b.hero(u)),
                        key=b._get_damage,default=front)
        if not b.dash(owner,front) or b._skill_motion_interrupted(owner): return True
        if kind == 'yasuo_n':
            if second:
                strike(front,1)
                return True
            state['wind_casts'] = state.get('wind_casts',2 if first else 0)+1
            targets = (b.six_star_lane(owner,front=True) if first and state['wind_casts']%3==0
                       else b.six_next_radius(owner,front,250,5))
            strike(front,1)
            for unit in targets:
                if strike(unit,2):
                    b.control(owner,unit,'weak',2,percent_debuff(steps[3][3]))
                    if state['wind_casts']%3==0: b.control(owner,unit,'stun',1)
        elif kind == 'yasuo_c':
            primary = next((u for u in heroes(700) if b._buff(u,'stun')),front)
            group = [primary,*b.six_next_radius(owner,primary,250,3,(primary,))]
            for unit in group: b.control(owner,unit,'sunder',2,percent_debuff(steps[1][3]))
            for i in (2,3,4):
                for unit in group: strike(unit,i,bool(b._buff(unit,'stun')))
            b._add_buff(owner,'shield',2,owner['hp_max']*steps[5][1],source=owner)
        elif kind == 'shaco':
            b._add_buff(owner,'critup',1,steps[1][2],source=owner)
            strike(max(heroes(1500),key=b._get_damage,default=front),2)
        elif kind == 'rengar_n':
            primary = front if first else min(heroes(450),key=lambda u:u['hp']/u['hp_max'],default=front)
            strike(primary,1)
            strike(primary,2)
            if not first:
                base = owner['hp_max'] if second else b._get_damage(owner)
                b._injured(owner,int(base*steps[3][1]),4,source=owner)
                b._add_buff(owner,'steel',2,steps[4][1],source=owner)
        elif kind == 'rengar_c':
            primary = max(heroes(1100),key=b._get_damage,default=front)
            pull(b,owner,primary,abs(primary['pos']-front['pos']),front)
            strike(primary,3)
            strike(primary,4)
            if primary['hp']>0: b.control(owner,primary,'weak',2,percent_debuff(steps[5][3]))
            elif b.hero(primary) and owner['hp']>0: b._apply_native_skill(owner,b.opponents(owner),'skill')
        elif kind == 'yone_n':
            for i in (1,2,3): strike(front,i)
            if front['hp']>0 and not second: b.control(owner,front,'stun',1)
            b._add_buff(owner,'shield',2,owner['hp_max']*steps[5][1],source=owner)
            if not first:
                b._check_move(owner,False,700)
                for unit in b.six_star_lane(owner,front=True)[:None if second else 3]: strike(unit,7)
        elif kind == 'yone_c':
            group = b.six_star_lane(owner,600,front=True,forward=True)[:3]
            for unit in group:
                pull(b,owner,unit,400,front)
                strike(unit,1)
            for unit in group:
                if unit['hp']>0: b.control(owner,unit,'stun',1)
                strike(unit,2)
            for unit in group: strike(unit,3)
    return True


def poison_reaction(b, target):
    roster = b.a if b._team_number(target)==1 else b.b
    for owner in roster:
        if (passive_effect(owner) != 'evelynn_poison' or owner.get('battle_form') == 'spec1' or owner['hp']<=0
                or owner['line']!=target['line'] or b.state(owner).get('poison_round')==b.round_index
                or [step[0] for step in owner['skillB']['skills'][:5]] != ['purify','attrup','attrup','damage','poison']):
            continue
        b.state(owner)['poison_round'] = b.round_index
        a = owner['skillB']['skills']
        with b.context(owner,'passive'):
            for ally in roster:
                if ally['hp']<=0: continue
                b.add_purify_charges(ally,1)
                for i,stat in ((1,'hit'),(2,'flee')):
                    b._add_buff(ally,stat+'up',1,b._raw_attr(owner,stat)*a[i][1],source=owner)
            for foe in b.opponents(owner):
                for ratio in (a[3][1],a[4][1]):
                    if foe['hp']>0: b._native_damage(owner,foe,b._true_skill_coefficient(ratio),3)
                if foe['hp']>0: b._add_buff(foe,'poison',1,b._get_damage(owner)*a[4][3],source=owner)
