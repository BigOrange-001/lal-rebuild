"""Native counterparts for the four targeted second-revision skins."""
from skill_effects import passive_effect


class MasterSkinKits:
    def master_skin_values(self, skill):
        if not skill:
            return {}
        action = skill['skills'][0]
        return dict(zip(self.six_star_row(skill).get('skin_v2_keys', ()), action[4:]))

    def master_ball_return(self, owner, target, factor):
        state = self.state(owner)
        holder = state.pop('master_football_host', None)
        if holder is None or not owner.get('skillB'):
            return
        values = self.master_skin_values(owner['skillB'])
        if owner.get('battle_form') != 'spec2':
            power = 4.5 if owner.get('battle_form') == 'spec1' and factor == 1 else values.get('hit',0)*factor
            self.promoted_hero_hit(owner,target,power)
        elif holder is not owner: factor = 1
        self.ranged_heal(owner,holder,self._get_damage(owner)*values.get('heal',0)*factor)
        state['master_goal_until'] = state['serial']+2

    def master_skin_cast(self, owner, skill, family, slot):
        if slot == 2:
            return False
        foes = self.six_star_lane(owner, front=True)
        if not foes and family != 1219:
            return False
        primary = next(iter(foes), None)
        state = self.state(owner)
        values = self.master_skin_values(skill)
        passive = self.master_skin_values(owner.get('skillB'))
        if family == 1201:
            if slot == 0:
                if self.ranged_hit(owner, primary, values['hit'], 1):
                    self.ranged_status(owner, primary, 'silence', 1)
                self.ranged_shield(owner, owner, self._get_damage(owner)*values['shield'])
            else:
                target = self.ranged_low(foes)
                factor = 1.30 if state.pop('master_knight_ready', False) else 1
                missing = 1-target['hp']/target['hp_max']
                self.ranged_hit(owner, target, values['hit']*factor, 3,
                                bonus=self._get_damage(owner)*values['hit']*factor*values.get('executeBonus', .80)*missing)
                if target['hp'] <= 0 and self.hero(target):
                    for ally in self.ranged_allies(owner):
                        self._add_buff(ally,'purify',1)
        elif family == 1213:
            if slot == 0:
                if owner.get('battle_form')!='spec1': self._add_buff(owner,'shield',1,self._get_damage(owner)*values['shield'],source=owner)
                self.ranged_hit(owner,primary,values['hit'])
                holder = state.get('master_football_host')
                if holder is None or holder['hp'] <= 0 or holder['line'] != owner['line']:
                    friends = self.ranged_allies(owner,exclude=True)
                    state['master_football_host'] = (self.ranged_low([u for u in friends if self.hero(u)])
                        if owner.get('battle_form')=='spec2' else self.ranged_high(friends)) or owner
                elif holder is owner:
                    self.master_ball_return(owner,primary,.5)
            else:
                for target in foes:
                    self.ranged_hit(owner,target,values['hit'])
                if state.pop('master_goal_until', -1) >= state['serial']:
                    self.ranged_hit(owner,self.ranged_low(self.six_star_lane(owner)),values['shot'])
                for ally in self.ranged_allies(owner):
                    self._add_buff(ally,'strong',2,values.get('attackBuff',.30))
        elif family == 1216:
            for target in foes if slot else foes[:2]:
                ratio = values.get('cold',values['hit']) if slot == 0 and self.marked(owner,target,'master_cold') else values['hit']
                self.ranged_hit(owner,target,ratio)
                self.mark(owner,target,'master_cold',2)
            if slot:
                self.ranged_state(owner,'master_frost_field',2,lane=owner['line'],values=values)
        elif family == 1219:
            if slot:
                target = next((u for u in self.opponents(owner) if self.marked(owner,u,'master_airborne') and self.hero(u)),None)
                if target is None or not self.dash(owner,target):
                    return False
                for enemy in self.six_star_lane(owner):
                    if self.marked(owner,enemy,'master_airborne'):
                        for _ in range(3):
                            self.ranged_hit(owner,enemy,values['hit'],1)
                state['master_wind_return'] = bool(passive)
            elif primary is None:
                return False
            elif state.get('master_wind',0) >= 2:
                state['master_wind'] = 0
                for enemy in foes:
                    if self.ranged_hit(owner,enemy,values['wind'],1):
                        self.ranged_status(owner,enemy,'stun',1)
                        if self._buff(enemy,'stun'):
                            self.mark(owner,enemy,'master_airborne',1)
                if passive and owner.get('battle_form')!='spec1':
                    self.ranged_shield(owner,owner,self._get_damage(owner)*passive['shield'])
                    state['master_wind_shield'] = self._buff(owner,'shield')
            else:
                self.ranged_hit(owner,primary,values['hit'],1)
                state['master_wind'] = 2 if owner.get('battle_form')=='spec1' else state.get('master_wind',0)+1
        return True

    def master_skin_event(self, owner, event, target):
        passive = passive_effect(owner)
        state = self.state(owner)
        if event == 'turn_end':
            if passive == 'skin2_1201_2':
                state['master_knight_guard'] = self.ranged_low(self.ranged_allies(owner,exclude=True))
            elif passive == 'skin2_1219_2' and state.pop('master_wind_return', False):
                state['master_wind'] = 2
        elif event == 'hit' and target and owner['hp'] > 0:
            ctx = self._context(owner)
            if ctx and ctx['kind'] == 'active':
                for ally in self.ranged_allies(owner,exclude=True):
                    if passive_effect(ally) == 'skin2_1213_2' and self.state(ally).get('master_football_host') is owner:
                        self.master_ball_return(ally,target,1)

    def master_skin_turn(self, owner):
        if passive_effect(owner) != 'skin2_1216_2':
            return
        state = self.state(owner)
        egg = state.get('master_egg')
        if egg and state['serial'] >= egg['until']:
            state.pop('master_egg')
            values = self.master_skin_values(owner.get('skillB'))
            owner['hp'] = max(owner['hp'],int(values.get('rebornHp',.4)*owner['hp_max']))
            for target in self.six_star_lane(owner):
                if self.marked(owner,target,'master_cold') and self.promoted_hero_hit(owner,target,values['hit']):
                    self.ranged_status(owner,target,'stun',1)

    def master_skin_incoming(self, target, amount, kind, source, dot_kind):
        if kind not in (1,2,3) or dot_kind or source is None or self._team_number(source) == self._team_number(target):
            return amount
        state = self.state(target)
        if passive_effect(target) == 'skin2_1216_2' and state.get('master_egg'):
            amount *= .55
        ctx = self._context(source)
        if not ctx or ctx['kind'] != 'active':
            return amount
        guard = state.pop('master_wind_shield', None) if self._get_raw_attack_range(source) > 350 else None
        if guard and self._buff(target,'shield') is guard:
            self._remove_buff(target,'shield')
            if passive_effect(target) == 'skin2_1219_2':
                state['master_wind'] = min(2,state.get('master_wind',0)+1)
                self.promoted_hero_hit(target,source,6.50 if target.get('battle_form')=='spec2' else 1.50,1)
            return 0
        for ally in self.ranged_allies(target,exclude=True):
            ally_state = self.state(ally)
            if ally_state.get('master_knight_guard') is target:
                del ally_state['master_knight_guard']
                ally_state['master_knight_ready'] = True
                values = self.master_skin_values(ally['skillB'])
                transfer = amount*values.get('transfer',.35)
                self._injured(ally,transfer*(1-values.get('transferReduction',.5)),8,source=source)
                self.ranged_shield(ally,target,self._get_damage(ally)*values['shield'])
                return amount-transfer
            field = ally_state.get('master_frost_field')
            if field and field['lane'] == source['line'] and self.marked(ally,source,'master_cold'):
                amount *= 1-field['values'].get('frostReduction',.25)
        return amount
