"""Battle behavior for the second batch of six-star fighter and tank reworks."""

from form_group_c import form_c
from battle_engine import _to_int
from six_star_followup_battle_105 import percent_debuff


class SixStarFtbBattle:
    @staticmethod
    def six_ftb_passive(unit, name):
        actions = ((unit or {}).get('skillB') or {}).get('skills') or []
        return actions[0] if actions and actions[0][:2] == ['manual_ability', f'six_ftb_{name}_p'] else None

    def six_ftb_radius(self, owner, center, radius, maximum=-1, excluded=()):
        return self.candidates(owner, 3 - self._team_number(owner), center['line'],
                               center['pos'], radius, maximum, excluded=excluded)

    def six_ftb_lane_allies(self, owner):
        roster = self.a if self._team_number(owner) == 1 else self.b
        return [unit for unit in roster if unit['hp'] > 0 and unit['line'] == owner['line']]

    def six_ftb_heal(self, owner, target, amount):
        if owner['hp'] > 0 and target['hp'] > 0 and amount > 0:
            self._injured(target, _to_int(amount), 4, source=owner, fixed_recovery=True)

    def six_ftb_battle_start(self):
        for unit in self.a + self.b:
            self.six_ftb_ensure_opening(unit)

    def six_ftb_armor(self, unit, sejuani, malphite, *, before_buff_tick=False):
        state = self.state(unit)
        with self.context(unit, 'passive'):
            if sejuani:
                self._remove_buff(unit, 'weak')
                duration = 1 if before_buff_tick else 2
                state['ftb_ice_armor'] = dict(until=state['serial'] + duration, debuff=False)
                self._add_buff(unit, 'steel', 2, sejuani[4], source=unit)
            elif malphite:
                self._add_buff(unit, 'shield', 2, unit['hp_max'] * malphite[4], source=unit)

    def six_ftb_ensure_opening(self, unit):
        if unit is None or unit.get('hp', 0) <= 0 or self._buff(unit, 'camille_wild'):
            return
        sejuani = self.six_ftb_passive(unit, 'sejuani')
        malphite = self.six_ftb_passive(unit, 'malphite')
        if not (sejuani or malphite):
            return
        state = self.state(unit)
        if not state.get('ftb_init'):
            state['ftb_init'] = True
            state['ftb_next_armor'] = state['serial'] + 4
            self.six_ftb_armor(unit, sejuani, malphite)

    def six_ftb_status(self, unit, name):
        state = self.state(unit)
        entry = state.get(name)
        return entry if entry and entry['until'] >= state['serial'] else None

    def six_ftb_immune(self, unit, kind):
        if unit is None or kind != 'weak' or self._buff(unit, 'camille_wild'):
            return False
        self.six_ftb_ensure_opening(unit)
        return bool(self.six_ftb_status(unit, 'ftb_ice_armor'))

    def six_ftb_defense_ph(self, unit, value):
        if unit is None or unit.get('hp', 0) <= 0 or self._buff(unit, 'camille_wild'):
            return value
        self.six_ftb_ensure_opening(unit)
        passive = self.six_ftb_passive(unit, 'malphite')
        if passive and self._buff_value(unit, 'shield') > 0:
            return max(0, _to_int(value * (1 + passive[5])))
        return value

    def six_ftb_crit_damage_taken(self, target, dealt, critical):
        if critical <= 1 or target is None or target.get('hp', 0) <= 0 or self._buff(target, 'camille_wild'):
            return dealt
        self.six_ftb_ensure_opening(target)
        passive = self.six_ftb_passive(target, 'malphite')
        if passive and self._buff_value(target, 'shield') > 0:
            return _to_int(dealt * max(0.0, 1.0 - passive[6]))
        return dealt

    def six_ftb_add_status(self, target, name, value):
        if target['hp'] <= 0 or self._status_immune(target):
            return False
        if self._buff(target, 'purify'):
            self._remove_buff(target, 'purify', consume=True)
            return False
        state = self.state(target)
        previous = self.six_ftb_status(target, name)
        value = max(value, previous['value']) if previous else value
        state[name] = dict(until=state['serial'] + 2, value=value, debuff=True)
        return True

    def six_ftb_hit(self, unit, value):
        effect = self.six_ftb_status(unit, 'ftb_hit_down')
        return max(0, value - _to_int(effect['value'])) if effect else value

    def six_ftb_flee(self, unit, value):
        effect = self.six_ftb_status(unit, 'ftb_flee_down')
        return max(0, value - _to_int(effect['value'])) if effect else value

    def six_ftb_add_frost(self, owner, target, stacks):
        if owner['hp'] <= 0 or target['hp'] <= 0 or self._buff(owner, 'camille_wild'):
            return
        state = self.state(target)
        team = self._team_number(owner)
        key = ('ftb_frost', team)
        ready_key = ('ftb_frost_ready', team)
        frost = state.setdefault(key, dict(stacks=0, debuff=True))
        frost['stacks'] = min(4, frost['stacks'] + stacks)
        if frost['stacks'] == 4 and self.round_index >= state.get(ready_key, 0):
            frost['stacks'] = 0
            state[ready_key] = self.round_index + 3
            with self.context(owner, 'passive'):
                self.control(owner, target, 'stun', 2 if form_c(owner)==2 else 1)

    def six_ftb_alistar_roar(self, owner, passive):
        state = self.state(owner)
        if state.get('ftb_roar_round') != self.round_index:
            state.update(ftb_roar_round=self.round_index, ftb_roar_count=0)
        if state['ftb_roar_count'] < 2:
            state['ftb_roar_count'] += 1
            amount = owner['hp_max'] * passive[4] + self._ap_with_talent(owner) * passive[5]
            with self.context(owner, 'passive'):
                for ally in self.six_ftb_lane_allies(owner):
                    self.six_ftb_heal(owner, ally, amount)

    def six_ftb_turn_start_passive(self, owner, *, mark_opening=False):
        passive = self.six_ftb_passive(owner, 'alistar')
        if not passive or owner['hp'] <= 0 or self._buff(owner, 'camille_wild'):
            return False
        state = self.state(owner)
        serial = state['serial']
        if serial < state.get('ftb_alistar_cleanse_ready', 0):
            return False
        if not (self._buff(owner, 'stun') or self._buff(owner, 'silence')):
            return False
        self._remove_buff(owner, 'stun')
        self._remove_buff(owner, 'silence')
        state['ftb_alistar_cleanse_ready'] = serial + 3
        self.six_ftb_alistar_roar(owner, passive)
        return True

    def six_ftb_owner_turn(self, owner):
        self.six_ftb_ensure_opening(owner)
        state = self.state(owner)
        next_armor = state.get('ftb_next_armor')
        if next_armor is None or state['serial'] < next_armor:
            return
        state['ftb_next_armor'] = state['serial'] + 3
        self.six_ftb_armor(owner, self.six_ftb_passive(owner, 'sejuani'),
                           self.six_ftb_passive(owner, 'malphite'), before_buff_tick=True)

    def six_ftb_execute(self, owner, kind, skill):
        action = skill['skills'][0]
        reach = abs(skill['pl'][2])
        self.six_ftb_ensure_opening(owner)
        methods = {
            'six_ftb_sejuani_n': self.six_ftb_sejuani_normal,
            'six_ftb_sejuani_c': self.six_ftb_sejuani_captain,
            'six_ftb_amumu_n': self.six_ftb_amumu_normal,
            'six_ftb_amumu_c': self.six_ftb_amumu_captain,
            'six_ftb_malphite_n': self.six_ftb_malphite_normal,
            'six_ftb_malphite_c': self.six_ftb_malphite_captain,
            'six_ftb_alistar_n': self.six_ftb_alistar_normal,
            'six_ftb_alistar_c': self.six_ftb_alistar_captain,
            'six_ftb_gragas_n': self.six_ftb_gragas_normal,
            'six_ftb_gragas_c': self.six_ftb_gragas_captain,
        }
        method = methods.get(kind)
        return method(owner, reach, action) if method else False

    def six_ftb_charge_target(self, owner, reach):
        targets = self.six_star_lane(owner, reach, front=True)
        return targets[0] if targets and self.dash(owner, targets[0]) else None

    def six_ftb_magic_hit(self, owner, target, ratio, *, bonus=0, raw=None, defense_base=None):
        if owner['hp'] <= 0 or target['hp'] <= 0:
            return False
        self._native_damage(owner, target, ratio, 2, raw_override=raw, defense_base=defense_base,
                            no_crit_raw=bonus)
        return self._ability_last_hit

    def six_ftb_sejuani_normal(self, owner, reach, action):
        primary = self.six_ftb_charge_target(owner, reach)
        if not primary:
            return False
        passive = self.six_ftb_passive(owner, 'sejuani')
        targets = [primary, *self.six_ftb_radius(owner, primary, 300, 4 if form_c(owner)==1 else 2, (primary,))]
        for target in targets:
            if self.six_ftb_magic_hit(owner, target, action[4], bonus=owner['hp_max'] * action[5]) and passive:
                if form_c(owner)==2:
                    self.control(owner, target, 'sunder', 2, percent_debuff(.65))
                else:
                    self.six_ftb_add_frost(owner, target, int(action[6]))
        if owner['hp'] > 0:
            self._add_buff(owner, 'shield', 2, owner['hp_max'] * action[7], source=owner)
        return True

    def six_ftb_sejuani_captain(self, owner, reach, action):
        targets = self.six_star_lane(owner, reach, front=True)[:3]
        attack = self._get_damage(owner)
        for target in targets:
            shatter = min(target['hp_max'] * action[5], attack * action[6]) if self._buff(target, 'stun') else 0
            if self.six_ftb_magic_hit(owner, target, action[4], bonus=shatter):
                self.control(owner, target, 'stun', 1)
        return bool(targets)

    def six_ftb_amumu_normal(self, owner, reach, action):
        if form_c(owner)!=2 and not self.six_ftb_charge_target(owner, reach):
            return False
        passive = self.six_ftb_passive(owner, 'amumu')
        hits = 0
        targets = self.six_star_lane(owner, 250 if form_c(owner) == 2 else 300)
        if not targets:
            return False
        for target in targets:
            if self.six_ftb_magic_hit(owner, target, action[4]):
                hits += 1
                if action[5]: self.control(owner, target, 'weak', 2, percent_debuff(action[5]))
                if passive:
                    self.six_ftb_add_status(target, 'ftb_despair', passive[4])
        self.six_ftb_heal(owner, owner, owner['hp_max'] * action[6] * hits)
        return True

    def six_ftb_amumu_captain(self, owner, reach, action):
        targets = self.six_star_lane(owner, reach)
        passive = self.six_ftb_passive(owner, 'amumu')
        for target in targets:
            bonus = owner['hp_max'] * action[5] if self.six_ftb_status(target, 'ftb_despair') else 0
            if self.six_ftb_magic_hit(owner, target, action[4], bonus=bonus):
                self.control(owner, target, 'stun', 1)
                self.control(owner, target, 'curse', 1)
                if passive:
                    self.six_ftb_add_status(target, 'ftb_despair', passive[4])
        return bool(targets)

    def six_ftb_malphite_normal(self, owner, reach, action):
        targets = self._skill_targets(owner, self.opponents(owner), [0, 0, reach, 0, 0, 1])
        if not targets:
            return False
        target = targets[0]
        armor = self._get_de_ph(owner)
        raw = self._get_damage(owner) * action[4] + armor * action[5]
        if self.six_ftb_magic_hit(owner, target, action[4], raw=raw, defense_base=owner['ap'] + armor):
            if form_c(owner)!=1: self.control(owner, target, 'weak', 2, percent_debuff(action[6]))
            if form_c(owner)!=1: self.six_ftb_add_status(target, 'ftb_flee_down', action[7])
            if owner['hp'] > 0:
                self._add_buff(owner, 'strong', 2, action[6], source=owner)
                self._add_buff(owner, 'hitup', 2, action[7], source=owner)
        return True

    def six_ftb_malphite_captain(self, owner, reach, action):
        if not self.six_ftb_charge_target(owner, reach):
            return False
        shield = self._buff_value(owner, 'shield')
        raw = self._get_damage(owner) * action[4] + shield * action[5]
        for target in self.six_star_lane(owner, 450, forward=True)[:3]:
            if self.six_ftb_magic_hit(owner, target, action[4], raw=raw, defense_base=owner['ap'] + shield):
                self.control(owner, target, 'stun', 2)
                self.control(owner, target, 'sunder', 2, percent_debuff(action[6]))
        return True

    def six_ftb_alistar_normal(self, owner, reach, action):
        if owner.get('battle_form') == 'spec2':
            self._add_buff(owner, 'taunt', 2, source=owner)
            self._add_buff(owner, 'steel', 2, action[6], source=owner)
            return True
        if owner.get('battle_form') == 'spec1':
            foes = self.six_star_lane(owner, reach, front=True)
            if not foes:
                return False
            self._check_move(foes[0], False, 800, forced=True)
            if self.six_ftb_magic_hit(owner, foes[0], action[4], bonus=owner['hp_max'] * action[5]):
                self.control(owner, foes[0], 'stun', 2)
            self._add_buff(owner, 'steel', 2, action[6], source=owner)
            return True
        primary = self.six_ftb_charge_target(owner, reach)
        if not primary:
            return False
        self._check_move(primary, False, 150, forced=True)
        targets = [primary, *self.six_ftb_radius(owner, primary, 300, 2, (primary,))]
        for target in targets:
            if self.six_ftb_magic_hit(owner, target, action[4], bonus=owner['hp_max'] * action[5]):
                self.control(owner, target, 'stun', 1)
        if owner['hp'] > 0:
            self._add_buff(owner, 'taunt', 2, source=owner)
            self._add_buff(owner, 'steel', 2, action[6], source=owner)
        return True

    def six_ftb_alistar_captain(self, owner, reach, action):
        self.add_purify_charges(owner, 2)
        self._add_buff(owner, 'strong', 2, action[5], source=owner)
        state = self.state(owner)
        state['ftb_alistar_will'] = dict(until=state['serial'] + 2, reduction=action[4],
                                         trample=action[6], debuff=False)
        return True

    def six_ftb_gragas_normal(self, owner, reach, action):
        if owner.get('battle_form') == 'spec2':
            foes = self.ranged_foes(owner, radius=reach)
            if not foes:
                return False
            self._check_move(foes[0], False, 600, forced=True)
            for target in self.ranged_foes(owner, foes[0], 400):
                if self.six_ftb_magic_hit(owner, target, action[4]):
                    self.ranged_status(owner, target, 'weak', 2, .5)
            return True
        primary = self.six_ftb_charge_target(owner, reach)
        if not primary:
            return False
        targets = [primary, *self.six_ftb_radius(owner, primary, 250, 2, (primary,))]
        for target in targets:
            if self.six_ftb_magic_hit(owner, target, action[4]) and target['hp'] > 0:
                if owner.get('battle_form') == 'spec1':
                    self.ranged_status(owner, target, 'weak', 2, action[5])
                    continue
                start = target['pos']
                self._check_move(target, False, 150, forced=True)
                if target is primary and target['pos'] != start:
                    edge = self._LINE_POS if self._team_number(target) == 1 else 0
                    direction = 1 if edge else -1
                    if target['pos'] == edge or any(
                            (other['pos'] - start) * direction >= 0
                            for other in self.six_ftb_radius(owner, target, 200, excluded=(target,))):
                        self.control(owner, target, 'stun', 1)
                self.control(owner, target, 'weak', 2, percent_debuff(action[5]))
        return True

    def six_ftb_gragas_captain(self, owner, reach, action):
        anchors = self.candidates(owner, 3 - self._team_number(owner), owner['line'],
                                  owner['pos'], reach, 2, order='farthest')
        if not anchors:
            return False
        for target in anchors:
            self._check_move(target, True, 350, forced=True)
        targets = list(anchors)
        for anchor in anchors:
            targets.extend(self.six_ftb_radius(owner, anchor, 250, excluded=targets))
        hits = 0
        for target in targets:
            if self.six_ftb_magic_hit(owner, target, action[4]):
                hits += 1
                self.control(owner, target, 'sunder', 2, percent_debuff(action[5]))
                self.six_ftb_add_status(target, 'ftb_hit_down', action[6])
        if hits >= 2 and owner['hp'] > 0:
            self._tick_slot_cd(owner, '_skill_cd')
        return True

    def six_ftb_finished(self, owner, slot):
        if owner['hp'] <= 0 or slot not in ('skill', 'leader_skill') or self._buff(owner, 'camille_wild'):
            return
        passive = self.six_ftb_passive(owner, 'gragas')
        if passive:
            state = self.state(owner)
            with self.context(owner, 'passive'):
                self.six_ftb_heal(owner, owner, owner['hp_max'] * passive[4])
            state['ftb_gragas_guard'] = dict(until=state['serial'] + 1, reduction=passive[5], debuff=False)
            state['ftb_gragas_brew'] = dict(ratio=passive[6], debuff=False)

    def six_ftb_basic_bonus(self, owner, target, ctx):
        if not ctx or ctx['kind'] != 'basic' or self._buff(owner, 'camille_wild'):
            return 0
        brew = self.state(owner).pop('ftb_gragas_brew', None)
        if brew:
            return min(owner['hp_max']*.6, target['hp'] * brew['ratio']) if owner.get('battle_form') == 'spec1' else target['hp'] * brew['ratio']
        will = self.six_ftb_status(owner, 'ftb_alistar_will')
        if will and any(target is unit for unit in self.six_star_lane(owner, 300, forward=True)):
            return owner['hp_max'] * will['trample']
        return 0

    def six_ftb_incoming(self, target, amount, damage_type, source=None, dot_kind=None):
        if amount <= 0 or damage_type in (0, 4, 5):
            return amount
        self.six_ftb_ensure_opening(target)
        if damage_type == 2 and (despair := self.six_ftb_status(target, 'ftb_despair')):
            amount = _to_int(round(amount * (1 + despair['value']), 8))
        if (damage_type in (1, 2, 3) and not dot_kind and not self._buff(target, 'camille_wild')
                and getattr(self, '_equip_origin', None) != 'relic_reflect'):
            protection = (self.six_ftb_status(target, 'ftb_alistar_will')
                          or self.six_ftb_status(target, 'ftb_gragas_guard'))
            if protection:
                amount = _to_int(round(amount * (1 - protection['reduction']), 8))
        return amount

    def six_ftb_after_damage(self, source, target, kind, lost, taken, dot_kind, ctx, *, derived=False):
        if (source is None or self._team_number(source) == self._team_number(target)
                or kind not in (1, 2, 3) or dot_kind or derived
                or getattr(self, '_equip_origin', None) == 'relic_reflect'):
            return
        if taken > 0 and target['hp'] > 0 and not self._buff(target, 'camille_wild'):
            self.six_ftb_received_attack(target)
        if (not ctx or ctx['kind'] != 'basic' or source['hp'] <= 0
                or self._buff(source, 'camille_wild')):
            return
        seen = ctx.setdefault('ftb_frost_targets', set())
        if target['hp'] > 0 and id(target) not in seen and source['line'] == target['line']:
            seen.add(id(target))
            for ally in self.six_ftb_lane_allies(source):
                if self.six_ftb_passive(ally, 'sejuani') and not self._buff(ally, 'camille_wild'):
                    if form_c(ally)==1 and ally is not source: continue
                    self.six_ftb_add_frost(ally, target, 2 if form_c(ally) else 1)
                    break
        will = self.six_ftb_status(source, 'ftb_alistar_will')
        if will and not ctx.get('ftb_trample_proc'):
            ctx['ftb_trample_proc'] = True
            with self.context(source, 'passive'):
                for enemy in self.six_star_lane(source, 300, forward=True):
                    if enemy is not target and source['hp'] > 0:
                        self._native_damage(source, enemy, 1, 2,
                                            raw_override=source['hp_max'] * will['trample'], no_crit=True)

    def six_ftb_received_attack(self, target):
        state = self.state(target)
        if self.six_ftb_passive(target, 'amumu'):
            if state.get('ftb_amumu_cd_round') != self.round_index:
                state.update(ftb_amumu_cd_round=self.round_index, ftb_amumu_cd_count=0)
            if state['ftb_amumu_cd_count'] < 2:
                state['ftb_amumu_cd_count'] += 1
                self._tick_slot_cd(target, '_skill_cd')
        if passive := self.six_ftb_passive(target, 'alistar'):
            state['ftb_alistar_hits'] = (state.get('ftb_alistar_hits', 0) + 1) % (2 if target.get('battle_form') == 'spec2' else 3)
            if state['ftb_alistar_hits'] == 0:
                self.six_ftb_alistar_roar(target, passive)
