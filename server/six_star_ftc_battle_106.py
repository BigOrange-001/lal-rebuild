"""Six-star Zac, Nunu, Rammus and Poppy combat mechanics."""
from form_group_c import form_c
from battle_engine import _to_int
from six_star_followup_battle_105 import percent_debuff


class SixStarFtcBattle:
    def six_ftc_passive(self, unit, name):
        if unit is None or unit['hp'] <= 0 or self._buff(unit, 'camille_wild'):
            return None
        actions = (unit.get('skillB') or {}).get('skills') or []
        return actions[0] if actions and actions[0][:2] == ['manual_ability', f'six_ftc_{name}_p'] else None

    def six_ftc_opponents(self, unit):
        return self.b if self._team_number(unit) == 1 else self.a

    def six_ftc_area(self, owner, radius, center=None, *, forward=False, excluded=()):
        center = center if center is not None else owner
        return self.candidates(owner, 3 - self._team_number(owner), center['line'], center['pos'],
                               radius, -1, excluded=excluded, forward=forward)

    def six_ftc_hit_target(self, owner, target, ratio, kind, *, hp_ratio=0, raw=None, defense_base=None):
        if (owner['hp'] <= 0 or target['hp'] <= 0
                or self.state(owner).get('ftc_zac_clump')):
            return False
        if kind == 3:
            ratio = self._true_skill_coefficient(ratio)
        self._native_damage(owner, target, ratio, kind, raw_override=raw,
                            defense_base=defense_base, no_crit=ratio == 0 and hp_ratio > 0,
                            no_crit_raw=owner['hp_max'] * hp_ratio)
        return self._ability_last_hit

    def six_ftc_current_target(self, owner, foes):
        compelled = self.six_ftc_taunt_target(owner)
        return compelled if any(target is compelled for target in foes) else foes[0]

    @staticmethod
    def six_ftc_summoned(unit):
        return bool(unit.get('summon_owner') or unit.get('summon_owner_token')
                    or (unit.get('_buffs') or {}).get('summon'))

    def six_ftc_execute(self, owner, kind, skill):
        if self.state(owner).get('ftc_zac_clump'):
            return False
        action = skill['skills'][0]
        if kind == 'six_ftc_poppy_n' and owner.get('battle_form') == 'spec2':
            ally = self.ranged_high([u for u in self.ranged_allies(owner) if u is not owner and self.hero(u)])
            self.ranged_shield(owner, owner, owner['hp_max']*action[4])
            if ally: self.ranged_shield(owner, ally, owner['hp_max']*action[4])
            return True
        foes = self.six_star_lane(owner, abs(skill['pl'][2]), front=True)
        if not foes:
            return False
        primary = foes[0]
        if kind == 'six_ftc_zac_n':
            return self._ftc_zac_stretch(owner, foes, action)
        if kind == 'six_ftc_zac_c':
            return self._ftc_zac_bounce(owner, primary, action)
        if kind == 'six_ftc_nunu_n':
            return self._ftc_nunu_consume(owner, self.six_ftc_current_target(owner, foes), action)
        if kind == 'six_ftc_nunu_c':
            return self._ftc_nunu_zero(owner, action)
        if kind == 'six_ftc_rammus_n':
            return self._ftc_rammus_spikes(owner, primary, action)
        if kind == 'six_ftc_rammus_c':
            return self._ftc_rammus_quake(owner, action)
        if kind == 'six_ftc_poppy_n':
            return self._ftc_poppy_charge(owner, self.six_ftc_current_target(owner, foes), action)
        if kind == 'six_ftc_poppy_c':
            return self._ftc_poppy_hammer(owner, foes[:2], action)
        return False

    def _ftc_zac_mucus(self, owner):
        if self.six_ftc_passive(owner, 'zac'):
            state = self.state(owner)
            state['ftc_zac_mucus'] = min(4, state.get('ftc_zac_mucus', 0) + 1)

    def _ftc_zac_strike(self, owner, target, ratio, hp_ratio):
        landed = self.six_ftc_hit_target(owner, target, ratio, 2, hp_ratio=hp_ratio)
        if landed and self.hero(target):
            self._ftc_zac_mucus(owner)
        return landed

    def _ftc_zac_stretch(self, owner, foes, action):
        owner['hp'] = max(1, owner['hp'] - _to_int(owner['hp'] * action[6]))
        front, rear = foes[0], foes[-1]
        distance = min(700 if owner.get('battle_form') == 'spec1' else 300, abs(rear['pos'] - front['pos']))
        if distance > 0:
            self._check_move(rear, True, distance, forced=True)
        for target in ([front, rear] if rear is not front else [front]):
            if self._ftc_zac_strike(owner, target, action[4], action[5]) and rear is not front and owner.get('battle_form') not in ('spec1','spec2'):
                self.control(owner, target, 'stun', 1)
        return True

    def _ftc_zac_bounce(self, owner, primary, action):
        if not self.dash(owner, primary):
            return False
        for _ in range(3):
            if owner['hp'] <= 0 or self.state(owner).get('ftc_zac_clump'):
                return True
            for target in self.six_ftc_area(owner, self._skill_area_radius(350), forward=True):
                self._ftc_zac_strike(owner, target, action[4], action[5])
            self._ftc_zac_mucus(owner)
        if owner['hp'] > 0 and not self.state(owner).get('ftc_zac_clump'):
            self._add_buff(owner, 'shield', 2, owner['hp_max'] * action[6], source=owner)
        return True

    def six_ftc_lethal(self, target):
        if self._buff(target, 'camille_wild'):
            return False
        actions = (target.get('skillB') or {}).get('skills') or []
        if not actions or actions[0][:2] != ['manual_ability', 'six_ftc_zac_p']:
            return False
        state = self.state(target)
        if state.get('ftc_zac_revived'):
            return False
        action = actions[0]
        state.update(ftc_zac_revived=True, ftc_zac_clump=True)
        target['hp'] = max(1, _to_int(target['hp_max'] * action[5]))
        self._event('zac_clump', target)
        return True

    def six_ftc_incoming(self, target, amount, damage_type):
        if (damage_type in (1, 2, 3, 6, 7, 8) and self.state(target).get('ftc_zac_clump')
                and (passive := self.six_ftc_passive(target, 'zac'))):
            return _to_int(amount * (1 - passive[6]))
        return amount

    def _ftc_nunu_consume(self, owner, target, action):
        if not self.dash(owner, target):
            return False
        shield = self._buff_value(target, 'shield')
        if form_c(owner)!=1 and shield > 0:
            self._remove_buff(target, 'shield')
            self._emit_mod_event(target, 'shield_break', owner, target)
            self._fixed_true_damage(owner, target, shield * action[7])
            self._add_buff(owner, 'shield', 2, shield * action[7], source=owner)
        if form_c(owner)!=2 and self.six_ftc_summoned(target):
            self.six_ftc_hit_target(owner, target, action[6], 3)
        else:
            self.six_ftc_hit_target(owner, target, action[4], 2)
        self.six_next_heal(owner, owner['hp_max'] * action[5])
        return True

    def _ftc_nunu_zero(self, owner, action):
        self._add_buff(owner, 'shield', 2, owner['hp_max'] * action[4], source=owner)
        for target in self.six_ftc_area(owner, self._skill_area_radius(350)):
            self.control(owner, target, 'weak', 1, percent_debuff(action[5]))
        ctx = self._context(owner)
        self.state(owner)['ftc_nunu_pending'] = (
            action[6], action[7], ctx['damage_factor'] if ctx else 1, ctx['effect_factor'] if ctx else 1
        )
        return True

    def six_ftc_event(self, target, event):
        if target is None or event not in ('shield_break', 'death'):
            return
        if event == 'death':
            if target['hp'] > 0 or not self.six_ftc_summoned(target):
                return
            state = self.state(target)
            if state.get('ftc_nunu_death_seen'):
                return
            state['ftc_nunu_death_seen'] = True
        for owner in self.six_ftc_opponents(target):
            passive = self.six_ftc_passive(owner, 'nunu')
            if passive and owner['line'] == target['line']:
                state = self.state(owner)
                state['ftc_nunu_sated'] = min(4, state.get('ftc_nunu_sated', 0) + (3 if event=='death' and form_c(owner)==1 else 1))
                with self.context(owner, 'passive'):
                    self.six_next_heal(owner, owner['hp_max'] * passive[4])
                self._event('nunu_sated', owner, target, stacks=state['ftc_nunu_sated'])

    def six_ftc_defense(self, owner, value, stat):
        if passive := self.six_ftc_passive(owner, 'nunu'):
            return _to_int(value * (1 + passive[5] * self.state(owner).get('ftc_nunu_sated', 0)))
        if stat == 'de_ph' and (passive := self.six_ftc_passive(owner, 'rammus')):
            return _to_int(value * (1 + passive[4]))
        return value

    def six_ftc_attack(self, owner, value):
        passive = self.six_ftc_passive(owner, 'rammus')
        return value + _to_int(self._get_de_ph(owner) * passive[5]) if passive else value

    def six_ftc_flee(self, unit, value):
        state = unit.get('_ability') or {}
        penalty = state.get('ftc_rammus_flee')
        return value - penalty['amount'] if penalty and state['serial'] <= penalty['until'] else value

    def _ftc_rammus_spikes(self, owner, primary, action):
        if not self.dash(owner, primary):
            return False
        defense = self._get_de_ph(owner)
        self.six_ftc_hit_target(owner, primary, 1, 2, raw=defense * action[4], defense_base=defense)
        if owner['hp'] <= 0:
            return True
        self._add_buff(owner, 'armor', 2, action[5], source=owner)
        for target in self.six_star_lane(owner, front=True)[:2]:
            target = self.garen_control_target(target, owner)
            if target is None or self._status_immune(target):
                continue
            if self._buff(target, 'purify'):
                self._remove_buff(target, 'purify', consume=True)
                continue
            self.state(target)['ftc_rammus_taunt'] = dict(owner=owner, until=self.state(target)['serial'] + 2,
                                                        debuff=True)
        return True

    def six_ftc_taunt_target(self, unit):
        state = self.state(unit)
        taunt = state.get('ftc_rammus_taunt')
        if taunt and state['serial'] <= taunt['until']:
            owner = taunt['owner']
            if owner['hp'] > 0 and owner['line'] == unit['line']:
                return owner
        return None

    def _ftc_rammus_quake(self, owner, action):
        for target in self.six_ftc_area(owner, self._skill_area_radius(350)):
            if (self.six_ftc_hit_target(owner, target, action[4], 2)
                    and target['hp'] > 0 and not self._status_immune(target)):
                if self._buff(target, 'purify'):
                    self._remove_buff(target, 'purify', consume=True)
                    continue
                state = self.state(target)
                state['ftc_rammus_flee'] = dict(amount=action[5], until=state['serial'] + 2, debuff=True)
        state = self.state(owner)
        state['ftc_rammus_quake'] = dict(until=state['serial'] + 2, charges=4, ratio=action[6])
        return True

    def six_ftc_hit(self, source, target, damage_type, critical, ctx):
        if (not ctx or ctx['kind'] not in ('basic', 'active') or source['hp'] <= 0
                or self._team_number(source) == self._team_number(target)):
            return
        if ctx['kind'] != 'basic' and damage_type != 1:
            return
        if passive := self.six_ftc_passive(target, 'rammus'):
            if not passive[6]: return
            defense = self._get_de_ph(target)
            with self.context(target, 'response', skill=target['skillB']):
                self._native_damage(target, source, 1, 2, raw_override=defense * passive[7 if critical > 1 else 6],
                                    defense_base=defense, no_crit=True, guaranteed=True)

    def six_ftc_basic_attack(self, source):
        for owner in self.six_ftc_opponents(source):
            if owner['hp'] <= 0 or owner['line'] != source['line'] or self._buff(owner, 'camille_wild'):
                continue
            state = self.state(owner)
            quake = state.get('ftc_rammus_quake')
            if quake and quake['charges'] > 0 and state['serial'] <= quake['until']:
                quake['charges'] -= 1
                defense = self._get_de_ph(owner)
                with self.context(owner, 'response'):
                    for target in self.six_ftc_area(owner, self._skill_area_radius(350)):
                        self.six_ftc_hit_target(owner, target, 1, 2, raw=defense * quake['ratio'],
                                                defense_base=defense)

    def _ftc_poppy_charge(self, owner, target, action):
        if not self.dash(owner, target):
            return False
        if self.six_ftc_hit_target(owner, target, action[4], 1) and target['hp'] > 0:
            rear = [unit for unit in self.six_star_lane(owner, front=True)
                    if unit is not target and (unit['pos'] - target['pos']) *
                    (1 if self._team_number(target) == 1 else -1) >= 0]
            self._check_move(target, False, 600 if owner.get('battle_form') == 'spec1' else 250, forced=True)
            edge = self._LINE_POS if self._team_number(target) == 1 else 0
            if target['pos'] == edge or any(abs(u['pos'] - target['pos']) <= 200 for u in rear):
                power = owner.get('battle_form') == 'spec1'
                self.six_ftc_hit_target(owner, target, action[5], 1, hp_ratio=action[6] if power else 0)
                self.control(owner, target, 'stun', 2 if power else 1)
        return True

    def _ftc_poppy_hammer(self, owner, targets, action):
        self.state(owner)['ftc_poppy_intercepts'] = (self.round_index, 0)
        for target in targets:
            if self.six_ftc_hit_target(owner, target, action[4], 1) and target['hp'] > 0:
                previous = target['pos']
                self._check_move(target, False, 800, forced=True)
                if target['pos'] == previous:
                    continue
                for near in self.six_ftc_area(owner, self._skill_area_radius(250), target, excluded=(target,)):
                    self.six_ftc_hit_target(owner, near, 0, 1, hp_ratio=action[5])
        return True

    def six_ftc_intercept(self, mover, lane):
        if mover['hp'] <= 0 or not self.hero(mover):
            return False
        for owner in self.six_ftc_opponents(mover):
            passive = self.six_ftc_passive(owner, 'poppy')
            if not passive or owner.get('battle_form') == 'spec1' or owner['line'] != lane:
                continue
            state = self.state(owner)
            round_index, used = state.get('ftc_poppy_intercepts', (-1, 0))
            if round_index != self.round_index:
                used = 0
            if used >= 2:
                continue
            state['ftc_poppy_intercepts'] = (self.round_index, used + 1)
            with self.context(owner, 'response', skill=owner['skillB']):
                self.six_ftc_hit_target(owner, mover, passive[7], 1, hp_ratio=passive[6])
                self.control(owner, mover, 'stun', 1)
                self.control(owner, mover, 'weak', 2, percent_debuff(passive[8]))
            self._event('poppy_intercept', owner, mover)
            return True
        return False

    def six_ftc_owner_turn(self, owner):
        state = self.state(owner)
        if passive := self.six_ftc_passive(owner, 'zac'):
            with self.context(owner, 'passive', skill=owner['skillB']):
                mucus = state.pop('ftc_zac_mucus', 0)
                self.six_next_heal(owner, owner['hp_max'] * passive[4] * mucus)
                if owner.get('battle_form') == 'spec2':
                    for _ in range(mucus):
                        ally = self.ranged_low([u for u in self.ranged_allies(owner) if u is not owner and self.hero(u)])
                        if ally: self.ranged_heal(owner, ally, owner['hp_max'] * .12)
                if state.pop('ftc_zac_clump', False):
                    owner['hp'] = max(owner['hp'], _to_int(owner['hp_max'] * passive[7]))
                    self._remove_all_debuff(owner)
                    for target in self.six_ftc_area(owner, self._skill_area_radius(250)):
                        self._check_move(target, False, 200, forced=True)
                    self._event('zac_reformed', owner)
                    return True
        if pending := state.pop('ftc_nunu_pending', None):
            if owner['hp'] > 0 and not self._buff(owner, 'camille_wild'):
                ratio, bonus, damage, effect = pending
                stacks = state.get('ftc_nunu_sated', 0)
                with self.context(owner, 'active', damage=damage, effect=effect):
                    for target in self.six_ftc_area(owner, self._skill_area_radius(350)):
                        if self.six_ftc_hit_target(owner, target, ratio * (1 + stacks * bonus), 2) and stacks >= 3:
                            self.control(owner, target, 'stun', 1)
        if state['serial'] % 2 == 0 and (passive := self.six_ftc_passive(owner, 'poppy')):
            foes = self.six_star_lane(owner, front=True)
            with self.context(owner, 'passive', skill=owner['skillB']):
                if foes:
                    self.six_ftc_hit_target(owner, foes[0], passive[4], 1)
                if owner['hp'] > 0:
                    self._add_buff(owner, 'shield', 2, owner['hp_max'] * passive[5], source=owner)
        return False
