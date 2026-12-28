"""The second set of stateful six-star kits in the master balance design."""

from form_group_c import form_c
from master_promoted_battle_106 import MasterPromotedKits


class MasterRangedKits(MasterPromotedKits):
    def master_spawn(self, owner, kind):
        wolf = kind == 'wolf'
        anchor = owner if wolf else next(iter(self.six_star_lane(owner, front=True)), owner)
        unit = self._spawn_summon(owner, 'A_2021_6' if wolf else 'A_3002_2', .9 if wolf else 1,
                                  9999 if wolf else 4, action_type=1, position_anchor=anchor,
                                  stat_ratios={'hp_max': 1.4, 'de_ph': 1.25, 'de_ma': 1.25} if wolf else None,
                                  spawn_distance=200 if wolf else None)
        if not unit:
            return None
        unit.update(skill=None, skillB=None, leader_skill=None, book_skill=None)
        if wolf:
            unit['range'] = 350
            self.state(unit)['master_spawn_marks'] = self.state(owner).get('master_marks', 0)
        else:
            # The generic sand soldier has its own existing inheritance rules.
            unit['de_ph'] = int(unit['de_ph']*1.35)
            unit['de_ma'] = int(unit['de_ma']*1.35)
            self._add_buff(unit, 'taunt', 1)
        unit['master_pet'] = kind
        self.state(unit)['master_owner'] = owner
        self.state(owner).setdefault('master_pets', []).append(unit)
        return unit

    def master_pets(self, owner, kind):
        state = self.state(owner)
        pets = [u for u in state.get('master_pets', ()) if u['hp'] > 0]
        state['master_pets'] = pets
        return [u for u in pets if u.get('master_pet') == kind and u['line'] == owner['line']]

    def master_wolf(self, owner):
        wolf = next((u for u in self.state(owner).get('master_pets', ()) if u['hp'] > 0 and
                     u.get('master_pet') == 'wolf'), None)
        if wolf and wolf['line'] != owner['line']:
            self._reline(wolf,owner['line'],wolf['pos'],forced=True)
        return wolf

    def master_prey(self, owner, *, opening=False):
        state = self.state(owner)
        prey = state.get('master_prey')
        if not prey or prey['hp'] <= 0 or prey['line'] != owner['line']:
            foes = [u for u in self.six_star_lane(owner, front=True) if self.hero(u)]
            prey = (foes[0] if foes else None) if opening else self.ranged_low(foes)
            state['master_prey'] = prey
        for wolf in self.master_pets(owner, 'wolf'):
            wolf['_ability_focus'] = prey
        return prey

    def master_hunt(self, owner):
        state = self.state(owner)
        state['master_marks'] = state.get('master_marks', 0)+1
        for twin in [owner, *self.master_pets(owner, 'wolf')]:
            self.ranged_heal(owner, twin, .06*twin['hp_max'])

    def _ranged_super_wukong(self, owner, captain, values):
        enemies = self.six_star_lane(owner, front=True)
        for target in enemies:
            for shield in target.get('_buffs', {}).values():
                if shield.type == 'shield':
                    shield.value *= .5
            if self.ranged_hit(owner,target,values[0]):
                self.ranged_push(target,1000)
                self.ranged_status(owner,target,'sunder',2,.30)
                self.ranged_state(target,('master_hitdown',self.state(owner)['index']),2,amount=3000,debuff=True)
        if enemies and self._buff(owner,'bless'):
            self.ranged_status(owner,enemies[0],'stun',1)
        return bool(enemies)

    def _ranged_kindred(self, owner, captain, values):
        state = self.state(owner)
        wolf = self.master_wolf(owner)
        if captain:
            if wolf is None:
                wolf = self.master_spawn(owner, 'wolf')
            if wolf is None:
                return False
            self.master_prey(owner)
            self.ranged_state(owner, 'master_respite', 2, values=values, lane=owner['line'])
            return True
        prey = self.master_prey(owner)
        foes = self.ranged_foes(owner)
        if not foes:
            return False
        if owner.get('battle_form') != 'spec1':
            self._check_move(owner, False, 200)
        self._add_buff(owner, 'hitup', 1, 4500)
        if prey is not None:
            foes = [prey, *(target for target in foes if target is not prey)]
        shots = [prey or self.six_star_lane(owner, front=True)[0]] if owner.get('battle_form')=='spec1' else foes[:3]
        for target in shots:
            self.ranged_hit(owner, target, values[0], 1)
        if owner.get('battle_form')=='spec2':
            friend = self.ranged_low(self.ranged_allies(owner, exclude=True))
            if friend: self.ranged_heal(owner, friend, friend['hp_max']*.35)
            if wolf and wolf['hp']>0:
                self._remove_all_debuff(wolf)
                self.ranged_heal(owner, wolf, wolf['hp_max']*.35)
            return True
        if wolf and wolf['hp'] > 0:
            self._remove_all_debuff(wolf)
            self.ranged_heal(owner, wolf, .25*wolf['hp_max'])
            front = next(iter(self.six_star_lane(owner, front=True)), None)
            target = prey if prey and prey['hp'] > 0 else front
            if front and target:
                with self.context(wolf, 'active'):
                    if self.dash(wolf, front):
                        exposed = self.state(target).pop(('master_exposed', state['index']), None)
                        bonus = (target['hp_max']-target['hp'])*values[2]
                        if owner.get('battle_form')=='spec1':
                            bonus = min(bonus, 4*self._get_damage(wolf))
                        if exposed:
                            bonus += .06*target['hp']
                        if self.ranged_hit(wolf, target, values[1], 1, bonus=bonus, critical=bool(exposed), sure=bool(exposed)):
                            self.ranged_status(wolf, target, 'sunder', 2, .25)
        return True

    def _ranged_azir(self, owner, captain, values):
        soldiers = self.master_pets(owner, 'sand')
        if captain:
            if not soldiers:
                unit = self.master_spawn(owner, 'sand')
                soldiers = [unit] if unit else []
            for target in self.six_star_lane(owner, front=True, forward=True)[:3]:
                if self.ranged_hit(owner, target, values[0]):
                    self.ranged_push(target, 600)
                    if len(soldiers) == 2:
                        self.ranged_status(owner, target, 'stun', 1)
            for unit in soldiers:
                unit['hp'] = unit['hp_max']
            for ally in self.ranged_allies(owner):
                self._add_buff(ally, 'strong', 2, .55)
                self.ranged_shield(owner, ally, owner['hp_max']*values[1])
        elif len(soldiers) < 2:
            if not soldiers and form_c(owner)==1: self.master_spawn(owner, 'sand')
            return self.master_spawn(owner, 'sand') is not None
        else:
            for unit in soldiers:
                unit['hp'] = unit['hp_max']
                self._remove_buff(unit, 'summon')
                self._add_buff(unit, 'summon', 4)
                self._add_buff(unit, 'taunt', 1)
            front = self.six_star_lane(owner, front=True)
            if front:
                for target in self.ranged_foes(owner, front[0], 350):
                    if self.ranged_hit(owner, target, values[0]):
                        self.ranged_status(owner, target, 'sunder', 2, .30)
                        self.ranged_status(owner, target, 'weak', 2, .25)
        return True

    def master_veigar_add(self, owner, count):
        state = self.state(owner)
        state['master_evil'] = state.get('master_evil', 0)+count

    def _ranged_veigar(self, owner, captain, values):
        lane = self.six_star_lane(owner, front=True)
        if captain:
            target = self.ranged_low(u for u in lane if self.hero(u))
            if target is None:
                return False
            # Split missing-life output from the critical part on the same hit.
            attack = self._get_damage(owner)
            missing = 1-target['hp']/target['hp_max']
            ratio = values[0]+values[1]*missing
            self._context(owner)['master_hit'] = 10000
            if self.ranged_hit(owner, target, values[0], bonus=attack*values[1]*missing) and target['hp'] <= 0:
                self.ranged_cd(owner, '_skill_cd_leader')
                for other in self.ranged_foes(owner, target, 320):
                    self.ranged_hit(owner, other, ratio*.5)
        else:
            for target in lane[:2]:
                if self.ranged_hit(owner, target, values[0]):
                    self.master_veigar_add(owner, int(self.hero(target))+(2 if target['hp'] <= 0 else 0))
        return bool(lane)

    def _ranged_lucian(self, owner, captain, values):
        lane = self.six_star_lane(owner, front=True)
        if not lane:
            return False
        if captain:
            self._add_buff(owner, 'hitup', 2, 6000)
            self._add_buff(owner, 'strong', 2, .30)
            for _ in range(10):
                target = next(iter(self.ranged_foes(owner)), None)
                if target is None:
                    break
                marked = self.marked(owner, target, 'master_lucian')
                if self.ranged_hit(owner, target, values[0], 1) and marked and target['hp'] > 0:
                    self.ranged_hit(owner, target, 0, raw=target['hp_max']*values[1], sure=True)
        else:
            primary = lane[0]
            if self.ranged_foes(owner, radius=350):
                self._check_move(owner, False, 200)
            self._add_buff(owner, 'critup', 1, 3500)
            targets = [primary, *[u for u in lane[1:] if abs(u['pos']-primary['pos']) <= 300][:2]]
            for i, target in enumerate(targets[:1] if owner.get('battle_form')=='spec2' else targets):
                if self.ranged_hit(owner, target, values[bool(i)], 1):
                    self.mark(owner, target, 'master_lucian', 2)
                    self.ranged_status(owner, target, 'sunder', 2, .25)
        return True

    def _ranged_super_ezreal(self, owner, captain, values):
        if captain:
            targets = [(u, 1) for u in self.ranged_foes(owner)]
            other = self.ranged_low(u for u in self.opponents(owner) if u['line'] != owner['line'] and self.hero(u))
            if other:
                targets.append((other, .70))
            advanced = self.state(owner).get('master_overdrive')
            ctx = self._context(owner)
            before = ctx.get('hp_damage', 0)
            if advanced:
                ctx['master_crit_bonus'] = 35
            for target, rate in targets:
                if rate == 1:
                    self._add_buff(target, 'curse', 1, source=owner)
                if self.ranged_hit(owner, target, values[0]*rate):
                    self.ranged_hit(owner, target, values[1]*rate, 3, sure=True)
            if advanced:
                self.ranged_heal(owner, owner, .25*(ctx.get('hp_damage', 0)-before), lifesteal=True)
            return bool(targets)
        lane = self.six_star_lane(owner, front=True)
        if not lane:
            return False
        primary, high = lane[0], self.ranged_high(lane)
        if owner.get('battle_form') != 'spec2': self._check_move(owner, False, 150)
        self._add_buff(owner, 'hitup', 1, 4000)
        if owner.get('battle_form') != 'spec2': self._add_buff(owner, 'shield', 1, owner['hp_max']*values[1], source=owner)
        hit = False
        for target in [primary] if high is primary or owner.get('battle_form')=='spec1' else [primary, high]:
            if self.ranged_hit(owner, target, values[0]):
                hit = True
                if owner.get('battle_form')!='spec1': self._remove_all_good(target,2 if owner.get('battle_form')=='spec2' else 1)
                if self.state(owner).get('master_overdrive'):
                    self.ranged_hit(owner, target, values[2], 3, sure=True)
        if hit:
            self.ranged_cd(owner, '_skill_cd_leader', 1)
        return True

    def master_charge(self, owner):
        state = self.state(owner)
        if state.get('master_overdrive'):
            return
        state['master_charge'] = state.get('master_charge', 0)+1
        if state['master_charge'] == 5:
            state['master_overdrive'] = True
            self._remove_all_debuff(owner)
            self._add_buff(owner, 'bless', 99)

    def master_opening(self, owner, kind):
        if kind == 'kindred':
            self.master_spawn(owner, 'wolf')
            self.master_prey(owner, opening=True)
        elif kind == 'veigar':
            self.master_cage(owner)

    def master_cage(self, owner):
        front = next(iter(self.six_star_lane(owner, front=True)), None)
        if form_c(owner)!=2 and front and owner['hp'] > 0:
            with self.context(owner, 'response'):
                for target in self.ranged_foes(owner, front, 320):
                    if self.ranged_hit(owner, target, 4 if form_c(owner)==1 else 2.30):
                        self.ranged_status(owner, target, 'stun', 1)

    def master_turn(self, owner, kind):
        state = self.state(owner)
        respite = state.get('master_respite')
        if respite and respite['until'] <= state['serial']:
            del state['master_respite']
            a, h, hit = respite['values']
            wolf = self.master_wolf(owner)
            allies = self.ranged_allies(owner)
            for unit in allies+([wolf] if wolf else []):
                self._remove_all_debuff(unit)
                self.ranged_heal(owner, unit, self._get_damage(owner)*a+unit['hp_max']*h)
            if wolf:
                with self.context(owner, 'response'):
                    for target in self.ranged_foes(owner):
                        self.ranged_hit(owner, target, hit)
        if kind == 'veigar' and state['serial']%2 == 0:
            self.master_cage(owner)
        elif kind == 'kindred':
            if not self.master_wolf(owner) and self.round_index >= state.get('master_wolf_ready', 0):
                self.master_spawn(owner, 'wolf')
            self.master_prey(owner)

    def master_floor(self, target, amount, damage_type):
        if damage_type not in (1, 2, 3, 6, 7, 8):
            return amount
        for kindred in self.ranged_roster(target):
            if kindred['hp'] <= 0:
                continue
            respite = self.state(kindred).get('master_respite')
            if not respite or respite['lane'] != target['line']:
                continue
            if self.hero(target) or self.state(target).get('master_owner') is kindred and target.get('master_pet') == 'wolf':
                return min(amount, max(0, target['hp']-max(1, int(.15*target['hp_max']))))
        return amount

    def master_basic(self, caster, target, landed, kind):
        self.promoted_basic(caster,target,landed)
        state = self.state(caster)
        if kind == 'azir' and form_c(caster)!=1:
            passive = (caster.get('skillB') or {}).get('skills', [])
            strike = next((a[4] for a in passive if a[:2] == ['manual_ability', 'six_ranged_azir_p'] and len(a) > 4), .45)
            for i, soldier in enumerate(self.master_pets(caster, 'sand')):
                with self.context(caster, 'response'):
                    for enemy in self.ranged_foes(caster, soldier, 600 if form_c(caster)==2 else 320, forward=True):
                        if self.ranged_hit(caster, enemy, strike*(1 if i == 0 or form_c(caster)==2 else .5)):
                            self.ranged_state(enemy, ('master_hitdown', state['index']), 1, debuff=True, amount=2000)
        elif kind == 'super_ezreal' and state.get('master_overdrive') and landed:
            with self.context(caster, 'response'):
                self.ranged_hit(caster, target, caster['skillB']['skills'][0][4], 3, sure=True)

    def lucian_second_shot(self, owner, target, first_hit, vigilance):
        if first_hit:
            for field in ('_skill_cd', '_skill_cd_leader'):
                self.ranged_cd(owner, field, 1)
        if owner['hp'] <= 0 or self.state(owner).get('ranged_disarm') or self._buff(owner, 'camille_wild'):
            return
        if target['hp'] <= 0:
            target = next(iter(self.ranged_foes(owner)), None)
        if target is None:
            return
        second_hit = self._basic_attack(owner, target, lucian_second=True)
        if second_hit:
            for field in ('_skill_cd', '_skill_cd_leader'):
                self.ranged_cd(owner, field, 1)
        if vigilance and (first_hit or second_hit) and target['hp'] > 0 and owner['hp'] > 0:
            with self.context(owner, 'response'):
                self.ranged_hit(owner, target, (1.8 if owner.get('battle_form')=='spec2' else .95) * vigilance)

    def master_event(self, owner, event, source, target, amount, overheal):
        self.promoted_event(owner,event,source,target,amount,overheal)
        kind = self.ranged_kind(owner)
        state = self.state(owner)
        if event == 'death':
            master = state.get('master_owner')
            if master and owner.get('master_pet') == 'wolf':
                self.state(master)['master_wolf_ready'] = self.round_index+2
            for foe in self.opponents(owner):
                if self.state(foe).get('master_prey') is owner:
                    self.master_hunt(foe)
                    self.master_prey(foe)
        elif event == 'hit' and target and owner['hp'] > 0:
            master = state.get('master_owner')
            if kind == 'kindred' and self.master_prey(owner) is target and target['hp'] > 0:
                self.ranged_state(target, ('master_exposed', state['index']), 99)
            if master and owner.get('master_pet') == 'wolf' and self.state(master).get('master_prey') is target:
                self.master_hunt(master)
            if target.get('master_pet') == 'sand' and self._team_number(owner) != self._team_number(target):
                azir = self.state(target).get('master_owner')
                if azir and form_c(azir)!=2 and azir['hp'] > 0:
                    leader = self.state(azir)
                    leader['master_sand_hits'] = (leader.get('master_sand_hits', 0)+1)%(2 if form_c(azir)==1 else 3)
                    if leader['master_sand_hits'] == 0:
                        slots = [(f, azir.get(f, -1)) for f in ('_skill_cd', '_skill_cd_leader')
                                 if f == '_skill_cd' or azir.get('leader_skill')]
                        self.ranged_cd(azir, max(slots, key=lambda entry: entry[1])[0], 1)
                        ally = self.ranged_low(self.ranged_allies(azir))
                        self.ranged_heal(azir, ally, (.12 if form_c(azir)==1 else .05)*azir['hp_max'])
        elif event == 'skill_cast':
            if kind == 'lucian':
                state['master_double_shot'] = True
            elif kind == 'super_ezreal':
                self.master_charge(owner)
        elif event == 'crit' and kind == 'super_ezreal':
            self.master_charge(owner)
        elif event == 'healed' and kind == 'lucian' and source is not None and source is not owner and self._team_number(source) == self._team_number(owner):
            state['master_vigilance'] = state.get('master_vigilance', 0)+1

    def master_friendly_buff(self, unit, kind, source, previous):
        from champion_rakan_battle import SHIELD_PREFIX
        if (source and source is not unit and self.ranged_kind(unit) == 'lucian' and
                self._team_number(source) == self._team_number(unit) and
                (kind in ('shield', 'strong', 'steel', 'armor', 'hitup', 'fleeup', 'critup', 'toughup')
                 or kind.startswith(SHIELD_PREFIX)) and
                self._buff(unit, kind) is not previous):
            state = self.state(unit)
            state['master_vigilance'] = state.get('master_vigilance', 0)+1
