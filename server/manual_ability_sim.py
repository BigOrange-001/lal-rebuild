"""Skill-complete study engine for Avatar.executeAbility and its state hooks.

The named abilities follow the recovered client formulas. Rendering is absent;
the underlying ReferenceBattle remains an offline model, not the AIR runtime.
"""
from __future__ import annotations

from form_group_c import form_c
import baobao_battle as baobao
import champion_rakan_battle as rakan
import champion_trio_battle as summit
import corporate_mundo_battle as mundo
import siege_battle as siege
import empyrean_varus_battle as empyrean
import rune_wars_volibear_battle as voli
import senna_battle as senna
import math
from skill_effects import passive_effect, skill_effect
from contextlib import contextmanager

from attack_range_105 import MIN_ATTACK_RANGE
from battle_engine import ReferenceBattle, _to_int
from demonblade_tryndamere_sim import DemonTryndBattleMixin
from dragonmancer_kaisa_sim import KaisaBattleMixin
from nightbringer_yasuo_sim import YasuoBattleMixin
from new_skin_bonds_104 import mechanic_value
from combat_math import damage_before_final, to_int
from combat_rules import ratio_enabled
from six_star_battle_105 import SixStarBattleMixin, passive_kind
from six_star_fta_battle_106 import SixStarFtaBattle
from six_star_ftc_battle_106 import SixStarFtcBattle
from six_star_ranged_battle_106 import SixStarRangedBattle
from skin_rework_battle import SkinReworkBattle
from six_star_followup_battle_105 import IRELIA_IMMUNITIES


KINDS = frozenset(f'{hero}_{slot}' for hero in (
    'illaoi','jayce','nidalee','kayle','maokai','wukong','gangplank','yi','veigar',
    'elise','riven','orianna','nunu','alistar','diana','khazix','malzahar','jinx',
    'tahm','caitlyn','kaelthas','karthus','aoxing') for slot in ('n','c'))


import laughing_batman_battle as batman
import december_battle_106 as december
import winter_skin_battle_106 as winter


class SkillCompleteBattle(SkinReworkBattle, SixStarRangedBattle, SixStarFtaBattle, SixStarFtcBattle, DemonTryndBattleMixin, SixStarBattleMixin,
                          YasuoBattleMixin, KaisaBattleMixin, ReferenceBattle):
    _vow_knights = ()

    def __init__(self, *args, trace_abilities=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.ability_contexts=[]
        self.ability_events=[] if trace_abilities else None
        self.manual_casts={}
        self._ability_next=0
        self._kaisa_lane_sides={lane:{self._team_number(u) for u in self.a+self.b if u.get('line')==lane}
                               for lane in {u.get('line') for u in self.a+self.b}}
        self._kaisa_closed_lanes=set()
        for roster in (self.a,self.b):
            for unit in roster:
                if '_mundo_panel' in unit:
                    unit['ap'] -= unit.pop('_mundo_panel')
                # Combat-only Kai'Sa counters never survive a fresh battle.
                for key in tuple(unit):
                    if key.startswith(('_vow_', '_kaisa_', '_yasuo_', '_champ_kaisa', '_senna_', '_mundo_', '_voli_', '_rakan_', '_summit_')):unit.pop(key,None)
                for key in tuple(unit.get('_buffs',{})):
                    if key.startswith(('yasuoShield104_', rakan.SHIELD_PREFIX)):unit['_buffs'].pop(key,None)
                unit['_team']=roster
                tpl=unit.get('tpl') or []
                if len(tpl)>3:unit.setdefault('speed',tpl[3])
                self.state(unit)
                self.six_fta_init_unit(unit)
                if passive_effect(unit)=='six_ranged_super_ezreal_p' and unit.get('battle_form')=='spec1':
                    self.state(unit)['master_charge']=3
                mundo.init_unit(self, unit)
                voli.init_unit(self, unit)
                if self.yasuo_passive(unit):unit['_yasuo_crit_bonus']=self._get_crit(unit)
                if passive_effect(unit)=='six_next_shyvana_p' and unit.get('battle_form')=='spec1':
                    self.state(unit)['next_rage']=60
        # Capture entry stats before opening effects, even if Death's Children
        # is equipped later. The client takes the same snapshot in goFight.
        from copy import deepcopy
        for unit in self.a + self.b:
            if self.hero(unit):
                unit['_dec_entry'] = self._summon_panel_snapshot(unit)
                unit['_dec_entry'].update({k: deepcopy(unit[k]) for k in
                    december.BUILD_FIELDS if k in unit})
        self._vow_knights = [u for u in self.a + self.b if self.rework_kind(u) == 1201]
        self.six_ftb_battle_start()
        self.ranged_opening()
        siege.opening(self)
        for unit in self.a + self.b:
            self.rework_opening(unit)
            if unit.get('battle_form') == 'spec1':
                if passive_effect(unit) == 'dec_dj_p':
                    self.state(unit)['solo_melody'] = next(iter(winter.melodies(self, unit)))
                actions = (unit.get('skillB') or {}).get('skills') or []
                if actions and actions[0][0] == 'polar_basic':
                    cap = int(actions[0][2]) + int(mechanic_value(self._config, unit, 'ashe_passive_cap_bonus'))
                    self.state(unit).update(polar_count=cap, polar_round=self.round_index, polar_basic=False)
        voli.opening(self)
        senna.opening_bond(self)
        for unit in self.a + self.b:
            rakan.grant_feather(self, unit)
            if unit['hp'] > 0 and not unit.get('summon_owner'):
                batman.shield_at_turn_start(self, unit)

    def state(self, unit):
        if '_ability' not in unit:
            self._ability_next+=1
            unit['_ability']={'index':self._ability_next,'serial':0,'entry_ap':unit.get('ap',0)}
        return unit['_ability']

    @staticmethod
    def _factor(value):
        return float(value) if type(value) in (int,float) and math.isfinite(value) and value>0 else 1.0

    def _event(self, kind, owner, target=None, **data):
        if self.ability_events is not None:
            self.ability_events.append(dict(kind=kind,owner=owner.get('aid'),target=(target or {}).get('aid'),**data))

    @contextmanager
    def context(self, owner, kind='active', skill=None, damage=1, effect=1):
        ctx=dict(owner=owner,kind=kind,skill=skill,damage_factor=damage,effect_factor=effect,
                 targets={},guards={},kills=[])
        parent = self._context(owner)
        if parent and parent.get('dj_blessed'):
            ctx['dj_blessed'] = ctx['six_force_crit'] = True
        elif kind == 'basic' and self.state(owner).get('dj_crit', 0):
            self.state(owner)['dj_crit'] -= 1
            ctx['dj_blessed'] = ctx['six_force_crit'] = True
        self.ability_contexts.append(ctx)
        try:
            yield ctx
        finally:
            self.ability_contexts.pop()
            self._end_context(ctx)

    def _context(self, owner=None):
        ctx=self.ability_contexts[-1] if self.ability_contexts else None
        return ctx if ctx and (owner is None or ctx['owner'] is owner) else None

    def _end_context(self, ctx):
        from champion_kaisa_battle import flush_queued_detonations
        flush_queued_detonations(self, ctx)
        owner=ctx['owner']
        for target,amount in ctx['targets'].values():
            state=self.state(target);guard=state.get('guard')
            if guard and id(target) in ctx['guards']:
                guard['charges']-=1
                if guard['charges']<=0:state.pop('guard',None)
                source=guard.get('owner')
                if guard['kind']=='kayle' and target.get('hp',0)>0 and owner.get('hp',0)>0 and source and source.get('hp',0)>0:
                    with self.context(source,'response',damage=guard.get('damage',1)):
                        for victim in self.enemies(source,300,target,3):self.hit(source,victim,1.5,2)
            if amount<=0 or owner.get('hp',0)<=0 or target.get('hp',0)<=0 or not self.hero(owner):continue
            sap=state.get('sap')
            if sap and ctx['kind']=='active':
                state.pop('sap',None)
                with self.context(target,'response',effect=sap.get('effect',1)):self.heal(target,target,.6)
            counter=state.get('counter')
            if (counter and counter['left']>0 and ctx['kind'] in ('active','basic') and id(owner) not in counter['seen']
                    and owner['line']==target['line'] and abs(owner['pos']-target['pos'])<=400):
                counter['left']-=1;counter['seen'].add(id(owner))
                with self.context(target,'response',damage=counter['damage'],effect=counter['effect']):
                    if self.hit(target,owner,1,1):self.heal(target,target,.2)
        highlander=self.state(owner).get('highlander')
        if owner.get('hp',0)>0 and ctx['kills'] and highlander and ctx['kind'] in ('basic','active'):
            if highlander['left']>0 and owner.get('_ability_normal_cast') and owner.get('_skill_cd',0)>0:
                highlander['left']-=1;owner['_skill_cd']=max(0,owner['_skill_cd']-2)

    def hero(self, unit):
        return self._get_type(unit)==1 and not unit.get('summon_owner')

    def candidates(self, owner, team, lane, position, distance, maximum=1, hero=False, order='nearest', excluded=(), forward=False):
        roster=self.a if team==1 else self.b
        excluded_ids={id(u) for u in (excluded or ())}
        found=[u for u in roster if u.get('hp',0)>0 and u['line']==lane and abs(u['pos']-position)<=distance
               and (not hero or self.hero(u)) and id(u) not in excluded_ids
               and (team == self._team_number(owner) or not self.state(u).get('carrier'))
               and (not forward or (u['pos']<=position if self._team_number(owner)==1 else u['pos']>=position))]
        def sort_key(u):
            tie=self.state(u)['index']
            if order=='ratio':return u['hp']/max(1,u['hp_max']),tie
            if order=='front':return u['pos']*(1 if team==1 else -1),tie
            return abs(u['pos']-position)*(-1 if order=='farthest' else 1),tie
        found.sort(key=sort_key)
        return found if maximum<0 else found[:maximum]

    def enemies(self, owner, distance, center=None, maximum=1, hero=False, order='nearest', excluded=(), forward=False):
        ctx=self._context(owner)
        if center is None and ctx and ctx.get('skill'):
            configured=self._get_cast_range(owner,ctx['skill'])
            if configured>0:distance=configured
            actions=ctx['skill'].get('skills') or []
            if actions and len(actions[0])>1 and actions[0][1]=='jayce_n':
                distance=1500 if self.state(owner).get('form',{}).get('hammer') else self._LINE_POS
        if center is not None or maximum!=1:distance=self._skill_area_radius(distance)
        if center is None and maximum == 1 and order == 'nearest':
            scoped = self._scoped_taunt_target(owner)
            if (scoped is not None and abs(scoped['pos'] - owner['pos']) <= distance
                    and not any(scoped is unit for unit in excluded or ())
                    and (not hero or self.hero(scoped))
                    and (not forward or self._is_forward_of(scoped, owner, owner))):
                return [scoped]
        center=center or owner
        return self.candidates(owner,3-self._team_number(owner),center['line'],center['pos'],distance,maximum,hero,order,excluded,forward)

    def _scoped_taunt_target(self, attacker):
        return self.six_ftc_taunt_target(attacker)

    def ally(self, owner, distance=3001, order='ratio', exclude=False):
        found=self.candidates(owner,self._team_number(owner),owner['line'],owner['pos'],distance,1,True,order,[owner] if exclude else [])
        return found[0] if found else None

    def marked(self, owner, target, mark):
        entry=self.state(target).get(('mark',mark,self.state(owner)['index']))
        return bool(entry and entry['until']>=self.state(target)['serial'])

    def mark(self, owner, target, mark, duration, scale=1):
        if target.get('hp',0)>0 and not self._status_immune(target):
            self.state(target)[('mark',mark,self.state(owner)['index'])]=dict(until=self.state(target)['serial']+duration,owner=owner,debuff=True,scale=scale)
            self._status_received(target,'mark')

    def marked_target(self, owner, mark, distance, order='nearest'):
        ctx=self._context(owner)
        if ctx and ctx.get('skill'):distance=self._get_cast_range(owner,ctx['skill'])
        units=self.candidates(owner,3-self._team_number(owner),owner['line'],owner['pos'],distance,-1,True,order)
        return next((u for u in units if self.marked(owner,u,mark)),units[0] if units else None)

    def hero_output_rate_104(self, owner):
        from equipment_bonds_104 import output_rate
        return float(self._config.get('system_simple',{}).get('hero_skill_output_rate_104',1))*output_rate(self._config,owner.get('aid'),owner.get('equipment_bonds_104')) if str(owner.get('aid','')).startswith('A_1') else 1.0

    def hit(self, owner, target, coefficient, damage_type, shared_total=0, *, no_crit=False):
        if not target or target.get('hp',0)<=0 or owner.get('hp',0)<=0:return False
        ctx=self._context(owner);factor=ctx['damage_factor'] if ctx else 1
        factor*=self.hero_output_rate_104(owner)
        coefficient*=factor
        self._event('hit',owner,target,coefficient=coefficient,damage_type=damage_type)
        # Manual true skills cancel the native rate and apply the opt-in correction.
        if damage_type==3:coefficient=self._true_skill_coefficient(coefficient)
        total=shared_total*factor if shared_total>0 else coefficient
        self._native_damage(owner,target,total,damage_type,coefficient/total if total else 1,no_crit=no_crit)
        return self._ability_last_hit

    def heal(self, owner, target, coefficient):
        if target and target.get('hp',0)>0:
            ctx=self._context(owner);factor=ctx['effect_factor'] if ctx else 1
            self._event('heal',owner,target,coefficient=coefficient*factor)
            amount=_to_int(self._heal_channel_value(owner,coefficient*self.hero_output_rate_104(owner))*factor)
            self._injured(target,amount,4,source=owner)

    def shield(self, owner, target, coefficient, duration=2, health=False):
        if target and target.get('hp',0)>0:
            ctx=self._context(owner);factor=ctx['effect_factor'] if ctx else 1
            amount=_to_int((self._get_hp(owner) if health else self._get_damage(owner)+self._get_hp(owner)*.1)*coefficient*self.hero_output_rate_104(owner))
            self._event('shield',owner,target,amount=amount,duration=duration)
            self._add_buff(target,'shield',duration,amount,source=owner if ratio_enabled(self._combat_rules) else None)

    @staticmethod
    def _get_hp(owner):return owner.get('hp_max',1)

    def control(self, owner, target, kind, duration, value=0):
        if not target or target.get('hp',0)<=0:return
        if kind in mundo.CC_KINDS:
            target = self.garen_control_target(target, owner, kind)
            if target is None:return
        if summit.immune(self, target, kind):return
        if mundo.intercept_control(self, target, kind):return
        if voli.intercept_control(self, target, kind):return
        if self.six_batch_kayle_immune(target, kind):return
        if self.state(target).get('channel') and kind in ('stun','silence','root','pull','push'):return
        if kind=='root':
            if self._buff(target,'purify'):
                self._remove_buff(target,'purify',consume=True);return
            self.state(target)['root']=dict(until=self.state(target)['serial']+duration,debuff=True)
        self._add_buff(target,kind,duration,value,vow_checked=True)

    def dash(self, owner, target, enemy_side=False):
        if not target or target.get('hp',0)<=0 or self.state(owner).get('root'):return False
        destination=target['pos']+(125 if self._team_number(owner)==1 else -125)*(-1 if enemy_side else 1)
        return self._reline(owner,target['line'],max(0,min(self._LINE_POS,destination)))

    def isolated(self, target):
        return not self.candidates(target,self._team_number(target),target['line'],target['pos'],300,-1,True,excluded=[target])

    def summon(self, owner, aid, count, ratio, turns, key, focus=None, clone=False):
        if owner.get('morde_ghost'): return
        ctx=self._context(owner)
        if (clone and key == 'wukong' and ctx and
                self.six_star_row(ctx.get('skill')).get('sixStarClone105')):
            ratio = self.equipment_part(ctx['skill'], 'wukong_clone_panel', (.55, 1.10, 1.50)[form_c(owner)])
        else:
            ratio *= ctx['effect_factor'] if ctx else 1
        state=self.state(owner)
        for old in state.get('summons_'+key,[]):old['hp']=0;self.death(old)
        units=[]
        team=self._team_number(owner)
        for i in range(count):
            unit=self._spawn_summon(owner,owner['aid'] if clone else aid,ratio,turns,action_type=1)
            if unit is None:raise ValueError(f'Missing manual summon template: {aid}')
            unit.update(skill=None,leader_skill=None,book_skill=None,skillB=None)
            unit.update(speed=220,range=MIN_ATTACK_RANGE,manualActionTypeOverride=1)
            unit['pos']=self._get_final_pos(team,unit['line'],owner['pos']+(-1 if team==1 else 1)*(125+100*i))
            if clone:
                if key != 'wukong' or form_c(owner)!=1:
                    self._add_buff(unit,'taunt',2 if key=='wukong' and form_c(owner)==2 else 1,0)
                if key == 'wukong':
                    self.state(unit)['master_monkey_owner'] = owner
            if focus:unit['_ability_focus']=focus
            self.state(unit);units.append(unit)
        state['summons_'+key]=units

    def _get_damage(self, unit):
        if '_mundo_panel' in unit:
            mundo.sync_attack(self, unit)
        value=_to_int(super()._get_damage(unit)*(1+.05*unit.get('_senna_souls',0)+self._get_manual_battle_stack(unit,'attack')+self._get_manual_timed_stack(unit,'attack')))
        state=self.state(unit)
        value=max(0,value+_to_int(state['entry_ap']*state.get('evil_bonus',0)))
        passive=(unit.get('skillB') or {}).get('skills',[])
        stack_rate=float(passive[0][3]) if passive and passive[0][0]=='santa_kill' else .05
        value = self.yasuo_attack(unit, _to_int(value*(1+stack_rate*state.get('santa_stacks',0))))
        return self.six_ftc_attack(unit, value) + voli.attack_bonus(self, unit)

    def _get_de_ph(self, unit, ignore_sunder=False):
        base=dict(unit,de_ph=self.six_reaction_defense(unit,'de_ph'))
        value = self.six_ftb_defense_ph(unit, super()._get_de_ph(base, ignore_sunder))
        value = empyrean.defense(self, unit, self.six_ftc_defense(unit, value, 'de_ph'), False)
        return voli.defense_value(self, unit, batman.defense(self, unit, value))

    def _get_de_ma(self, unit, ignore_sunder=False):
        base=dict(unit,de_ma=self.six_reaction_defense(unit,'de_ma'))
        value = self.six_ftc_defense(unit, super()._get_de_ma(base, ignore_sunder), 'de_ma')
        value = empyrean.defense(self, unit, value, True)
        return voli.defense_value(self, unit, batman.defense(self, unit, value))

    def _summon_panel_snapshot(self, owner):
        from laughing_batman_battle import armor
        result=dict(hp_max=self._get_hp(owner),ap=self._ap_with_talent(owner),
                    de_ph=self._get_de_ph(owner),de_ma=self._get_de_ma(owner))
        if armor(owner):
            result.update(hit=self._get_hit(owner), flee=self._get_flee(owner),
                          crit=self._get_crit(owner), tough=self._get_tough(owner))
            return result
        for key in ('hit','flee','crit','tough'):
            result[key]=self._stat_buff(owner,key)+(int(self._get_manual_battle_stack(owner,'flee')) if key=='flee' else 0)
        return result

    def equipment_part(self, skill, part, value):
        row=self.skill_definition(skill)
        return value*float(row.get('equipment_parts_104',{}).get(part,1))

    def execute(self, owner, kind, scale, skill):
        if kind.startswith('siege_'):
            return siege.cast(self, owner, kind, skill['skills'][0][4:])
        if kind.startswith('guard_'):
            from form_group_a import cast
            return cast(self, owner, kind, skill)
        if kind in ('skin2_1204_0', 'skin2_1204_1'):
            return winter.apple_cast(self, owner, kind, skill)
        if kind.startswith(('dec_dj_', 'dec_fiddle_', 'dec_idol_', 'dec_hunter_')) or kind in ('skin2_1221_0', 'skin2_1221_1'):
            return winter.cast(self, owner, kind, skill)
        if kind.startswith('dec_'):
            return december.cast(self, owner, kind, skill)
        if kind.startswith('senna_'):
            return senna.cast(self, owner, kind, skill['skills'][0])
        if kind.startswith('empyrean_'):
            return empyrean.execute(self, owner, kind, skill['skills'][0])
        if kind.startswith('corporate_mundo_'):
            return mundo.execute(self, owner, kind, skill['skills'][0])
        if kind.startswith('rune_wars_volibear_'):
            return voli.execute(self, owner, kind, skill['skills'][0])
        if kind.startswith('baobao_'):
            return baobao.execute(self, owner, skill['skills'][0])
        if kind.startswith('laughing_batman_'):
            from laughing_batman_battle import execute
            return execute(self, owner, kind.removeprefix('laughing_batman_'), skill['skills'][0])
        if kind.startswith('champion_camille_'):
            from champion_camille_battle import execute
            return execute(self, owner, kind.removeprefix('champion_camille_'), skill['skills'][0])
        if kind.startswith('champion_kaisa_'):
            from champion_kaisa_battle import execute
            return execute(self, owner, kind.removeprefix('champion_kaisa_'), skill['skills'][0])
        if kind.startswith('summit_'):
            return summit.execute(self, owner, kind[7:], skill['skills'][0])
        if kind.startswith('champion_rakan_'):
            return rakan.execute(self, owner, kind.removeprefix('champion_rakan_'), skill['skills'][0])
        if kind.startswith('skin_rework_'):
            return self.rework_cast(owner, kind, skill)
        if kind.startswith('six_ranged_'):
            return self.ranged_execute(owner, kind, skill)
        if kind.startswith('six_ftc_'):
            return self.six_ftc_execute(owner, kind, skill)
        if kind.startswith('six_'):return self.six_star_execute(owner,kind,skill)
        row=self.six_star_row(skill)
        if row.get('sixStarNextBaronLane105'):
            return self.six_next_execute(owner,'six_next_baron_n',skill)
        if row.get('sixStarNextBaronDrain105'):
            return self.six_next_execute(owner,'six_next_baron_c',skill)
        if kind.startswith(('skin2_1201_', 'skin2_1213_', 'skin2_1216_', 'skin2_1219_')):
            _, family, slot = kind.split('_')
            return self.master_skin_cast(owner,skill,int(family),int(slot))
        if kind in ('skin2_1206_0', 'skin2_1206_1') and self.six_star_row(skill).get('sixStarBatchRear105'):
            return self.six_batch_vayne(owner, kind, skill)
        if kind.startswith('dragon_kaisa_'):return self.execute_kaisa(owner,kind,skill)
        if kind.startswith('night_yasuo_'):return self.execute_yasuo(owner,kind,skill)
        if kind.startswith('demon_trynd_'):return self.execute_demon(owner,kind,skill)
        if kind in ('cat_n','cat_c'):return self.execute_cat_skin(owner,kind,skill)
        if kind in ('polar_n','polar_c'):return self.execute_polar_skin(owner,kind,skill)
        if kind in ('santa_n','santa_echo','santa_c'):return self.execute_santa_skin(owner,kind,skill)
        if kind in ('nurse_n','nurse_c'):return self.execute_nurse_skin(owner,kind,skill)
        if kind not in KINDS:raise ValueError(f'Unsupported client manual ability: {kind}')
        state=self.state(owner);serial=state['serial']
        ctx=self._context(owner);damage=ctx['damage_factor'];effect=ctx['effect_factor']
        row=self.skill_definition(skill)
        defense=self._factor(skill.get('nativeSettings104',{}).get('manualDefenseBuffMultiplier',row.get('manualDefenseBuffMultiplier')))
        secondary_scale = 5
        en=lambda distance,center=None,maximum=1,hero=False,order='nearest',excluded=(),forward=False:self.enemies(owner,distance,center,maximum,hero,order,excluded,forward)
        hit=lambda target,coef,typ,shared=0:self.hit(owner,target,coef,typ,shared)
        ctl=lambda target,name,turns,value=0:self.control(owner,target,name,turns,value)
        buff=lambda name,turns,value=0:self._add_buff(owner,name,turns,value)
        def group(primary,radius,maximum):return [primary]+en(radius,primary,maximum,excluded=[primary])
        match kind:
            case 'illaoi_n':
                enemies=en(500)
                if not enemies:return False
                count=0
                for target in group(enemies[0],250,3):
                    if hit(target,self.equipment_part(skill,'tentacle_hit',1.2)*scale,1) and self.hero(target):count+=1
                if count:self.heal(owner,owner,self.equipment_part(skill,'tentacle_heal',.15)*min(3,count)*scale)
            case 'illaoi_c':
                for target in en(350,maximum=3):hit(target,2,1)
                state['counter']=dict(until=serial+2,left=2,seen=set(),damage=damage,effect=effect,debuff=False)
            case 'jayce_n':
                form=state.setdefault('form',{'hammer':False});enemies=en(500 if form['hammer'] else 700)
                if not enemies:return False
                primary=enemies[0]
                if not form['hammer']:
                    hit(primary,1.4*scale,1)
                    for target in en(200,primary,1,excluded=[primary]):hit(target,.8*scale,1)
                else:
                    if not self.dash(owner,primary):return False
                    if hit(primary,self.equipment_part(skill,'hammer_hit',1.8)*scale,1):self._check_move(primary,False,200,True)
                    self.shield(owner,owner,self.equipment_part(skill,'hammer_shield',.5)*scale)
                form['hammer']=not form['hammer']
            case 'jayce_c':
                enemies=en(700)
                if not enemies:return False
                primary=enemies[0]
                for target in group(primary,250,3):hit(target,1.6,1,3 if target is primary else 0)
                if primary['hp']>0:
                    if not state.get('root'):self.dash(owner,primary)
                    if self._skill_motion_interrupted(owner):
                        return True
                    if hit(primary,1.4,1,3):self._check_move(primary,False,250,True)
                state['form']={'hammer':False}
            case 'nidalee_n':
                enemies=en(650,order='farthest')
                if not enemies:return False
                target=enemies[0];reach=abs((skill.get('pl') or [0,0,650])[2])
                coefficient=(1+min(reach,abs(owner['pos']-target['pos']))/max(1,reach))*scale
                if hit(target,self.equipment_part(skill,'spear',coefficient),2):self.mark(owner,target,'hunt',3)
            case 'nidalee_c':
                self.heal(owner,self.ally(owner),self.equipment_part(skill,'primal_heal',.7));target=self.marked_target(owner,'hunt',700)
                if target and self.dash(owner,target):
                    marked=self.marked(owner,target,'hunt')
                    if hit(target,3.2 if marked else 2.2,2) and marked:self.state(target).pop(('mark','hunt',state['index']),None)
            case 'kayle_n':
                if owner.get('battle_form') == 'spec1':
                    grace = skill['skills'][0]
                    ward = self.ranged_low(self.rework_allies(owner))
                    self.ranged_heal(owner, ward, self._get_damage(owner)*grace[4] + owner['hp_max']*grace[5])
                    self.add_purify_charges(ward, 1)
                    self._add_buff(ward, 'shield', 1, owner['hp_max']*grace[6], source=owner)
                    return True
                enemies=en(500)
                if enemies and hit(enemies[0],self.equipment_part(skill,'holy_hit',1.2)*scale,2):ctl(enemies[0],'sunder',2,.2*scale)
                self.heal(owner,self.ally(owner),self.equipment_part(skill,'holy_heal',.45)*scale)
            case 'kayle_c':
                target=self.ally(owner,600)
                if target is None:return False
                self.state(target)['guard']=dict(kind='kayle',charges=1,until=self.state(target)['serial']+2,owner=owner,damage=damage,debuff=False)
            case 'maokai_n':
                enemies=en(500)
                if not enemies or not self.dash(owner,enemies[0]):return False
                if hit(enemies[0],scale,2):ctl(enemies[0],'root',1)
                state['sap']=dict(until=serial+2,effect=self.equipment_part(skill,'sap_heal',effect),debuff=False)
            case 'maokai_c':
                for target in en(700,maximum=3,forward=True):
                    if hit(target,1.8,2):ctl(target,'root',2)
                self.shield(owner,owner,self.equipment_part(skill,'root_shield',.2),2,True)
            case 'wukong_n':
                enemies=en(175)
                if not enemies:return False
                rank = skill.get('nativeSettings104', {}).get('manualFixedScale104', 1)
                landed = self.ranged_hit(owner,enemies[0],self.equipment_part(skill,'wukong_hit',1.80)*rank,1)
                if landed:
                    ctl(enemies[0],'sunder',2,.25*scale)
                self.summon(owner,owner['aid'],1,.35*scale,4 if form_c(owner)==1 else 2,'wukong',clone=True)
                if form_c(owner)!=2:self._check_move(owner,False,200)
            case 'wukong_c':
                enemies=en(700)
                if not enemies or not self.dash(owner,enemies[0]):return False
                targets=group(enemies[0],300,3)
                for i in range(2):
                    for target in targets:
                        if hit(target,1.3,1,2.6) and i==0:ctl(target,'stun',1)
                buff('steel',2,.4*defense)
            case 'gangplank_n':
                marked=owner['hp']/owner['hp_max']<(.5,0,.75)[form_c(owner)];enemies=en(600)
                if not enemies:return False
                rank = skill.get('nativeSettings104', {}).get('manualFixedScale104', 1)
                self.ranged_hit(owner,enemies[0],1.90*rank,1)
                if marked:
                    self._remove_all_debuff(owner)
                    if form_c(owner)==2:
                        self.ranged_heal(owner,owner,self._get_damage(owner)*self.equipment_part(skill,'orange_heal_ap',1.5)+.15*owner['hp_max'])
                    else:
                        self.heal(owner,owner,self.equipment_part(skill,'orange_heal_ap',.4)*scale)
            case 'gangplank_c':
                enemies=en(800)
                if not enemies:return False
                primary=enemies[0];state['zone']=dict(line=primary['line'],pos=primary['pos'],left=2,damage=damage,effect=effect)
                for target in en(350,primary,3):
                    if hit(target,1.2,1):ctl(target,'weak',1,.2)
            case 'yi_n':
                enemies=en(600,maximum=-1)
                if not enemies:return False
                for target in enemies[:3]:hit(target,(2 if len(enemies)==1 else 1.1)*scale,1)
                if not row.get('reviewFleeQuality104'):buff('fleeup',1,600*scale*secondary_scale)
            case 'yi_c':
                buff('strong',3,.5);buff('hitup',3,800*secondary_scale);self._remove_buff(owner,'weak')
                state['highlander']=dict(until=serial+3,left=2,debuff=False)
                if owner.get('skill'):self._apply_native_skill(owner,self.opponents(owner),'skill')
            case 'veigar_n':
                expanded=row.get('sixStarVeigar105')
                enemies=self.six_star_lane(owner,front=True)[:2] if expanded else en(600)
                if not enemies:return False
                grew=False
                for target in enemies:
                    if hit(target,1.2*scale,2) and self.hero(target):
                        grew=True
                if grew:
                    old=state.get('evil_stacks',0);state['evil_stacks']=min(10,old+1)
                    base=.07 if expanded else .03*effect
                    if state['evil_stacks']>old:state['evil_bonus']=state.get('evil_bonus',0)+self.equipment_part(skill,'evil_stack',base)
            case 'veigar_c':
                enemies=en(700,hero=True,order='ratio') or en(700)
                if not enemies:return False
                target=enemies[0];old=state.get('veigar_cast_hit',0);state['veigar_cast_hit']=old+30000*float(skill.get('nativeSettings104',{}).get('manualFixedScale104',1))
                try:hit(target,2+self.equipment_part(skill,'execution',3)*(1-target['hp']/target['hp_max']),2)
                finally:state['veigar_cast_hit']=old
            case 'elise_n':
                enemies=en(600)
                if not enemies:return False
                target=enemies[0];ap=self._get_damage(owner)
                if form_c(owner)==1:
                    rank=skill.get('nativeSettings104',{}).get('manualFixedScale104',1)
                    self.ranged_hit(owner,target,4*rank+min(9,target['hp']*self.equipment_part(skill,'current_hp',.35)/max(1,ap)),2)
                elif form_c(owner)==2:
                    if hit(target,scale,2):
                        ctl(target,'stun',2)
                        ctl(target,'weak',2,1.5)
                else:
                    coef=scale+min(ap,target['hp']*self.equipment_part(skill,'current_hp',.04)*scale)/max(1,ap)
                    if hit(target,coef,2):ctl(target,'stun',1)
            case 'elise_c':
                enemies=en(650,hero=True,order='ratio')
                if not enemies or not self.dash(owner,enemies[0]):return False
                target=enemies[0];ap=self._get_damage(owner)
                hit(target,1.8+min(ap*1.8,(target['hp_max']-target['hp'])*self.equipment_part(skill,'venom_execute',.12))/max(1,ap),2)
                self.summon(owner,'A_2013_5',2,.3,2,'elise')
            case 'riven_n':
                enemies=en(450)
                if not enemies or not self.dash(owner,enemies[0]):return False
                primary=enemies[0];count=state.get('riven_step',0)%3+1;state['riven_step']=count%3
                for target in group(primary,200,2):
                    if hit(target,(self.equipment_part(skill,'third_dance',1.4) if count==3 else .8)*scale,1) and count==3:ctl(target,'stun',1)
                if count==2:self.shield(owner,owner,self.equipment_part(skill,'second_shield',.6)*scale)
            case 'riven_c':
                buff('strong',2,.35)
                for target in en(700,maximum=3,forward=True):hit(target,1.6+.96*(1-target['hp']/target['hp_max']),1)
                state['riven_step']=2
            case 'orianna_n':
                target=self.ally(owner,3001,'front',True) or owner;state['ball']=target
                self.shield(owner,target,self.equipment_part(skill,'ball_shield',.8)*scale)
                for enemy in en(300,target,2):hit(enemy,scale,2)
            case 'orianna_c':
                ally=state.get('ball')
                if not ally or ally['hp']<=0 or ally['line']!=owner['line']:ally=owner
                state['ball']=ally
                for target in en(350,ally,3):
                    self._check_move(target,True,200,True)
                    if hit(target,self.equipment_part(skill,'shockwave',2.2),2):ctl(target,'stun',1)
                self.shield(owner,ally,.8)
            case 'nunu_n':
                enemies=en(175)
                if not enemies:return False
                target=enemies[0];summoned=bool(target.get('summon_owner'))
                hit(target,(3 if summoned else 1.4)*scale,3 if summoned else 2)
                self.heal(owner,owner,self.equipment_part(skill,'consume_heal',.7)*scale)
            case 'nunu_c':
                self.shield(owner,owner,self.equipment_part(skill,'channel_shield',1.2))
                state['channel']=dict(pos=owner['pos'],line=owner['line'],damage=damage,effect=effect)
            case 'alistar_n':
                enemies=en(500)
                if not enemies or not self.dash(owner,enemies[0]):return False
                primary=enemies[0];targets=group(primary,250,3)
                hit(primary,.8*scale,2,1.4*scale)
                for target in targets:
                    if hit(target,self.equipment_part(skill,'pulverize',.6)*scale,2,1.4*scale if target is primary else 0):ctl(target,'stun',1)
                buff('taunt',2)
            case 'alistar_c':
                self._remove_all_debuff(owner);self.heal(owner,owner,self.equipment_part(skill,'will_heal',.5))
                state['alistar_guard104']=dict(until=serial,reduction=.8*float(skill.get('nativeSettings104',{}).get('manualFixedScale104',1)),debuff=False)
            case 'diana_n':
                enemies=en(650)
                if not enemies:return False
                for target in group(enemies[0],250,3):
                    if hit(target,scale,2):self.mark(owner,target,'moon',3)
            case 'diana_c':
                primary=self.marked_target(owner,'moon',650)
                if not primary or not self.dash(owner,primary):return False
                targets=en(300,owner,3)
                if all(u is not primary for u in targets):targets=([primary]+targets)[:3]
                for target in targets:
                    marked=self.marked(owner,target,'moon');self._check_move(target,True,150,True)
                    if hit(target,self.equipment_part(skill,'moon_mark',2.7) if marked else 1.8,2) and marked:self.state(target).pop(('mark','moon',state['index']),None)
                self.shield(owner,owner,self.equipment_part(skill,'moon_shield',1))
            case 'khazix_n':
                enemies=en(500)
                if not enemies or not self.dash(owner,enemies[0]):return False
                hit(enemies[0],(self.equipment_part(skill,'isolated_hit',2.4) if self.isolated(enemies[0]) else 1.6)*scale,1)
            case 'khazix_c':
                enemies=en(700,maximum=-1,hero=True)
                primary=next((u for u in enemies if self.isolated(u)),enemies[0] if enemies else None)
                if primary is None or not self.dash(owner,primary,True):return False
                hit(primary,4.2 if self.isolated(primary) else 2.8,1);buff('fleeup',2,self.equipment_part(skill,'escape_dodge',800)*secondary_scale)
                if primary['hp']<=0 and self.hero(primary):owner['_ability_cd_override']=3
            case 'malzahar_n':
                enemies=en(600)
                if not enemies:return False
                target=enemies[0]
                if self._hostile_effect_lands(owner, target) and not self._status_immune(target):
                    self.state(target)[('malz',state['index'])]=dict(owner=owner,until=self.state(target)['serial']+1,ticks=3,tick_damage=self._get_damage(owner)*scale*damage*self.hero_output_rate_104(owner),hops=0,debuff=True)
                    self._status_received(target,'poison')
            case 'malzahar_c':
                enemies=en(650)
                if not enemies:return False
                target=enemies[0]
                if hit(target,2.4,2):ctl(target,'stun',2)
                self.summon(owner,'A_2013_5',2,.35,2,'malzahar',target)
            case 'jinx_n':
                enemies=en(650)
                if not enemies:return False
                primary=enemies[0];hit(primary,1.5*scale,1)
                for target in en(250,primary,2,excluded=[primary]):hit(target,self.equipment_part(skill,'rocket_splash',1.1)*scale,1)
            case 'jinx_c':
                enemies=en(1000,hero=True,order='ratio')
                if not enemies:return False
                primary=enemies[0];targets=en(300,primary,2,excluded=[primary]);ap=self._get_damage(owner)
                hit(primary,2+min(2*ap,(primary['hp_max']-primary['hp'])*self.equipment_part(skill,'missing_hp',.12))/max(1,ap),1)
                for target in targets:hit(target,1.2,1)
                if ctx['kills']:
                    buff('strong',2,.3);buff('critup',2,800*secondary_scale)
                    if owner.get('skill'):self._apply_native_skill(owner,self.opponents(owner),'skill')
            case 'tahm_n':
                enemies=en(500)
                if not enemies:return False
                if hit(enemies[0],1.1*scale,2):ctl(enemies[0],'stun',1)
                state['grey']=dict(until=serial+1,value=0,effect=effect)
            case 'tahm_c':
                ally=self.ally(owner,500,'ratio',True) or owner
                if ally is not owner:self._reline(ally,owner['line'],max(0,min(self._LINE_POS,owner['pos']+(100 if self._team_number(owner)==1 else -100))),forced=True)
                self.shield(owner,ally,1.6);self._add_buff(ally,'purify',2,0);buff('taunt',2);buff('steel',2,.4*defense)
            case 'caitlyn_n':
                enemies=en(600)
                if not enemies:return False
                if hit(enemies[0],self.equipment_part(skill,'net_hit',scale),1):self.mark(owner,enemies[0],'aim',2,scale)
                self._check_move(owner,False,250)
            case 'caitlyn_c':
                primary=self.marked_target(owner,'aim',1000,'farthest')
                if primary is None:return False
                target=primary
                for other in en(200,primary,-1,True,excluded=[primary]):
                    if primary['pos']<other['pos']<owner['pos'] if self._team_number(owner)==1 else owner['pos']<other['pos']<primary['pos']:
                        target=other;break
                buff('hitup',1,800*secondary_scale);marked=self.marked(owner,target,'aim')
                if hit(target,self.equipment_part(skill,'marked_shot',5) if marked else 4,1) and marked:self.state(target).pop(('mark','aim',state['index']),None)
            case 'karthus_n':
                enemies=en(600)
                if not enemies:return False
                targets=group(enemies[0],200,2)
                factor=self.equipment_part(skill,'isolated_hit',2) if len(targets)==1 else 1
                for target in targets:hit(target,.875*scale*factor,2)
            case 'karthus_c':
                for target in list(self.opponents(owner)):
                    bonus=self.equipment_part(skill,'requiem_finish',.4) if target['hp']<target['hp_max']*.4 else 0
                    hit(target,2.75*(1+bonus),2)
            case 'kaelthas_n':
                enemies=en(600)
                if not enemies:return False
                target=enemies[0]
                if hit(target,.8*scale,2) and target['hp']>0 and not self._status_immune(target):
                    self.state(target)[('bomb',state['index'])]=dict(owner=owner,until=self.state(target)['serial']+1,coefficient=self.equipment_part(skill,'bomb_burst',1.2)*scale,damage=damage,debuff=True)
                    self._status_received(target,'bomb')
            case 'kaelthas_c':
                enemies=en(700)
                if not enemies:return False
                for target in group(enemies[0],300,3):
                    key=('bomb',state['index']);bomb=self.state(target).get(key)
                    self.state(target)['bomb_consume_owner']=owner
                    landed=hit(target,self.equipment_part(skill,'consume_bomb',4) if bomb else 2.2,2)
                    self.state(target).pop('bomb_consume_owner',None)
                    if landed and bomb:self.state(target).pop(key,None)
            case 'aoxing_n':
                if not self.opponents(owner):return False
                marked=self.aoxing_chain(owner,1.4*scale,self.equipment_part(skill,'lightning_bounce',1)*scale,lambda target,ratio:hit(target,ratio,2))
                if marked:state['thunder']=min(3,state.get('thunder',0)+1)
            case 'aoxing_c':
                count=state.get('thunder',0);state['thunder']=0;largest=-1;targets=[]
                for lane in range(3):
                    found=self.candidates(owner,3-self._team_number(owner),lane,owner['pos'],self._LINE_POS,-1,True,'front')
                    if len(found)>largest:
                        largest=len(found);targets=self.candidates(owner,3-self._team_number(owner),lane,owner['pos'],self._LINE_POS,4,False,'front')
                stuns=0
                for target in targets:
                    if hit(target,1.8+self.equipment_part(skill,'storm_charge',.4)*count,2) and count==3 and self.hero(target) and stuns<2:
                        stuns+=1;ctl(target,'stun',1)
        self.manual_casts[kind]=self.manual_casts.get(kind,0)+1
        return True

    def opponent_observers(self, owner):
        # Passive listeners keep working from inside Tahm, even though their
        # owner cannot be selected as an enemy target.
        return [u for u in (self.b if self._team_number(owner)==1 else self.a)
                if u.get('hp',0)>0]

    def opponents(self, owner):
        return [u for u in self.opponent_observers(owner) if not u.get('_ability', {}).get('carrier')]

    def add_purify_charges(self,owner,count):
        # Ordinary purify layers: each cancels one held debuff, the rest stack.
        if count>=1 and owner.get('hp',0)>0:self._add_buff(owner,'purify',0,count)

    def _get_hit(self,owner):
        panel = (self._context(owner) or {}).get('summit_panel')
        if panel:return panel['hit']
        from laughing_batman_battle import secondary
        state = self.state(owner)
        value = (self._hit_before_master_reduction(owner) + int(state.get('polar_cast_hit', 0))
                 + int(state.get('veigar_cast_hit', 0)) + state.get('batch_kayle_hit', 0))
        value = secondary(self, owner, value) - self._master_hit_reduction(owner)
        return self.six_ftb_hit(owner, value) + secondary(self, owner, winter.aura(self, owner, 'hit'))

    def _get_flee(self, unit):
        from laughing_batman_battle import secondary
        value = self.six_ftb_flee(unit, super()._get_flee(unit))
        return self.six_ftc_flee(unit, value) + secondary(self, unit, winter.aura(self, unit, 'flee'))

    def _final_direct_damage(self, amount, target, critical=1, ignore_tough=False):
        dealt = super()._final_direct_damage(amount, target, critical, ignore_tough)
        return self.six_ftb_crit_damage_taken(target, dealt, critical)

    def execute_santa_skin(self,owner,kind,skill):
        targets=(self.candidates(owner,3-self._team_number(owner),owner['line'],owner['pos'],self._LINE_POS,-1)
                 if kind!='santa_c' else self.opponents(owner))
        if not targets or owner.get('hp',0)<=0:return False
        if kind!='santa_c':
            state=self.state(owner)
            count=int(kind=='santa_n')+int(state.get('santa_kills',0))
            if kind=='santa_n' and form_c(owner)==1: count=3
            for _ in range(count):
                targets=self.candidates(owner,3-self._team_number(owner),owner['line'],owner['pos'],self._LINE_POS,-1)
                if not targets or owner.get('hp',0)<=0:break
                target=self.ranged_low(u for u in targets if self.hero(u)) if form_c(owner)==2 else None
                if not target: target=targets[int(self.rng.get_random(len(targets)))%len(targets)]
                self.hit(owner,target,float(skill['skills'][0][4]),2)
                state['santa_stacks']=state.get('santa_stacks',0)+1
        else:
            state=self.state(owner);old=state.get('veigar_cast_hit',0);state['veigar_cast_hit']=old+10000*float(skill.get('nativeSettings104',{}).get('manualFixedScale104',1))
            try:
                for target in targets:
                    if self.ranged_hit(owner,target,1.65,3) and target['hp']>0:self.control(owner,target,'stun',1)
            finally:state['veigar_cast_hit']=old
        self.manual_casts[kind]=self.manual_casts.get(kind,0)+1
        return True

    def execute_nurse_skin(self,owner,kind,skill):
        if owner.get('hp',0)<=0:return False
        allies=[u for u in (self.a if self._team_number(owner)==1 else self.b) if u.get('hp',0)>0]
        if not allies:return False
        row=self.skill_definition(skill)
        rate=self._factor(skill.get('nativeSettings104',{}).get('manualEffectMultiplier',row.get('manualEffectMultiplier')))
        if kind=='nurse_n':
            for target in allies:self._add_buff(target,'purify',1)
            amount=_to_int(self._ap_with_talent(owner)*float(skill['skills'][0][4])*rate*(1 if owner.get('battle_form') == 'spec2' else self.hero_output_rate_104(owner)))
            for target in allies:
                if target.get('hp',0)<=0:continue
                self._injured(target,amount,4,source=owner)
                if owner.get('battle_form') == 'spec2' and self.hero(target):
                    self.ranged_shield(owner, target, owner['hp_max'] * skill['skills'][0][5])
        else:
            # Select once; healing the first target must not retarget the second.
            primary=min(allies,key=lambda u:u['hp']/max(1,u['hp_max']))
            amount=_to_int(owner['hp_max']*.5*rate*self.hero_output_rate_104(owner))
            for target in (primary,owner):
                if owner.get('hp',0)<=0:break
                if target.get('hp',0)<=0:continue
                self._add_buff(target,'purify',1)
                self._add_buff(target,'bless',1)
                self._injured(target,amount,4,source=owner)
        self.manual_casts[kind]=self.manual_casts.get(kind,0)+1
        return True

    def _on_healing_received(self,target,amount,overheal=0):
        if getattr(self,'_equip_origin',None) in ('relic_lifesteal','relic_regen','relic_triumph'):return
        actions=(target.get('skillB') or {}).get('skills') or []
        if target.get('hp',0)<=0 or amount<=0 or not actions or actions[0][0]!='nurse_healing':return
        state=self.state(target);pending=state.setdefault('nurse_pending',[])
        overheal=max(0,min(amount,overheal))
        overflow_rate=float(actions[0][2]) if len(actions[0])>2 else 1.0
        pending.append(_to_int((amount-overheal)*float(actions[0][1])+overheal*overflow_rate))
        if state.get('nurse_busy'):return
        state['nurse_busy']=True
        try:
            while pending and target.get('hp',0)>0:
                raw=pending.pop(0)
                if raw<=0:continue
                with self.context(target,'passive'):
                    victims = self.opponents(target)
                    if target.get('battle_form') == 'spec1':
                        victims = sorted((v for v in victims if v['line']==target['line']),
                                         key=self._get_damage, reverse=True)[:1]
                    for victim in victims:
                        if victim['line']!=target['line']:continue
                        if target.get('hp',0)<=0:break
                        if not self._hostile_effect_lands(target, victim):continue
                        # The hit roll does not alter the fixed true damage amount.
                        amount=self._fixed_true_amount(victim,raw)
                        self._event('nurse_retribution',target,victim,amount=amount)
                        self._injured(victim,amount,3,source=target)
        finally:
            state['nurse_busy']=False
            if target.get('hp',0)<=0:pending.clear()

    def queue_santa_kill(self,owner,victim=None):
        actions=(owner.get('skillB') or {}).get('skills') or []
        if owner.get('hp',0)<=0 or not actions or actions[0][0]!='santa_kill':return
        state=self.state(owner)
        state['santa_stacks']=state.get('santa_stacks',0)+int(actions[0][1])
        bonus = int(actions[0][2])
        if form_c(owner)==1: bonus=0
        if form_c(owner)==2: bonus=3 if victim and self.hero(victim) else 0
        state['santa_kills']=state.get('santa_kills',0)+bonus

    def execute_polar_skin(self,owner,kind,skill):
        if kind=='polar_n':
            targets=self.candidates(owner,3-self._team_number(owner),owner['line'],owner['pos'],self._LINE_POS,-1)
            if not targets:return False
            params=skill['skills'][0]
            if params[4]>0:self._add_buff(owner,'critup',1,float(params[4]))
            if owner.get('battle_form') == 'spec2': targets = targets[:1]
            reduction=float(params[5])
            for target in targets:
                if self.hit(owner,target,float(params[6])/(self.hero_output_rate_104(owner) if owner.get('battle_form') == 'spec2' else 1),1) and target['hp']>0:
                    self.control(owner,target,'sunder',1,reduction/(1-reduction))
        else:
            targets=self.opponents(owner)
            if not targets:return False
            primary=max(targets,key=self._get_damage)
            targets=self.candidates(owner,3-self._team_number(owner),primary['line'],primary['pos'],300,-1)
            state=self.state(owner);old=state.get('polar_cast_hit',0);state['polar_cast_hit']=old+50000*float(skill.get('nativeSettings104',{}).get('manualFixedScale104',1))
            try:
                for target in targets:
                    if self.hit(owner,target,3,2) and target['hp']>0:
                        self.control(owner,target,'curse',1)
                        self.control(owner,target,'stun',self.six_star_row(skill).get('sixStarPolarStun105',1))
            finally:state['polar_cast_hit']=old
        self.manual_casts[kind]=self.manual_casts.get(kind,0)+1
        return True

    def polar_basic_attack(self,owner,primary=None):
        actions=(owner.get('skillB') or {}).get('skills') or []
        if owner.get('hp',0)<=0 or not actions or actions[0][0]!='polar_basic':return
        state=self.state(owner);current=self.round_index
        if 'polar_round' not in state:state.update(polar_round=current,polar_count=0,polar_basic=False)
        elapsed=current-state['polar_round']
        if elapsed>0:
            lost=elapsed-int(bool(state['polar_basic']))
            state.update(polar_count=max(0,state['polar_count']-lost),polar_round=current,polar_basic=False)
        policy=actions[0]
        if not state['polar_basic']:
            cap = int(policy[2]) + int(mechanic_value(self._config, owner, 'ashe_passive_cap_bonus'))
            state['polar_count'] = min(cap, state['polar_count'] + 1)
        state['polar_basic']=True
        targets=self.candidates(owner,3-self._team_number(owner),owner['line'],owner['pos'],self._LINE_POS,-1)
        if not targets:return
        if owner.get('battle_form') == 'spec2':
            target = primary
            if not target or target['hp'] <= 0 or target['line'] != owner['line']: return
        else:
            target=targets[int(self.rng.get_random(len(targets)))%len(targets)]
        with self.context(owner,'passive'):
            ratio = float(policy[1])*state['polar_count']
            if owner.get('battle_form') in ('spec1','spec2'):
                self._native_damage(owner, target, ratio, 1)
            else:
                self.hit(owner, target, ratio, 1)

    def execute_cat_skin(self,owner,kind,skill):
        ctx=self._context(owner)
        if not ctx or owner.get('hp',0)<=0:return False
        if kind=='cat_n':
            if self.state(owner).get('root'):return False
            targets=self.candidates(owner,3-self._team_number(owner),owner['line'],owner['pos'],self._LINE_POS,3,False,'front')
            if not targets:return False
            primary=targets[0];params=skill['skills'][0]
            if owner.get('battle_form')=='spec2':
                targets=targets[:1]
                self._add_buff(owner,'shield',2,int(.45*owner['hp_max']),source=owner)
            self._add_buff(owner,'hitup',2,float(params[4]));self.dash(owner,primary)
            before=ctx.get('hp_damage',0)
            rate = max(.000001,float(self._config['system_simple']['hero_skill_output_rate_104'])) if owner.get('battle_form') in ('spec1','spec2') else 1
            for target in targets:self.hit(owner,target,float(params[5])/rate,3)
            if owner.get('battle_form')!='spec1': self.hit(owner,primary,float(params[6])/rate,3)
            dealt=ctx.get('hp_damage',0)-before
            if owner['hp']>0:self._injured(owner,_to_int(dealt*float(params[7])*self.hero_output_rate_104(owner)),4,source=owner)
        else:
            if not self.opponents(owner):return False
            self.add_purify_charges(owner,2);ctx.update(cat_capture=True,cat_crits=0)
            try:
                for _ in range(6):
                    for target in self.opponents(owner):
                        ctx['master_crit_bonus'] = 35 if target['hp'] < .35*target['hp_max'] else 0
                        self.ranged_hit(owner,target,.38,3)
            finally:ctx['cat_capture']=False
            if owner['hp']>0 and ctx['cat_crits']>0:self._add_buff(owner,'strong',2,.03*ctx['cat_crits'])
        self.manual_casts[kind]=self.manual_casts.get(kind,0)+1
        return True

    def queue_cat_skin_kill(self,owner):
        actions=(owner.get('skillB') or {}).get('skills') or []
        if owner.get('hp',0)<=0 or not actions or actions[0][0]!='cat_passive':return
        state=self.state(owner);round_index=self.round_index
        if state.get('cat_round')!=round_index:state.update(cat_round=round_index,cat_count=0,cat_pending=0)
        state['cat_pending']+=1
        if state.get('cat_busy'):return
        state['cat_busy']=True;policy=actions[0]
        try:
            while state['cat_pending']>0 and (policy[3] < 0 or state['cat_count'] < policy[3]) and owner['hp']>0:
                state['cat_pending']-=1;state['cat_count']+=1
                with self.context(owner,'passive'):
                    for _ in range(int(policy[2])):
                        targets=self.opponents(owner)
                        if not targets:break
                        target=targets[int(self.rng.get_random(len(targets)))]
                        rate = max(.000001,float(self._config['system_simple']['hero_skill_output_rate_104'])) if owner.get('battle_form')=='spec1' else 1
                        self.hit(owner,target,float(policy[1])/rate,3)
        finally:state.update(cat_busy=False,cat_pending=0)

    def _add_buff(self, unit, kind, rounds, value=0, source=None, poison_hp_rate_104=1, *, vow_checked=False):
        if not vow_checked and kind in mundo.CC_KINDS and self._vow_knights:
            caster = source or (self._context() or {}).get('owner')
            unit = self.garen_control_target(unit, caster, kind)
            if unit is None:return
        if self.state(unit).get('fta_trynd_undying') and kind=='stun': return
        if self.state(unit).get('annie_until', 0) > self.state(unit)['serial'] and kind in winter._DEBUFFS:return
        if self.state(unit).get("fiddle_ghost") and (kind in winter._DEBUFFS or kind == "camille_wild"):return
        if summit.immune(self, unit, kind):return
        if mundo.intercept_control(self, unit, kind):return
        if voli.intercept_control(self, unit, kind):return
        if kind in ('shield', rakan.SHIELD) and voli.blocks_shield(self, unit):return
        if self.six_batch_kayle_immune(unit, kind):return
        state=self.state(unit)
        if self.yasuo_immune(unit,kind) or kind=='weak' and state.get('highlander'):return
        if kind in IRELIA_IMMUNITIES and state.get('six_irelia_immune'):return
        if self.six_ftb_immune(unit, kind):return
        if self.state(unit).get("channel") and kind in ("stun","silence","root","pull","push"):return
        ctx=self._context()
        previous = self._buff(unit, kind)
        shield_before = self._buff_value(unit, 'shield') if kind in ('shield', rakan.SHIELD) else None
        old_stun = self._buff(unit, 'stun') if kind == 'stun' else None
        old_burn = self._buff(unit, 'burn') if kind == 'burn' else None
        burn_layers = old_burn.layers if old_burn else 0
        relic_origin = getattr(self,'_equip_origin',None)
        relic_value = relic_origin=='relic_status' or kind=='shield' and relic_origin=='relic_shield'
        # Purify layers and curse charges are counts, not scaled amounts.
        if ctx and value and kind not in ('summon','purify','curse') and not relic_value:value*=ctx['effect_factor']
        result=super()._add_buff(unit,kind,rounds,value,source=source if source is not None else (ctx['owner'] if ctx else None),poison_hp_rate_104=poison_hp_rate_104)
        if shield_before is not None and (self._buff_value(unit, 'shield') > shield_before
                                          or kind == 'shield' and self._buff(unit, kind) is not previous):
            self.rework_shield_received(unit)
        if kind in winter._DEBUFFS and self._buff(unit,kind) is not None:
            winter.annie_status(self, unit, kind)
        self.master_friendly_buff(unit,result or kind,source if source is not None else (ctx['owner'] if ctx else None),previous)
        if kind in ('stun','silence','charm') and self._buff(unit,kind):
            self.six_next_interrupt(unit)
        if kind == 'charm' and self._buff(unit, kind) is not previous:
            state.pop('channel', None)
            state.pop('empyrean_channel', None)
            winter.interrupt(self, unit)
        if kind=='stun' and self._buff(unit,'stun'):
            state.pop('empyrean_channel', None)
            winter.interrupt(self, unit)
            self.kaisa_stun(unit)
            self.six_star_stun_applied(unit)
            if self._buff(unit, 'stun') is not old_stun:
                self.six_reaction_stun(unit)
                self.six_next_stun(unit)
                self.ranged_stunned(unit)
        if kind == 'poison' and self._buff(unit,'poison'):
            from hero_adjustment_battle_107 import poison_reaction
            poison_reaction(self,unit)
        if kind == 'burn':
            burn = self._buff(unit, 'burn')
            if burn and burn.layers > burn_layers:
                self.six_reaction_burn_changed(unit)
        if kind in rakan.CONTROL and self._buff(unit, kind) is not None and self._buff(unit, kind) is not previous:
            rakan.try_aid(self, unit)
        return result

    def _status_received(self, target, kind):
        super()._status_received(target, kind)
        winter.annie_status(self, target, kind)
        if kind=='poison':
            from hero_adjustment_battle_107 import poison_reaction
            poison_reaction(self,target)
        if kind == 'burn':
            self.six_reaction_burn_changed(target)
        if kind in rakan.CONTROL:
            rakan.try_aid(self, target)

    def _emit_mod_event(self, owner, event, source=None, target=None, amount=0, overheal=0, *, shield_hit=False):
        if owner is not None and event=='hit' and self.state(owner).pop('box_curse',False) and target and target['hp']>0:
            self.control(owner,target,'curse',1)
        if owner is not None and event == 'skill_cast':
            rakan.grant_feather(self, owner)
        if owner is not None:
            if passive_effect(owner) in ('dec_fiddle_p', 'dec_dj_p') or self.state(owner).get('fiddle_drain') or self.state(owner).get('fiddle_ghost'):
                winter.event(self, owner, event, target, overheal)
            self.rework_event(owner, event, source, target, amount)
            self.ranged_event(owner, event, source, target, amount, overheal)
            if event in ('shield_break', 'death'):
                self.six_ftc_event(owner, event)
            if event == 'death':
                self.six_batch_notify_death(owner, source)
            if self._buff(owner, 'camille_wild'):
                from abyss_equip_passives import on_event
                on_event(self,owner,event,source,target,amount,overheal,shield_hit=shield_hit)
                return False
            if event == 'damage_taken':
                self.six_reaction_taken(owner, amount)
            if event == 'hit' and target is not None:
                self.six_batch_vayne_event(owner, event, target)
            if event == 'crit' and self.six_batch_passive(owner, 'yasuo'):
                self._tick_slot_cd(owner, '_skill_cd_b')
                if owner.get('battle_form') == 'spec2':
                    self._tick_slot_cd(owner, '_skill_cd_b')
            if event == 'kill':self.six_star_extend_yi(owner)
            self.six_next_event(owner,event,target)
            self.six_star_event(owner,event,target,amount,overheal)
            self.six_followup_event(owner,event,target,source,overheal)
        self.yasuo_event(owner,event,source,target,amount)
        self.kaisa_event(owner,event,source,target)
        self.demon_event(owner,event,source,target)
        return super()._emit_mod_event(owner,event,source,target,amount,overheal,shield_hit=shield_hit)

    def _remove_all_good(self, unit, limit=None):
        count = super()._remove_all_good(unit, limit)
        state = self.state(unit)
        if (limit is None or count < limit) and state.get('kayle_sanctuary_round') == self.round_index:
            state.pop('kayle_sanctuary_round')
            count += 1
        return count

    def _tick_slot_cd(self, owner, key):
        super()._tick_slot_cd(owner,key)
        if key=='_skill_cd_leader':self.kaisa_try_hunt(owner)

    def _remove_buff(self, unit, kind, consume=False, clear_shields=True, clear_relic_dots=True):
        if kind == 'root':
            self.state(unit).pop('root', None)
        super()._remove_buff(unit, kind, consume, clear_shields, clear_relic_dots)

    def _purify_exhausted(self, unit):
        if self._buff(unit, 'camille_wild'):
            return
        if passive := self.six_next_passive(unit, 'sivir'):
            self.six_next_heal(unit, unit['hp_max'] * passive[5])

    def _curse_applied(self, unit):
        super()._curse_applied(unit)
        self.six_batch_curse(unit)

    def _add_manual_skill_dot(self, target, key, kind, ap_tick, hp_max_fraction,
                              rounds, source, damage_type, stack):
        if self.six_batch_kayle_immune(target, kind) or self.state(target).get("annie_until", 0) > self.state(target)["serial"]:
            return False
        return super()._add_manual_skill_dot(target, key, kind, ap_tick, hp_max_fraction,
                                            rounds, source, damage_type, stack)

    def _resolve_lethal(self, target):
        if target.get('morde_ghost'): return
        if target.get('hp', 0) <= 0:
            december.rescue(self, target)
            if target['hp'] <= 0 and not self.rework_lethal(target):
                self.ranged_lethal(target)
        super()._resolve_lethal(target)
        if target.get('hp', 0) <= 0:
            self.six_ftc_lethal(target)

    def _record_tour_output(self, source, target, damage_type, hp_before, damage, shield_damage):
        if source is None or damage_type not in (1, 2, 3, 6, 7, 8):
            return
        if self._team_number(source) == self._team_number(target):
            return
        output = min(max(0, hp_before), max(0, damage)) + shield_damage
        if not output:
            return
        scorer = source
        while scorer.get('summon_owner_token'):
            parent = next((unit for unit in scorer['_team']
                           if unit.get('_owner_token') == scorer['summon_owner_token']), None)
            if parent is None or parent is scorer:
                break
            scorer = parent
        scorer['_tour_output'] = scorer.get('_tour_output', 0) + output

    def _injured(self, target, amount, damage_type=0, source=None, dot_kind=None, receipt=None,
                 fixed_recovery=False, derived=False, is_crit=False, ignore_toughness=False):
        from abyss_equip_passives import DERIVED_ORIGINS
        if damage_type in (1,2,3,6,7,8) or dot_kind:
            carrier = self.state(target).get('carrier')
            if carrier and carrier['hp'] > 0:
                target = carrier
        if (damage_type in (1,2,3,6,7,8) or dot_kind) and self.state(target).get('kayle_sanctuary_round') == self.round_index:
            return 0
        relic_hit = getattr(self, '_equip_origin', None) in DERIVED_ORIGINS
        if not relic_hit and source is not None and not dot_kind and self._skill_motion_interrupted(source):
            return 0
        ctx = self._context(source) if source else None
        state = self.state(target)
        counter = None
        if (target.get('_summit_guard') and amount > 0 and damage_type in (1, 2, 3)
                and not (relic_hit or derived or dot_kind or receipt and 'vow_share' in receipt)):
            counter = summit.guard(self, target, source, ctx)
            if counter:
                amount = _to_int(amount*(1-counter[6]))
        if (not dot_kind and ctx and ctx['kind'] in ('active','passive') and passive_effect(source) == 'evelynn_poison'
                and source.get('skillB') and damage_type in (1,2,3) and self._has_manual_dot_kind(target,'poison')):
            amount *= 1.6 if source.get('battle_form') == 'spec1' else 1.3
        # Relic white damage bypasses native modifiers, but its settled damage
        # still reaches the regular bookkeeping and post-hit reactions below.
        if not relic_hit and not (receipt and 'vow_share' in receipt):
            if source and damage_type in (1, 2) and not dot_kind and state.get('empyrean_marks'):
                amount = empyrean.ally_damage(self, state['empyrean_marks'], source, amount)
            if (source and self._team_number(source)!=self._team_number(target) and damage_type in (1,2,3,6,7,8)
                    and self._buff(target,'curse') and (ctx or {}).get('baron_captain')):
                amount *= 2
            if damage_type in (1,2,3,6,7,8) and state.get('zed_marks'):
                amount *= 1 + state['zed_marks'] * (.08 if target['hp']*2 < target['hp_max'] else .05)
            if (source and ctx and ctx['kind'] == 'active' and damage_type in (1, 2, 3)
                    and self._team_number(source) != self._team_number(target)
                    and ('apple_exposed' in state or 'apple_exposed' in self.state(source))):
                amount = winter.apple_incoming(self, source, target, amount)
            amount = self.six_reaction_incoming(target, amount, damage_type, source)
            amount = self.six_batch_damage_received(target, amount, damage_type, source, dot_kind)
            guard = state.get('guard')
            if state.get('alistar_guard104') and damage_type != 4:
                amount = _to_int(amount*round(max(0,1-state['alistar_guard104'].get('reduction',.8)),10))
            if ctx and ctx['kind'] in ('active','basic') and 1<=damage_type<=3 and guard and guard['charges']>0:
                ctx['guards'][id(target)] = target
                amount = _to_int(amount*(0 if guard['kind']=='kayle' else max(0,1-.55*guard.get('effect',1))))
            amount = self.six_followup_damage_received(target, amount, damage_type, source, dot_kind)
            amount = self.six_ftb_incoming(target, amount, damage_type, source, dot_kind)
            amount = self.six_ftc_incoming(target, amount, damage_type)
            amount = self.ranged_incoming(target, amount, damage_type, source, dot_kind)
            amount = voli.incoming_damage(self, target, amount, damage_type, dot_kind)
            amount = self.rework_incoming(target, amount, damage_type, source, dot_kind)
        before=target.get('hp',0);shield_before=self._buff_value(target,'shield')
        source_can_trigger = source is not None and not self._buff(source, 'camille_wild')
        sustain = source_can_trigger and damage_type in (1, 2, 3, 6, 7, 8) and self.six_reaction_passive(source, 'mf')
        if receipt is None and (sustain or relic_hit or passive_effect(target) == 'champion_camille_fmvp'):
            receipt = {}
        if relic_hit:
            receipt['shield_absorbed'] = 0
            derived = True
        dealt=super()._injured(target,amount,damage_type,source=source,dot_kind=dot_kind,receipt=receipt,
                              fixed_recovery=fixed_recovery,derived=derived,is_crit=is_crit,
                              ignore_toughness=ignore_toughness)
        lost=max(0,before-max(0,target.get('hp',0)))
        shield_damage = (receipt['shield_absorbed'] if relic_hit
                         else max(0, shield_before-self._buff_value(target, 'shield')))
        taken = lost + shield_damage
        if taken and (dot_kind=='poison' or damage_type==6 and not dot_kind):
            from hero_adjustment_battle_107 import poison_reaction
            poison_reaction(self,target)
        self._record_tour_output(source, target, damage_type, before, dealt, shield_damage)
        if damage_type in (1, 2, 3, 6, 7, 8):
            empyrean.after_damage(self, source, target, taken, before > 0 >= target['hp'])
        december.after_damage(self,source,target,lost,damage_type,ctx)
        if lost and damage_type in (1,2,3,6,7,8) and not self._buff(target,'camille_wild') and self.six_followup_passive(target,'tahm'):
            state['six_tahm_grey']=state.get('six_tahm_grey',0)+lost
        grey=state.get('grey')
        if grey and taken>0 and damage_type!=4:
            factor=grey['effect'];grey['value']=min(target['hp_max']*.2*factor,grey['value']+taken*.4*factor)
        if ctx and 1<=damage_type<=3:
            dealt_hp=min(max(0,before),max(0,dealt))
            ctx['hp_damage']=ctx.get('hp_damage',0)+dealt_hp
            if damage_type==1:ctx['six_physical_hp']=ctx.get('six_physical_hp',0)+dealt_hp
            entry=ctx['targets'].setdefault(id(target),[target,0]);entry[1]+=taken
            if target['hp']<=0 and self.hero(target) and all(u is not target for u in ctx['kills']):ctx['kills'].append(target)
        if source is not None and 1<=damage_type<=3:
            self.six_followup_direct_hit(source,target,ctx,taken)
        if source_can_trigger and damage_type in (1, 2, 3, 6, 7, 8):
            self.six_batch_after_damage(source, target, taken)
        if sustain:
            self.six_reaction_mf_dealt(source, target, receipt.get('actual', 0)+receipt.get('shield_absorbed', 0))
        self.six_next_after_damage(source,target,damage_type,lost,taken,dot_kind,ctx)
        self.six_ftb_after_damage(source, target, damage_type, lost, taken, dot_kind, ctx, derived=derived)
        if counter or (lost and source_can_trigger and damage_type in (1, 2, 3) and not derived and not dot_kind):
            summit.after_damage(self, source, target, ctx, before, lost, taken, counter)
        if target.get('hp',0)<=0:self.death(target, source)
        if before>0 and target.get('hp',0)<=0 and source_can_trigger and self._team_number(source)!=self._team_number(target):
            self.queue_cat_skin_kill(source)
            self.queue_santa_kill(source,target)
        if lost:
            rakan.after_damage(self, target, before)
        # Finish this hit's lifesteal and aid before the trophy heals Camille.
        if receipt and receipt.pop('camille_fmvp', False):
            from champion_camille_battle import summit_rain
            summit_rain(self, target)
        return dealt

    def _native_damage(self, attacker, target, multiplier, damage_type, share=1, *,
                       raw_override=None, defense_base=None, no_crit=False, no_crit_raw=0, guaranteed=False):
        if attacker.get('_batch_sand') or self._skill_motion_interrupted(attacker):
            self._ability_last_hit = False
            return 0
        attack=self._attack
        if not attack:
            self._ability_last_hit=True
            if raw_override is not None or no_crit_raw:
                attack_power = self._get_damage(attacker)
                raw = raw_override if raw_override is not None else attack_power * multiplier
                multiplier = (raw + no_crit_raw) / max(1, attack_power)
            return super()._native_damage(attacker,target,multiplier*share,damage_type)
        ctx=self._context(attacker)
        if ctx and 'summit_panel' in ctx:
            raw_override = ctx['summit_panel']['ap'] * multiplier
            defense_base = ctx['summit_panel']['base']
        multiplier, no_crit_raw = self.promoted_direct(attacker, target, multiplier, damage_type, ctx, no_crit_raw)
        no_crit = bool(no_crit or (ctx and ctx.get('no_crit')))
        if ctx is not None:
            ctx['ranged_aim'] = target
        rengar=self.six_followup_passive(attacker,'rengar')
        crit_rate = rengar[0] if rengar and ctx and ctx['kind']=='active' else 1
        force_crit = bool(not no_crit and ctx and (
            ctx.get('six_force_crit') or passive_effect(attacker) == 'pantheon_execute' and self.promoted_slot(attacker)
            and target['hp'] < .35*target['hp_max']))
        crit = 1 if guaranteed and no_crit else self._roll_attack(
            attacker, target, crit_rate=crit_rate, force_crit=force_crit, guaranteed_hit=guaranteed,
            crit_bonus=self.demon_crit_bonus(attacker)+(ctx.get('master_crit_bonus',0) if ctx else 0), no_crit=no_crit)
        self._ability_last_hit = bool(crit)
        if not crit:
            return 0
        original_damage_type = damage_type
        no_crit_raw += self.six_ftb_basic_bonus(attacker, target, ctx)
        if ctx and ctx.get('cat_capture') and crit>1:ctx['cat_crits']+=1
        if ctx and ctx.get('six_crit_true') and crit>1 and damage_type == 1:
            damage_type=3
            multiplier=self._true_skill_coefficient(multiplier)
        row_a=self._config.get('avatar',{}).get(attacker.get('aid'),{});row_b=self._config.get('avatar',{}).get(target.get('aid'),{})
        sign_a=(row_a.get('tl') or [0,0,0])[0];sign_b=(row_b.get('tl') or [0,0,0])[0]
        raw=to_int(self._get_damage(attacker)*float(multiplier) if raw_override is None else raw_override)
        # Damage scaled from another stat may name that stat as the base the target's defense is measured against.
        if raw_override is not None and '_mundo_panel' in attacker:
            mundo.sync_attack(self, attacker)
        # Defense-derived attack contributes to the same comparison as panel
        # attack. Preserve explicit bases on armor strikes and chain damage.
        base_attack = defense_base
        if base_attack is None:
            base_attack = self.six_ftc_attack(attacker, attacker.get('ap', 0)) + voli.attack_bonus(self, attacker)
        armor = self._defense_against(attacker, target, 1)
        resistance = self._defense_against(attacker, target, 2)
        from abyss_equip_passives import conversion
        fraction = conversion(self, attacker) if damage_type in (1, 2) else 0

        def channel_damage(value):
            amount = damage_before_final(value * (1 - fraction), sign_a, sign_b, damage_type,
                                         armor, resistance, attack, share,
                                         base_attack=base_attack, rules=self._combat_rules)
            if fraction:
                amount += damage_before_final(value * fraction, sign_a, sign_b, 3, 0, 0,
                                              attack, share, base_attack=base_attack,
                                              rules=self._combat_rules)
            return amount

        amount = self._final_direct_damage(channel_damage(raw), target, crit, force_crit)
        if no_crit_raw:
            amount += self._final_direct_damage(channel_damage(no_crit_raw), target, 1, force_crit)
        receipt={}
        result = self._injured(target, amount, damage_type, source=attacker, receipt=receipt,
                               is_crit=crit>1, ignore_toughness=force_crit)
        self.six_ftc_hit(attacker, target, original_damage_type, crit, ctx)
        self.six_star_extra_damage(attacker,target,ctx,raw,share,crit,sign_a,sign_b)
        self._ability_last_hit=True
        if crit>1:
            if passive_effect(attacker) == 'six_kennen_p' and attacker.get('battle_form') != 'spec1' and ctx and ctx.get('six_slot') == 'skillB':
                stunned = self._buff(target, 'stun')
                if stunned:
                    stunned.round += 1
            self._emit_mod_event(attacker,'crit',attacker,target,receipt.get('actual',0))
            self.yasuo_critical(attacker,target,receipt.get('settled',0))
        return result

    def _autonomous_target(self, attacker, target):
        passive = passive_effect(attacker)
        if passive in ('six_next_malzahar_p', 'skin2_1206_2'):
            choices = self.six_star_lane(attacker, self._get_range(attacker), front=True)
            if choices and passive == 'skin2_1206_2':
                target = choices[-1]
            elif passive == 'six_next_malzahar_p':
                target = next((u for u in choices if not self._buff(u,'silence')),target)
        elif mundo.has_passive(attacker):
            return mundo.pick_basic_target(self, attacker, target)
        return target

    def _basic_attack(self, attacker, target, *, focus=False, lucian_second=False):
        if (attacker['aid'] == baobao.BOMB or attacker.get('_iron_mushroom') or self.state(attacker).get('empyrean_channel') or
                self.state(attacker).get('fiddle_drain') or self.state(attacker).get('janna_channel') or self.state(attacker).get('ranged_disarm')):
            return
        if self._buff(attacker, 'camille_wild'):
            with self.context(attacker, 'basic'):
                self._native_damage(attacker, target, 1, (attacker.get('tpl') or [0, 1, 1])[2])
            self._emit_mod_event(attacker, 'basic_attack', attacker, target)
            return
        from champion_camille_battle import kit_action
        from champion_kaisa_battle import kit_action as kaisa_action
        if kit_action(attacker, 'skill', 'rain'):
            return
        state = self.state(attacker)
        double_shot = (not lucian_second and self.ranged_kind(attacker) == 'lucian'
                       and state.pop('master_double_shot', False))
        vigilance = state.pop('master_vigilance', 0) if double_shot else 0
        if attacker.get('battle_form') == 'spec1': vigilance = 0
        riven = self.six_next_passive(attacker, 'riven')
        riven_targets = self.six_next_radius(attacker, target, 600) if riven else ()
        with self.context(attacker,'basic') as ctx:
            self.six_star_begin(attacker,ctx,None)
            if double_shot or lucian_second:
                crit_bonus = int(mechanic_value(self._config, attacker, 'lucian_senna_double_crit', 0))
                if crit_bonus > 0 and any(
                        u is not attacker and u['hp'] > 0 and u['line'] == attacker['line']
                        and str(u.get('aid', '')).startswith('A_1144_')
                        for u in (self.a if self._team_number(attacker) == 1 else self.b)):
                    ctx['lucian_senna_crit'] = crit_bonus
            before=target['hp'];damage_type=(attacker.get('tpl') or [0,1,1])[2]
            ratio=attacker['skillB']['skills'][0][4] if passive_kind(attacker)=='six_caitlyn_p' else 1
            if (demon_ratio:=self.demon_basic_ratio(attacker)) is not None:
                ratio=demon_ratio
                if self.demon_take_force_crit(attacker):ctx['six_force_crit']=True
            graves=self.six_next_passive(attacker,'graves')
            shen=self.state(attacker).get('six_shen')
            if shen and shen['charges']>0:
                ctx['six_shen_strike']=True
                shen['charges']-=1
            if empyrean.has_passive(attacker):
                empyrean.basic(self, attacker, target, focus=focus)
            elif not self.six_batch_kayle_attack(attacker, damage_type):
                targets=[target]
                if self.state(attacker).get('ranged_spray'):
                    targets = [target, *(u for u in self.ranged_foes(attacker) if u is not target)]
                if graves:
                    targets=(self.six_star_lane(attacker,500)[:1] if attacker.get('battle_form')=='spec1'
                             else self.six_star_lane(attacker,500,front=True))
                if self.six_next_passive(attacker,'diana'):
                    targets=self.six_star_lane(attacker,600 if attacker.get("battle_form")=="spec2" else 350,forward=True) or targets
                for victim in targets:
                    before=victim['hp']
                    shot_ratio = mechanic_value(self._config, attacker, 'lucian_second_shot_ratio', .75) if lucian_second else ratio
                    if graves:
                        gap=abs(attacker['pos']-victim['pos'])
                        shot_ratio=graves[4 if gap<=200 else 5 if gap<=350 else 6]*(1+state.get('next_graves_basic',0))
                    if (double_shot or lucian_second) and attacker.get('battle_form') == 'spec1':
                        shot_ratio = 2.2
                    self._native_damage(attacker, victim, shot_ratio, 1 if lucian_second else damage_type)
                    if self._ability_last_hit:
                        self._book_attack_effects(attacker,victim,max(0,before-victim['hp']))
                        if winter.has_passive(attacker, 'dec_hunter_p'):
                            winter.hunter_knock(self, attacker, victim)
        self.rework_basic(attacker, target, ctx)
        entry = ctx['targets'].get(id(target))
        if entry and state.get('tibbers_command'):
            winter.tibbers_hit(self, attacker, target)
        for victim, _ in list(ctx['targets'].values()):
            mundo.basic_hit(self, attacker, victim)
            voli.basic_hit(self, attacker, victim)
        senna.basic_finished(self, attacker, target, entry is not None, entry[1] if entry else 0)
        for victim, _ in ctx['targets'].values():
            if victim is not target:
                senna.assist(self, attacker, victim, True)
        self.ranged_basic_finished(attacker, target, id(target) in ctx['targets'])
        self.twin_attack107(attacker, target)
        self.six_ftc_basic_attack(attacker)
        self.polar_basic_attack(attacker,target)
        if len(riven_targets) > (1 if attacker.get('battle_form')=='spec2' else 3) and attacker['hp'] > 0:
            with self.context(attacker, 'passive'):
                for foe in riven_targets:
                    if foe['hp'] > 0:
                        if attacker.get('battle_form')!='spec2': self.control(attacker, foe, 'stun', 1)
                        self._native_damage(attacker, foe, riven[4], 1)
        if attacker.get('battle_form')=='spec2' and self.state(attacker).get('six_lee_armed'):
            self.six_followup_punch_b(attacker, target, entry is not None)
        self._emit_mod_event(attacker,'basic_attack',attacker,target)
        if double_shot:
            self.lucian_second_shot(attacker, target, entry is not None, vigilance)
        return entry is not None

    def _focus_fire(self, allies, target):
        self.rework_focus(target)
        return super()._focus_fire(allies, target)

    def _skill_motion_interrupted(self, attacker):
        return any(ctx['owner'] is attacker and ctx.get('ftc_move_interrupted')
                   for ctx in self.ability_contexts)

    def _intercept_skill_move(self, mover, lane):
        ctx = self._context(mover)
        if not ctx or ctx['kind'] != 'active' or not (self.ranged_intercept(mover) or self.six_ftc_intercept(mover, lane)):
            return False
        ctx['ftc_move_interrupted'] = True
        return True

    def _apply_dash(self, attacker, enemies, distance):
        if distance > 0 and not self._rooted(attacker) and self._intercept_skill_move(attacker, attacker['line']):
            return
        previous = (attacker['line'], attacker['pos'])
        result = super()._apply_dash(attacker, enemies, distance)
        self.ranged_moved(attacker, *previous, advance=distance > 0)
        self.rework_moved(attacker, *previous, False)
        if (attacker['line'], attacker['pos']) != previous:
            rakan.grant_feather(self, attacker)
        return result

    def _check_move(self, unit, forward, distance=0, forced=False):
        if self.state(unit).get('carrier'):
            return 0
        if not forced and (self.state(unit).get('empyrean_channel') or self.state(unit).get('janna_channel')):
            return False
        if skill_effect(unit.get('skill')) == 'dec_fiddle_n' and not forced:return False
        if unit.get("_six_star_turret") or forced and self.state(unit).get("channel"):return False
        if forced and (mundo.blocks_forced_move(self, unit) or voli.unstoppable(self, unit)):return 0
        cast = self._context()
        if forced and cast and skill_effect(cast.get('skill')) == 'xin_guard' and cast.get('six_slot') == 'leader_skill':
            if self.state(unit).get(('master_duel', self.state(cast['owner'])['index'])):
                return 0
        if (distance and not forced and not self._rooted(unit)
                and (self._intercept_skill_move(unit, unit['line']) if forward else self.ranged_intercept(unit))):
            return 0
        previous=unit['pos'];result=super()._check_move(unit,forward,distance,forced)
        if unit['pos']!=previous:self.state(unit).pop('channel',None)
        self.ranged_moved(unit, unit['line'], previous, forced=forced, advance=forward)
        self.rework_moved(unit, unit['line'], previous, forced)
        if result:
            if forced:
                rakan.try_aid(self, unit)
            else:
                rakan.grant_feather(self, unit)
        return result

    def _reline(self, unit, line, pos=None, offset=None, forced=False, *, through_front=False):
        if self.state(unit).get('carrier') and not forced:
            return False
        if not forced and (self.state(unit).get('empyrean_channel') or self.state(unit).get('janna_channel')):
            return False
        if unit.get('_siege_grade'):
            if not forced or pos is not None or line != siege.victory_target(self, unit):
                return False
        elif unit.get('_six_star_turret') or forced and self.state(unit).get('channel'):
            return False
        if forced and (mundo.blocks_forced_move(self, unit)
                       or int(line) == unit['line'] and voli.unstoppable(self, unit)):
            return False
        previous = (unit['line'], unit['pos'])
        cross_lane = previous[0] != int(line)
        context = self._context(unit)
        active_movement = not forced and not self._rooted(unit) and context is not None
        if active_movement and self.ranged_intercept(unit):
            return False
        if active_movement and not cross_lane and pos is not None:
            destination = pos if through_front else self._get_final_pos(self._team_number(unit), line, pos)
            direction = -1 if self._team_number(unit) == 1 else 1
            if (destination - previous[1]) * direction > 0 and self._intercept_skill_move(unit, line):
                return False
        result = super()._reline(unit, line, pos, offset, forced, through_front=through_front)
        if (unit['line'], unit['pos']) != previous:
            self.state(unit).pop('channel', None)
        direction = -1 if self._team_number(unit) == 1 else 1
        self.ranged_moved(unit, *previous, forced=forced, advance=cross_lane or (unit['pos']-previous[1])*direction > 0)
        self.rework_moved(unit, *previous, forced)
        if (unit['line'], unit['pos']) != previous:
            if forced:
                rakan.try_aid(self, unit)
            elif not context or context['kind'] != 'reaction':
                rakan.grant_feather(self, unit)
        if result and cross_lane and unit['line'] != previous[0]:
            summit.departed(self, unit, *previous, forced=forced)
        if result and active_movement and cross_lane and self._intercept_skill_move(unit, line):
            return False
        return result

    def _get_speed(self, unit):
        if skill_effect(unit.get('skill')) == 'dec_fiddle_n':return 0
        value=super()._get_speed(unit) * (1 + self._buff_value(unit, 'baobaoGift'))
        value *= 1 + self._aatrox_world_ender(unit).get('attack', 0)
        return _to_int(value*(1+self._buff_value(unit,'strong'))/(1+self._buff_value(unit,'weak'))*self.six_followup_speed(unit)*self.six_batch_speed(unit))

    def _get_range(self, unit):
        if voli.infinite_range(self, unit):return self._LINE_POS
        if self.six_next_passive(unit,'graves'):return 500
        if unit.get('battle_form')=='spec2' and passive_effect(unit)=='six_caitlyn_p':return 2000
        if unit.get('battle_form')=='spec2' and self.six_next_passive(unit,'diana'):return 600
        return (1800 if unit.get('battle_form') == 'spec2' else 3000) if self.six_batch_kayle_stage(unit) else super()._get_range(unit) + 25 * unit.get('_senna_souls', 0)

    def _get_crit(self, unit):
        panel = (self._context(unit) or {}).get('summit_panel')
        if panel:return panel['crit']
        from laughing_batman_battle import secondary
        value=super()._get_crit(unit) + 200 * unit.get('_senna_souls', 0)
        yasuo = self.six_batch_passive(unit, 'yasuo')
        if yasuo:
            temporary = self._buff_value(unit, 'critup')
            value = int((value-temporary)*yasuo[4]+temporary)
        turns=self.state(unit).get('six_polar_turns',0)
        if turns:
            base=value-self._buff_value(unit,'critup')
            growth=self.six_star_row(unit.get('skillB')).get('sixStarPolarGrowth105',0)
            value+=int(max(0,base)*turns*growth)
        return secondary(self, unit, value + winter.aura(self, unit, 'crit') + (self._context(unit) or {}).get('lucian_senna_crit', 0))

    def _get_tough(self, unit):
        from laughing_batman_battle import secondary
        p = summit.kit(unit, 'relief')
        bonus = p[5] if p and not self._buff(unit, 'camille_wild') else 0
        return secondary(self, unit, super()._get_tough(unit) + winter.aura(self, unit, 'tough') + bonus)

    def _status_immune(self, target):
        state = self.state(target)
        return (state.get('fiddle_ghost') or state.get('annie_until', 0) > state['serial']
                or super()._status_immune(target))

    @contextmanager
    def manual_skill_context(self, attacker, skill):
        row=self.skill_definition(skill)
        settings=skill.get('nativeSettings104',{})
        ctx=self._context(attacker)
        previous=(ctx['damage_factor'],ctx['effect_factor'])
        ctx['damage_factor']=self._factor(settings.get('manualDamageMultiplier',row.get('manualDamageMultiplier')))
        ctx['effect_factor']=self._factor(settings.get('manualEffectMultiplier',row.get('manualEffectMultiplier')))
        try:
            yield ctx
        finally:
            ctx['damage_factor'],ctx['effect_factor']=previous

    def _apply_native_skill(self, attacker, enemies, slot='skill'):
        if self._buff(attacker, 'camille_wild') or rakan.charmed(self, attacker) or self._skill_motion_interrupted(attacker):
            return False
        skill=attacker.get(slot)
        if not isinstance(skill,dict) or not skill.get('skills'):return False
        # Some combat events pass a raw team roster instead of opponents().
        enemies = [u for u in enemies if not u.get('_ability', {}).get('carrier')]
        with self.context(attacker,'active',skill) as ctx:
            state = self.state(attacker)
            charge = slot != 'skillB' and state.get('dj_crit', 0) > 0 and not ctx.get('dj_blessed')
            if charge:
                state['dj_crit'] -= 1
                ctx['dj_blessed'] = ctx['six_force_crit'] = True
            self.six_star_begin(attacker,ctx,slot)
            result=super()._apply_native_skill(attacker,enemies,slot)
            if charge and not result:
                state['dj_crit'] = min(2, state.get('dj_crit', 0) + 1)
        if ctx.get('ftc_move_interrupted'):
            return True  # An interrupted attempt uses its cooldown without completing the cast.
        self.six_star_finished(attacker,slot,skill,ctx,result)
        if result and slot == 'leader_skill' and skill_effect(skill) == 'kassadin_clone':
            december.shift_right(self, attacker)
        if result and slot in ('skill', 'leader_skill'):
            if self.rework_kind(attacker) == 1215:
                self.rework_lee_shields(attacker)
                self.rework_state(attacker)['lee_basic'] = True
            elif self.rework_kind(attacker) == 1210:
                self.rework_shield_received(attacker)
            self.promoted_finished(attacker,slot,skill,ctx)
            hits = [entry[0] for entry in ctx['targets'].values() if entry[0]['hp'] > 0]
            self.ranged_cooperate(attacker, next(iter(hits), None))
        if result:
            self.six_ftb_finished(attacker, slot)
        if result and slot=='skill':
            attacker['_ability_normal_cast']=True
            self.learn_record(attacker, 'skill')
            state=self.state(attacker)
            if attacker['hp']>0 and state.get('next_dragon') and attacker.get('battle_form') != 'spec1' and not state.get('next_dragon_recast'):
                state['next_dragon_recast']=True
                try:self._apply_native_skill(attacker,self.opponents(attacker),'skill')
                finally:state.pop('next_dragon_recast',None)
        return result

    def _use_skill_slot(self, attacker, enemies, slot, cd_key):
        if self._buff(attacker, 'camille_wild'):
            return False
        if (slot=='leader_skill' and skill_effect(attacker.get(slot)) == 'night_yasuo_c' and self._buff(attacker,'silence')
                and not self.yasuo_cast_silenced(attacker)):
            return False
        attacker.pop('_ability_cd_override',None)
        if slot=='skill':
            attacker.pop('_six_star_refresh_normal',None)
        result=super()._use_skill_slot(attacker,enemies,slot,cd_key)
        if slot=='skill' and attacker.pop('_six_star_refresh_normal',False):
            attacker[cd_key]=-1
        override=attacker.pop('_ability_cd_override',None)
        if result and override is not None:attacker[cd_key]=override
        return result

    def _set_slot_cooldown(self, attacker, slot, cd_key, cooldown):
        if slot=='skill' and attacker.pop('_six_star_refresh_normal',False):
            cooldown = -1
        override = attacker.pop('_ability_cd_override',None)
        super()._set_slot_cooldown(attacker,slot,cd_key,cooldown if override is None else override)

    def _use_turn_start_passive(self, attacker, enemies):
        if passive_effect(attacker) == 'evelynn_poison': return False
        if self.six_star_row(attacker.get('skillB')).get('adjustedCast107')=='snake_p':
            return self._apply_native_skill(attacker,enemies,'skillB')
        if self.six_star_row(attacker.get('skillB')).get('sixStarMasterAuto106'):
            return self._use_skill_slot(attacker,enemies,'skillB','_skill_cd_b')
        if self.six_ftb_turn_start_passive(attacker, mark_opening=True):
            return True
        if passive_kind(attacker) in ('six_next_aoxing_p','six_next_sivir_p'):
            if self._buff(attacker,'stun') or self._buff(attacker,'silence'):
                return False
            return self._use_skill_slot(attacker,enemies,'skillB','_skill_cd_b')
        return super()._use_turn_start_passive(attacker,enemies)

    def explode(self, target, bomb):
        from abyss_equip_passives import delayed_cast
        owner=bomb['owner']
        if owner['hp']<=0:return
        with self.context(owner,'active',damage=bomb['damage']), delayed_cast(self,owner,bomb):
            targets=self.candidates(owner,3-self._team_number(owner),target['line'],target['pos'],250,4)
            if target['hp']>0 and all(u is not target for u in targets):targets=([target]+targets)[:4]
            for victim in targets:self.hit(owner,victim,bomb['coefficient'],2)

    def death(self, unit, killer=None):
        self.link_exit107(unit)
        if self.rework_state(unit).get('skin_removed'):
            return
        if self.state(unit).get('fiddle_drain') or self.state(unit).get('fiddle_ghost'):
            winter.interrupt(self, unit)
            self.state(unit).pop('fiddle_ghost', None)
        winter.apple_death(self, unit)
        december.raise_ghost(self, unit, killer)
        self.promoted_clone_end(unit)
        self.ranged_death(unit)
        self.six_ftc_event(unit, 'death')
        self.six_batch_notify_death(unit, None)
        state=self.state(unit)
        if state.get('death_handled'):return
        state['death_handled']=True
        siege.summon_death(self, unit)
        summit.departed(self, unit, unit['line'], unit['pos'], death=True)
        for key,entry in list(state.items()):
            if not isinstance(key,tuple):continue
            if key[0]=='bomb':
                state.pop(key,None)
                if state.get('bomb_consume_owner') is not entry['owner']:self.explode(unit,entry)
            elif key[0]=='malz' and entry['hops']==0 and entry['ticks']>0:
                state.pop(key,None);owner=entry['owner']
                targets=self.candidates(owner,self._team_number(unit),unit['line'],unit['pos'],300,1,excluded=[unit])
                if targets:
                    if self._status_immune(targets[0]):continue
                    entry['hops']=1;entry['until']=self.state(targets[0])['serial']+1
                    self.state(targets[0])[key]=entry
                    self._status_received(targets[0],'poison')

    def _on_round_end(self):
        self.learn_end_round107()
        self.link_end_round107()

    def _on_round_start(self):
        super()._on_round_start()
        self.learn_start107()
        summit.round_start(self)

    def turn_start(self, owner):
        summit.pre_action(self, owner)
        state=self.state(owner);state['serial']+=1;serial=state['serial']
        if state.get('empyrean_channel') or state.get('empyrean_chains'):
            empyrean.turn_start(self, owner)
        mundo.turn_start(self, owner)
        voli.turn_start(self, owner)
        self.six_fta_pre_control(owner)
        self.ranged_owner_turn(owner)
        for key,entry in list(state.items()):
            if not isinstance(entry,dict):continue
            if isinstance(key,tuple) and key[0]=='bomb' and serial>=entry['until']:
                state.pop(key,None);self.explode(owner,entry)
            elif isinstance(key,tuple) and key[0]=='malz' and serial>=entry['until']:
                entry['ticks']-=1;entry['until']=serial+1
                self._injured(owner,int(entry['tick_damage']),6,source=entry['owner'],dot_kind='phantasm')
                if owner['hp']<=0:return True
                if entry['ticks']<=0:state.pop(key,None)
            elif key=='grey' and serial>=entry['until']:
                state.pop(key,None)
                if owner['hp']>0 and entry['value']>0:self._add_buff(owner,'shield',2,_to_int(entry['value']*self.hero_output_rate_104(owner)))
            elif 'until' in entry and serial>entry['until']:state.pop(key,None)
        if not self._buff(owner, 'camille_wild'):
            self.six_star_owner_turn(owner)
            self.six_ftb_owner_turn(owner)
            self.six_reaction_turn(owner)
        zone=state.get('zone')
        if zone and owner['hp']>0 and not self._buff(owner, 'camille_wild'):
            from abyss_equip_passives import delayed_cast
            with self.context(owner,'active',damage=zone['damage'],effect=zone['effect']), delayed_cast(self,owner,zone):
                for target in self.candidates(owner,3-self._team_number(owner),zone['line'],zone['pos'],350,3):
                    if self.hit(owner,target,1.2,1):self.control(owner,target,'weak',1,.2)
            zone['left']-=1
            if zone['left']<=0:state.pop('zone',None)
        channel=state.pop('channel',None)
        if channel and owner['hp']>0 and not self._buff(owner, 'camille_wild') and not self._buff(owner,'stun') and not self._buff(owner,'silence') and owner['pos']==channel['pos'] and owner['line']==channel['line']:
            from abyss_equip_passives import delayed_cast
            with self.context(owner,'active',damage=channel['damage'],effect=channel['effect']), delayed_cast(self,owner,channel):
                for target in self.enemies(owner,400,maximum=3):
                    if self.hit(owner,target,3.6,2):self.control(owner,target,'weak',2,.3)
            return True
        return owner['hp']<=0

    def _run_unit_turn(self, attacker, sides, side):
        self._skin_action = getattr(self, '_skin_action', 0) + 1
        result = super()._run_unit_turn(attacker, sides, side)
        if attacker.get('_siege_boost'):
            siege.after_turret_action(self, attacker)
        if getattr(self, '_has_siege_towers', False):
            siege.end_action(self)
        return result

    def _run_unit_turn_base(self, attacker, sides, side):
        from champion_camille_battle import kit_action
        from champion_kaisa_battle import kit_action as kaisa_action
        from laughing_batman_battle import before_action, uses_ability

        attacker['_team']=sides[side]
        self._resolve_pending_strike(attacker)
        pending = attacker.pop('_jax_followup_b', None)
        if pending and attacker['hp'] > 0 and pending[0] is self._buff(attacker, 'shield'):
            shield, victim, damage, kind = pending
            if (shield.value > 0 and victim['hp'] > 0 and victim['line'] == attacker['line']
                    and abs(victim['pos']-attacker['pos']) <= 600):
                with self.context(attacker,'response'):
                    for enemy in self.ranged_foes(attacker,victim,300):
                        self._add_buff(enemy,'stun',1)
                        self._native_damage(attacker,enemy,damage,kind)
                if attacker['hp']>0:
                    self._injured(attacker,int(.3*attacker['hp_max']),4,source=attacker)
        if attacker['hp']<=0:return True
        enemies=self.opponents(attacker)
        if not enemies:return False
        for cd in ('_skill_cd','_skill_cd_b','_skill_cd_leader','_skill_cd_book'):self._tick_slot_cd(attacker,cd)
        senna.try_dawn(self, attacker)
        self._use_turn_start_passive(attacker,enemies)
        ended = attacker['hp'] <= 0 or self.turn_start(attacker)
        ftc_skip = not ended and self.six_ftc_owner_turn(attacker)
        skin_skip = not ended and self.rework_turn(attacker)
        if ended or self._tick_buffs(attacker) or attacker['hp'] <= 0 or ftc_skip or skin_skip:
            if attacker['hp'] <= 0:
                if attacker['aid'] == baobao.BOMB or uses_ability(attacker, 'explosion'):
                    if not self.state(attacker).get('death_handled'):
                        self.death(attacker)
                else:
                    self.six_ftc_event(attacker, 'death')
                    self.six_batch_notify_death(attacker, None)
                    siege.summon_death(self, attacker)
            return True
        if '_siege_due' in attacker:
            if self.round_index >= attacker['_siege_due']:
                attacker['hp'] = 0
                self.death(attacker)
            return True
        net = self.state(attacker).get('reaction_elise_net')
        if net and net.pop('skip', False):
            net['until'] = self.state(attacker)['serial']
            return True
        if self._buff(attacker,'stun') or rakan.charmed(self, attacker) or self.state(attacker).get('master_egg'):return True
        if attacker['aid'] == baobao.BOMB or uses_ability(attacker, 'explosion'):
            if not self._buff(attacker, 'silence'):
                self._use_skill_slot(attacker, enemies, 'skill', '_skill_cd')
            return True
        before_action(self, attacker)
        if attacker['hp'] <= 0:
            return True
        if attacker.get('_iron_mushroom'):
            pool=self.six_star_lane(attacker,1500)
            if pool:
                target=min(pool,key=lambda u:u['hp']/u['hp_max'])
                with self.context(attacker,'active'):
                    for _ in range(5):
                        if target['hp']>0: self._native_damage(attacker,target,.95,1)
            return True
        if self.state(attacker).get('fiddle_drain'):
            if attacker.get('leader') and not self._buff(attacker,'silence'):
                self._use_skill_slot(attacker,enemies,'leader_skill','_skill_cd_leader')
            return True
        if self.six_next_channel_turn(attacker):return True
        if self.state(attacker).get('next_storm'):
            if attacker.get('leader'):
                self._use_skill_slot(attacker,enemies,'leader_skill','_skill_cd_leader')
            return True
        enemies=self.opponents(attacker)
        if not enemies:return False
        summoned=self._buff(attacker,'summon') is not None
        global_cast = (kit_action(attacker, 'skill', 'engage') or kaisa_action(attacker, 'skill', 'seeker')
                       or skill_effect(attacker.get('skill')) == 'summit_tour'
                       or uses_ability(attacker, 'grenade'))
        lane_empty = not any(unit['line'] == attacker['line'] for unit in enemies)
        if lane_empty and attacker.get('leader') and attacker['aid'] == baobao.HERO:
            if not self._buff(attacker, 'silence'):
                self._use_skill_slot(attacker, enemies, 'leader_skill', '_skill_cd_leader')
            return True
        if (lane_empty and attacker.get('leader') and rakan.kit_action(attacker, 'leader_skill', 'quickness')
                and self._use_skill_slot(attacker, enemies, 'leader_skill', '_skill_cd_leader')):
            return True
        if (lane_empty and attacker.get('leader') and self.rework_kind(attacker) in (1097, 1211, 1216)
                and not self._buff(attacker, 'silence')
                and self._use_skill_slot(attacker, enemies, 'leader_skill', '_skill_cd_leader')):
            return True
        if global_cast and lane_empty:
            # A global cast from a cleared lane must capture the actual origin
            # before the generic turn logic moves the hero to a different lane.
            if not self._buff(attacker, 'silence'):
                self._use_skill_slot(attacker, enemies, 'skill', '_skill_cd')
                if attacker.get('leader'):
                    self._use_skill_slot(attacker, enemies, 'leader_skill', '_skill_cd_leader')
            return True
        nearby_enemies=enemies
        if summoned:
            nearby_enemies=[u for u in enemies if u['line']==attacker['line']]
        focus=attacker.get('_ability_focus')
        if skill_effect(attacker.get('skill')) == 'dragon_kaisa_n' and not self.kaisa_lane(attacker,attacker['line']):return True
        if skill_effect(attacker.get('skill')) == 'night_yasuo_n' and not self.yasuo_lane(attacker):return True
        if not summoned and focus and focus.get('hp',0)>0:
            target=focus
        else:
            target=min(nearby_enemies,key=lambda u:(u['line']!=attacker['line'],
                                                    abs(u['pos']-attacker['pos']),self.state(u)['index']),
                       default=None)
        if attacker.get('_batch_sand'):
            if target and target['line'] == attacker['line'] and abs(target['pos']-attacker['pos']) > self._get_range(attacker):
                self._check_move(attacker, True)
            return True
        scoped_target = self._scoped_taunt_target(attacker)
        if not summoned and scoped_target is not None:
            target = scoped_target
        skill_first = voli.has_passive(attacker)
        # Close into the actual native attack/cast range before trying melee
        # abilities. The old study attacked across the map without moving.
        if target is not None:
            if target['line']!=attacker['line']:
                self._reline(attacker, target['line'], attacker['pos'])
            if not skill_first and abs(target['pos']-attacker['pos'])>self._get_range(attacker) and self._get_action_type(attacker)!=3:
                self._check_move(attacker,True)
        acted=False
        if not self._buff(attacker,'silence'):
            for slot,cd in (('book_skill','_skill_cd_book'),('skill','_skill_cd')):
                if attacker['hp'] <= 0 or self._buff(attacker, 'stun'):
                    return True
                acted=self._use_skill_slot(attacker,enemies,slot,cd) or acted
        if attacker['hp'] <= 0 or self._buff(attacker, 'stun'):
            attacker.pop('_voli_infinite_range', None)
            return True
        if attacker.get('leader'):acted=self._use_skill_slot(attacker,enemies,'leader_skill','_skill_cd_leader') or acted
        if skill_first:
            try:
                if attacker['hp'] <= 0 or self._buff(attacker, 'stun'):
                    return True
                reach = self._get_range(attacker)
                live_foes = [u for u in self.opponents(attacker) if u.get('hp', 0) > 0]
                if focus and focus.get('hp', 0) > 0:
                    target = focus
                else:
                    target = min(live_foes, key=lambda u: (u['line'] != attacker['line'],
                                                         abs(u['pos'] - attacker['pos']), self.state(u)['index']),
                                 default=None)
                scoped_target = self._scoped_taunt_target(attacker)
                if scoped_target is not None:
                    target = scoped_target
                if target and target['line'] == attacker['line']:
                    if not acted and abs(target['pos'] - attacker['pos']) > reach and self._get_action_type(attacker) != 3:
                        self._check_move(attacker, True)
                    if (attacker['hp'] > 0 and not self._buff(attacker, 'stun') and target['hp'] > 0
                            and abs(target['pos'] - attacker['pos']) <= reach):
                        self._basic_attack(attacker, target if scoped_target is not None else self._autonomous_target(attacker, target))
                return True
            finally:
                attacker.pop('_voli_infinite_range', None)
        if not acted:
            reach=self._get_range(attacker)
            if summoned:
                targets = [] if self._get_action_type(attacker) == 3 else self._find_aim_list(attacker, enemies, reach)
                if targets:
                    target=min(targets,key=lambda u:(u is not focus,abs(u['pos']-attacker['pos']),
                                                     self.state(u)['index']))
                    self._basic_attack(attacker,target)
                    if target is focus:
                        attacker.pop('_ability_focus',None)
            elif target and target.get('hp',0)>0 and abs(target['pos']-attacker['pos'])<=reach:
                self._basic_attack(attacker,target if scoped_target is not None else self._autonomous_target(attacker,target))
        return True
