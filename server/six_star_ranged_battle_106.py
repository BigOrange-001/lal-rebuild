"""State and skill resolution for the seventeen six-star reworks."""
from form_group_c import form_c
from skill_effects import passive_effect

from combat_math import level_stats
from new_skin_bonds_104 import mechanic_value
from six_star_master_battle_106 import MasterRangedKits
from six_star_followup_battle_105 import percent_debuff
from learn_forms import LearnedForms
from link_forms import LinkForms


NORMAL_CD = '_skill_cd'
CAPTAIN_CD = '_skill_cd_leader'


class SixStarRangedBattle(LinkForms, LearnedForms, MasterRangedKits):
    def ranged_kind(self, unit):
        actions = (unit.get('skillB') or {}).get('skills') or []
        if actions and actions[0][0] == 'manual_ability':
            key = actions[0][1]
            if key.startswith('six_ranged_'):
                return key.removeprefix('six_ranged_').removesuffix('_p')
        return None

    def ranged_roster(self, unit):
        return self.a if self._team_number(unit) == 1 else self.b

    def ranged_allies(self, owner, *, exclude=False):
        return [u for u in self.ranged_roster(owner)
                if u['hp'] > 0 and u['line'] == owner['line'] and self.hero(u)
                and (not exclude or u is not owner)]

    def ranged_low(self, units):
        return min(units, key=lambda u: u['hp'] / u['hp_max'], default=None)

    def ranged_high(self, units):
        return max(units, key=self._get_damage, default=None)

    def ranged_foes(self, owner, center=None, radius=3000, maximum=-1, *, forward=False):
        center = center or owner
        return self.candidates(owner, 3-self._team_number(owner), center['line'], center['pos'],
                               radius, maximum, order='nearest', forward=forward)

    def ranged_cd(self, unit, field, reduction=None):
        pending = self.state(unit).get('ranged_pending_cd')
        if pending is not None and pending['field'] == field:
            pending['value'] = -1 if reduction is None else max(-1, pending['value']-reduction)
        if reduction is None:
            unit[field] = -1
        else:
            unit[field] = max(-1, unit.get(field, -1) - reduction)

    def ranged_limit(self, unit, name, limit):
        state = self.state(unit)
        round_index, used = state.get(name, (-1, 0))
        if round_index != self.round_index:
            used = 0
        if used >= limit:
            return False
        state[name] = (self.round_index, used + 1)
        return True

    def ranged_state(self, unit, key, rounds, *, debuff=False, **data):
        if debuff:
            if key in ('ranged_polymorph', 'ranged_blind', 'skin_rework_blind', 'ranged_disarm') and self._vow_knights:
                unit = self.garen_control_target(unit, (self._context() or {}).get('owner'))
                if unit is None:return False
            if unit['hp'] <= 0 or self._status_immune(unit):
                return False
            if key == 'ranged_polymorph':
                import corporate_mundo_battle as mundo
                if mundo.intercept_control(self, unit, key):
                    return False
            if self._ranged_spend_purify(unit):
                return False
        state = self.state(unit)
        state[key] = dict(until=state['serial'] + rounds, debuff=debuff, **data)
        if key == 'ranged_polymorph':
            self._status_received(unit, key)
        return True

    def _ranged_spend_purify(self, unit):
        if not self._buff(unit, 'purify'):
            return False
        self._remove_buff(unit, 'purify', consume=True)
        return True

    def ranged_hit(self, owner, target, ratio, kind=2, *, bonus=0, raw=None, defense=None,
                   sure=False, critical=False, penetration=0):
        if target is None or target['hp'] <= 0 or owner['hp'] <= 0:
            return False
        ctx = self._context(owner)
        before = {key: ctx.get(key) for key in ('ranged_sure', 'six_force_crit', 'ranged_pen')}
        ctx['ranged_sure'] = sure
        ctx['six_force_crit'] = critical
        ctx['ranged_pen'] = (kind, penetration)
        try:
            self._native_damage(owner, target, ratio, kind, raw_override=raw,
                                defense_base=defense, no_crit=raw is not None,
                                no_crit_raw=bonus)
            return self._ability_last_hit
        finally:
            ctx.update(before)

    def ranged_heal(self, owner, target, amount, *, lifesteal=False):
        if target is None or target['hp'] <= 0 or amount <= 0:
            return 0
        receipt = {}
        self._injured(target, amount, 4, source=owner, receipt=receipt, fixed_recovery=lifesteal)
        return receipt.get('healing_overflow', 0)

    def ranged_shield(self, owner, target, value):
        if target['hp'] > 0:
            self._add_buff(target, 'shield', 2, value, source=owner)

    def ranged_status(self, owner, target, kind, duration, value=0):
        if target['hp'] > 0:
            self.control(owner, target, kind, duration, percent_debuff(value) if value else 0)

    def ranged_dot(self, owner, target, key, kind, ratio, duration):
        if target['hp'] > 0:
            self._add_manual_skill_dot(target, (owner['_owner_token'], key), kind,
                                       self._get_damage(owner) * ratio, 0, duration, owner, 2, False)

    def ranged_push(self, target, distance, *, forward=False):
        before = target['pos']
        self._check_move(target, forward, distance, forced=True)
        return target['pos'] != before

    def ranged_pull(self, target, position, distance):
        direction = -1 if self._team_number(target) == 1 else 1
        delta = position - target['pos']
        if delta:
            self.ranged_push(target, min(distance, abs(delta)), forward=delta * direction > 0)

    def ranged_link(self, owner, mode, *, refresh=False):
        if mode == 'taric' and owner.get('battle_form') == 'spec2':
            return self.twin_link107(owner)
        state = self.state(owner)
        target = state.get('ranged_link')
        if refresh or not target or target['hp'] <= 0 or target['line'] != owner['line']:
            allies = self.ranged_allies(owner, exclude=True)
            if mode == 'orianna' or mode == 'lulu' and owner.get('battle_form') == 'spec2':
                target = min(allies, key=lambda u: u['pos'] * (1 if self._team_number(u) == 1 else -1),
                             default=owner)
            else:
                target = self.ranged_high(allies) or owner
            state['ranged_link'] = target
        return target

    def ranged_opening(self):
        for owner in self.a + self.b:
            kind = self.ranged_kind(owner)
            state = self.state(owner)
            if kind == 'vladimir':
                health = owner['hp_max']
                # Snapshot both inputs so neither conversion feeds the other.
                row = self._avatar_definition(owner)
                base = level_stats(row, owner.get('lv', 1), enforce_cap=False)['attack'] if row else owner['ap']
                attack_bonus = max(0, owner['ap']-base)
                owner['hp_max'] += int(1.8 * attack_bonus)
                owner['hp'] += owner['hp_max'] - health
                state['ranged_ap'] = int(.05 * health)
            elif kind == 'teemo':
                state['ranged_mushrooms'] = {owner['line']: 1}
            elif kind == 'twistedfate':
                self.ranged_dice(owner)
        for owner in self.a + self.b:
            if (kind := self.ranged_kind(owner)) in ('lulu', 'taric', 'orianna'):
                self.ranged_link(owner, kind)
        for owner in tuple(self.a+self.b):
            self.master_opening(owner, self.ranged_kind(owner))

    def _use_skill_slot(self, attacker, enemies, slot, cd_key):
        skill = attacker.get(slot)
        actions = (skill or {}).get('skills') or []
        routed = slot in ('skill', 'leader_skill') and any(
            action[0] == 'manual_ability' and action[1].startswith('six_ranged_') for action in actions)
        if not routed or not skill or not skill.get('pl'):
            return super()._use_skill_slot(attacker, enemies, slot, cd_key)
        state = self.state(attacker)
        previous = state.get('ranged_pending_cd')
        cooldown = skill['pl'][1]
        pending = {'field': cd_key, 'value': cooldown}
        state['ranged_pending_cd'] = pending
        try:
            result = super()._use_skill_slot(attacker, enemies, slot, cd_key)
            if result and pending['value'] != cooldown:
                attacker[cd_key] = pending['value']
            return result
        finally:
            if previous is None:
                state.pop('ranged_pending_cd', None)
            else:
                state['ranged_pending_cd'] = previous

    def ranged_execute(self, owner, kind, skill):
        key = kind.removeprefix('six_ranged_')
        name, slot = key.rsplit('_', 1)
        if slot == 'p':
            return False
        resolve = getattr(self, f'_ranged_{name}', None)
        return bool(resolve and resolve(owner, slot == 'c', skill['skills'][0][4:]))

    def _ranged_fizz(self, owner, captain, values):
        lane = self.six_star_lane(owner, front=True)
        if not lane:
            return False
        if captain:
            target = self.ranged_high(u for u in lane if self.hero(u)) or lane[0]
            if self.ranged_hit(owner, target, values[0]):
                for enemy in self.ranged_foes(owner, target, 300):
                    if enemy is not target:
                        self.ranged_pull(enemy, target['pos'], 150)
                entry = dict(owner=owner, ratio=values[1], hp_ratio=values[2])
                if target['hp'] <= 0:
                    self.ranged_detonate(target, 'fizz', entry)
                else:
                    self.ranged_delay(target, 'fizz', 1, entry)
        else:
            if not self.dash(owner, lane[0]):
                return False
            target = self.ranged_low(self.ranged_foes(owner, radius=450))
            self.ranged_hit(owner, target, values[0])
            if owner.get('battle_form')=='spec1': return True
            self._check_move(owner,False,450 if owner.get('battle_form')=='spec2' else 250)
            self._cancel_earliest_debuff(owner)
            self._add_buff(owner, 'fleeup', 1, 6500)
        return True

    def _ranged_orianna(self, owner, captain, values):
        host = self.ranged_link(owner, 'orianna', refresh=not captain)
        state = self.state(owner)
        if not captain:
            attack_shield, defense, ratio = values
            state['ranged_ball_shield'] = attack_shield
            state['ranged_ball_defense'] = defense
            if owner.get('battle_form') == 'spec2':
                self._add_buff(host, 'toughup', 2, 20000, source=owner)
        else:
            ratio = values[0]
            normal = ((owner.get('skill') or {}).get('skills') or [[]])[0]
            fallback = normal[4] if normal[:2] == ['manual_ability', 'six_ranged_orianna_n'] else .6
            attack_shield = state.get('ranged_ball_shield', fallback)
            self._add_buff(host, 'toughup', 2, 20000, source=owner)
        self.ranged_shield(owner, host, self._get_damage(owner)*attack_shield)
        for target in self.ranged_foes(owner, host, 400 if captain else 320, 4 if captain else 3):
            if self.ranged_hit(owner, target, ratio):
                if captain:
                    self.ranged_status(owner, target, 'stun', 1)
                    self.ranged_status(owner, target, 'sunder', 2, .30)
                else:
                    self.ranged_status(owner, target, 'weak', 2, .25)
        return True

    def _ranged_fiddlesticks(self, owner, captain, values):
        if captain:
            front = next(iter(self.six_star_lane(owner, front=True)), None)
            if front is None or not self.dash(owner, front):
                return False
            targets = self.ranged_foes(owner, radius=400)
            for target in targets:
                self._remove_buff(target, 'purify', consume=True)
                self.ranged_status(owner, target, 'silence', 1)
            ctx = self._context(owner)
            before = ctx.get('hp_damage', 0)
            for _ in range(5):
                for target in targets:
                    self.ranged_hit(owner, target, values[0]/5)
            overflow = self.ranged_heal(owner, owner, values[1]*(ctx.get('hp_damage', 0)-before), lifesteal=True)
            self.ranged_shield(owner, owner, overflow*.70)
        else:
            targets = self.candidates(owner, 3-self._team_number(owner), owner['line'],
                                      owner['pos'], 750 if form_c(owner) == 2 else 550,
                                      1 if form_c(owner) == 1 else 5 if form_c(owner) == 2 else 3,
                                      hero=form_c(owner)==1, order='ratio' if form_c(owner)==1 else 'nearest',
                                      forward=form_c(owner)!=2)
            if not targets:
                return False
            for target in targets:
                low = form_c(owner) != 2 and target['hp'] < .5*target['hp_max']
                ctx = self._context(owner)
                before = ctx.get('hp_damage', 0)
                if self.ranged_hit(owner, target, values[0], bonus=(target['hp_max']-target['hp'])*values[2] if low else 0):
                    self.ranged_heal(owner, owner, values[1]*(ctx.get('hp_damage', 0)-before), lifesteal=True)
                    if low:
                        self.ranged_status(owner, target, 'silence', 1)
        return True

    def _ranged_anivia(self, owner, captain, values):
        lane = self.six_star_lane(owner, front=True)
        if not lane:
            return False
        target = lane[0]
        if captain:
            self.ranged_push(target, 200)
            targets = self.candidates(owner, 3-self._team_number(owner), owner['line'],
                                      owner['pos'], 450, 4, forward=True)
            ratio = values[0] * (1+.20*sum(bool(self._buff(u, 'stun')) for u in targets))
            for enemy in targets:
                if self.ranged_hit(owner, enemy, ratio):
                    self.ranged_status(owner, enemy, 'sunder', 2, .30)
                    self.ranged_status(owner, enemy, 'weak', 2, .30)
        else:
            wide = owner.get('battle_form') == 'spec2'
            for enemy in self.ranged_foes(owner, target, 450 if wide else 250, -1 if wide else 3):
                if self.ranged_hit(owner, enemy, values[0]) and (wide or enemy is target):
                    self.ranged_status(owner, enemy, 'stun', 1)
            self.ranged_hit(owner, target, values[1]*(2 if not wide and self._buff(target, 'stun') else 1))
        return True

    def _ranged_twistedfate(self, owner, captain, values):
        lane = self.ranged_foes(owner)
        if captain and form_c(owner) == 2:
            return self.learn_draw(owner, values)
        if captain:
            for ally in self.ranged_roster(owner):
                if ally['hp'] > 0:
                    self._add_buff(ally, 'hitup', 2, 4000)
            target = None
            if self.ranged_allies(owner, exclude=True):
                target = self.ranged_low(u for u in self.opponents(owner)
                                         if u['line'] != owner['line'] and self.hero(u))
            if target is not None and not self._reline(owner, target['line'], owner['pos']):
                return True
            target = target or self.ranged_low(u for u in lane if self.hero(u)) or next(iter(lane), None)
            if self.ranged_hit(owner, target, values[0]):
                self.ranged_status(owner, target, 'stun', 1)
            if target:
                for enemy in self.ranged_foes(owner, target, 300):
                    if enemy is not target and self.ranged_hit(owner, enemy, values[1]):
                        self.ranged_status(owner, enemy, 'sunder', 2, .30)
        elif lane:
            state = self.state(owner)
            card = state.get('ranged_card', int(form_c(owner) == 1))
            state['ranged_card'] = (card+1) % 3
            target = lane[0]
            for enemy in self.ranged_foes(owner, target, 300) if card == 1 else [target]:
                if self.ranged_hit(owner, enemy, values[card]):
                    if card == 0:
                        self.ranged_status(owner, enemy, 'stun', 1)
                    elif card == 1:
                        self.ranged_status(owner, enemy, 'sunder', 2, .30)
            if card == 2:
                if form_c(owner) == 2:
                    for ally in self.ranged_allies(owner):
                        self.ranged_cd(ally, NORMAL_CD, 1)
                else:
                    self.ranged_cd(owner, CAPTAIN_CD, 1)
        else:
            return False
        return True

    def _ranged_nidalee(self, owner, captain, values):
        state = self.state(owner)
        if captain:
            ally = self.ranged_low(self.ranged_allies(owner, exclude=True))
            for target in [owner] + ([ally] if ally else []):
                self.ranged_heal(owner, target, self._get_damage(owner)*values[0] + owner['hp_max']*values[1])
                self._add_buff(target, 'strong', 2, .28)
                self._add_buff(target, 'critup', 2, 3500)
            self.ranged_cd(owner, NORMAL_CD)
            state['ranged_full_spear'] = True
            return True
        lane = self.six_star_lane(owner, front=True)
        if not lane:
            return False
        if state.get('ranged_cougar'):
            if not self.dash(owner, lane[0]):
                return False
            nearby = self.ranged_foes(owner, radius=350)
            target = next((u for u in nearby if self.marked(owner, u, 'ranged_hunt')), lane[0])
            hunted = self.marked(owner, target, 'ranged_hunt')
            if self.ranged_hit(owner, target, values[2]*(1.4 if hunted else 1),
                               bonus=(target['hp_max']-target['hp'])*values[3] if hunted else 0):
                self.state(target).pop(('mark', 'ranged_hunt', state['index']), None)
            state['ranged_cougar'] = False
            self._cancel_earliest_debuff(owner)
            self._check_move(owner, False, 200)
        else:
            target = next(iter(self.ranged_foes(owner)), None)
            self._check_move(owner, False, 200)
            distance = abs(target['pos']-owner['pos'])
            fraction = 1 if state.pop('ranged_full_spear', False) else min(1, distance/600)
            if self.ranged_hit(owner, target, values[0]+(values[1]-values[0])*fraction):
                self.mark(owner, target, 'ranged_hunt', 2)
            state['ranged_cougar'] = True
            self.ranged_shield(owner, owner, owner['hp_max']*.18)
        return True

    def _ranged_vladimir(self, owner, captain, values):
        if owner.get('battle_form') == 'spec2':
            return self.contract_cast107(owner, captain, values)
        state = self.state(owner)
        if captain:
            targets = self.candidates(owner, 3-self._team_number(owner), owner['line'],
                                      owner['pos'], 450, 4, forward=True)
            if not targets:
                return False
            owner['hp'] = max(1, owner['hp']-int(owner['hp']*.10))
            self._remove_all_debuff(owner)
            self.ranged_state(owner, 'ranged_pool', 1, reduction=.65)
            for target in targets:
                if self._hostile_effect_lands(owner, target) and self.ranged_state(
                        target, ('ranged_plague', owner['_owner_token']), 2, debuff=True):
                    self.ranged_delay(target, 'vladimir', 2, dict(owner=owner, ratio=values[0], hp_ratio=values[1]))
            return True
        target = next(iter(self.ranged_foes(owner)), None)
        if not target:
            return False
        state['ranged_transfusions'] = state.get('ranged_transfusions', 0)+1
        red = state['ranged_transfusions'] % 2 == 0
        factor = 1.5 if red else 1
        self.ranged_hit(owner, target, values[0]*factor, penetration=.30 if red else 0)
        self.ranged_heal(owner, owner, factor*(self._get_damage(owner)*values[1]+(owner['hp_max']-owner['hp'])*values[2]))
        return True


    def _ranged_tristana(self, owner, captain, values):
        target = next(iter(self.ranged_foes(owner)), None)
        if target is None:
            return False
        key = ('ranged_firework', owner['_owner_token'])
        if captain:
            self._check_move(owner, False, 200)
            attack = self._context(owner)
            attack['ranged_no_firework'] = True
            if self.ranged_hit(owner, target, values[0], 1):
                if target['hp'] > 0:
                    self.ranged_push(target, 450)
                    for enemy in self.ranged_foes(owner, target, 250):
                        self.ranged_status(owner, enemy, 'stun', 1)
                entry = self.state(target).pop(key, None)
                if entry:
                    self.ranged_firework(target, entry, 4, 1.25)
        else:
            if owner.get('battle_form') not in ('spec1','spec2'):
                self._add_buff(owner, 'strong', 2, .35)
                self._add_buff(owner, 'critup', 2, 3000)
            if self._hostile_effect_lands(owner, target):
                self.ranged_state(target, key, 2, debuff=True, owner=owner, layers=3 if owner.get('battle_form')=='spec1' else 1, values=values)
        return True

    def _ranged_twitch(self, owner, captain, values):
        lane = self.ranged_foes(owner)
        if not lane:
            return False
        if captain:
            self._add_buff(owner, 'strong', 2, .50)
            self._add_buff(owner, 'hitup', 2, 5000)
            self.ranged_state(owner, 'ranged_spray', 2)
            for _ in range(3):
                for target in lane:
                    self.ranged_hit(owner, target, values[0], 1)
        else:
            self._context(owner)['ranged_poison_layers'] = 2
            for target in self.ranged_foes(owner, lane[0], 300):
                self.ranged_hit(owner, target, values[0], 1)
            self._context(owner)['ranged_poison_layers'] = 0
            for target in lane:
                layers = self.ranged_twitch_layers(owner, target)
                if layers and self.ranged_hit(owner, target, values[1]*layers, 1) and layers == 6:
                    self.ranged_hit(owner, target, 0, 3, raw=target['hp_max']*values[2], sure=True)
        return True

    def _ranged_lulu(self, owner, captain, values):
        if captain:
            target = self.ranged_low(self.ranged_allies(owner))
            self._remove_all_debuff(target)
            state = self.state(target)
            giant = state.setdefault('ranged_giant', dict(base=target['hp_max'], layers=0, bonus=0))
            giant['layers'] += 1
            # Add only this layer's delta. Never multiply an earlier growth or overwrite other HP effects.
            total = int(giant['base'] * giant['layers'] * values[0] + .5)
            gain = total - giant['bonus']
            giant['bonus'] = total
            target['hp_max'] += gain
            target['hp'] += gain
            self.ranged_heal(owner, target, self._get_damage(owner)*values[2])
            for enemy in self.ranged_foes(owner, target, 320):
                if self.ranged_hit(owner, enemy, 0, raw=owner['hp_max']*values[1]):
                    self.ranged_push(enemy, 250)
                    self.ranged_status(owner, enemy, 'stun', 1)
        else:
            target = self.ranged_link(owner, 'lulu', refresh=True)
            self.ranged_shield(owner, target, owner['hp_max']*values[0])
            self._add_buff(target, 'strong', 2, .30)
            base = max(0, self._get_crit(target)-self._buff_value(target, 'critup'))
            if owner.get('battle_form') == 'spec2':
                self._add_buff(target, 'steel', 2, 2, source=owner)
            elif owner.get('battle_form') != 'spec1':
                self._add_buff(target, 'critup', 2, int(base*values[1]), source=owner)
            if owner.get('battle_form') != 'spec1':
                self.ranged_state(target, 'pix_silence', 2)
        return True

    def _ranged_taric(self, owner, captain, values):
        if owner.get('battle_form') == 'spec2':
            return self.twin_cast107(owner, captain, values)
        partner = self.ranged_link(owner, 'taric')
        pair = [owner] if partner is owner else [owner, partner]
        if captain:
            for ally in self.ranged_allies(owner):
                if any(ally is unit for unit in pair):
                    self.ranged_shield(owner, ally, owner['hp_max']*values[0])
                    self._add_buff(ally, 'purify', 1, source=owner)
                self.ranged_state(ally, ('ranged_sanctuary', owner['_owner_token']), 2,
                                  reduction=.75 if any(ally is unit for unit in pair) else .375)
                self._add_buff(ally, 'bless', 2, source=owner)
        else:
            defense = self._get_de_ph(owner)+self._get_de_ma(owner)
            hits = set()
            for origin in pair:
                for enemy in self.ranged_foes(owner, origin, 450 if owner.get('battle_form')=='spec1' else 320):
                    if self.ranged_hit(owner, enemy, 0, raw=defense*values[0], defense=defense):
                        self.ranged_status(owner, enemy, 'stun', 1)
                        if id(enemy) in hits:
                            self.ranged_status(owner, enemy, 'stun', 2)
                            if owner.get('battle_form') != 'spec1':
                                self.ranged_status(owner, enemy, 'sunder', 2, .35)
                        hits.add(id(enemy))
            for ally in pair:
                self.ranged_heal(owner, ally, owner['hp_max']*values[1])
        self.state(owner)['ranged_bravado'] = 2
        return True

    def _ranged_zilean(self, owner, captain, values):
        if form_c(owner) == 2:
            return self.learn_clock(owner, captain, values)
        if captain:
            ally = self.ranged_low(self.ranged_allies(owner))
            self._remove_all_debuff(ally)
            amount = self._get_damage(owner)*values[0]+(ally['hp_max']-ally['hp'])*values[1]
            self.ranged_heal(owner, ally, amount)
            self.ranged_state(ally, 'ranged_hourglass', 3, owner=owner, amount=amount)
        else:
            target = next(iter(self.ranged_foes(owner)), None)
            if target is None:
                return False
            for enemy in self.ranged_foes(owner, target, 300, 3):
                if self.ranged_hit(owner, enemy, values[0]):
                    stun = self._buff(enemy, 'stun')
                    if stun:
                        self._remove_buff(enemy, 'purify', consume=True)
                        stun.round += 1
                    else:
                        self.ranged_status(owner, enemy, 'stun', 1)
                    self.ranged_status(owner, enemy, 'weak', 2, .30)
            if owner.get('battle_form') != 'spec1' and (ally := self.ranged_high(self.ranged_allies(owner, exclude=True))):
                self.ranged_cd(ally, NORMAL_CD, 1)
                if ally.get('leader_skill'):
                    self.ranged_cd(ally, CAPTAIN_CD, 1)
        return True

    def _ranged_cassiopeia(self, owner, captain, values):
        if captain:
            targets = self.candidates(owner, 3-self._team_number(owner), owner['line'],
                                      owner['pos'], 650, 4, forward=True)
            for target in targets:
                lunged = self.state(target).get('ranged_advance') == self.round_index
                poisoned = self._has_manual_dot_kind(target, 'poison')
                if self.ranged_hit(owner, target, values[0]):
                    self.ranged_status(owner, target, 'stun', 2 if lunged or poisoned else 1)
                    self.ranged_status(owner, target, 'sunder', 2, .35)
            return bool(targets)
        target = next(iter(self.ranged_foes(owner)), None)
        return bool(target and self.ranged_fangs(owner, target, values))

    def ranged_fangs(self, owner, target, values):
        if form_c(owner) == 2 and abs(target['pos'] - owner['pos']) > 500:
            return False
        bound = self.ranged_ground(owner, target) is not None or bool(self._buff(target, 'stun'))
        hp_before = target['hp']
        landed = False
        for _ in range(2):
            landed = self.ranged_hit(owner, target, values[0] * ((2.5 if form_c(owner)==2 else 1) if bound else .5), sure=bound) or landed
        if landed and form_c(owner)!=2:
            self.ranged_dot(owner, target, 'ranged_fangs', 'poison', values[1], 4 if form_c(owner)==1 else 2)
        if bound:
            self.ranged_heal(owner, owner, max(0, hp_before-target['hp'])*(.65 if form_c(owner)==2 else .45), lifesteal=True)
        return True

    def _ranged_brand(self, owner, captain, values):
        target = next(iter(self.ranged_foes(owner)), None)
        if target is None:
            return False
        attack = self._context(owner)
        if captain:
            for _ in range(6):
                if target is None:
                    break
                self.ranged_hit(owner, target, values[0])
                target = next((enemy for enemy in self.ranged_foes(owner, target, 350)
                               if enemy is not target), None)
        else:
            for enemy in [target] if form_c(owner)==1 else self.ranged_foes(owner, target, 500 if form_c(owner)==2 else 280, 3):
                burning = self._has_manual_dot_kind(enemy, 'burn')
                attack['ranged_brand_layers'] = 3 if form_c(owner)==1 or (form_c(owner)==2 and burning) else 2 if burning else 1
                self.ranged_hit(owner, enemy, values[0]*(1.3 if burning and not form_c(owner) else 1))
        return True

    def ranged_isolated(self, owner, target):
        radius = 220 if self.state(owner).get('ranged_evolution') else 320
        return self.hero(target) and not any(
            u is not target for u in self.candidates(owner, self._team_number(target), target['line'],
                                                     target['pos'], radius, -1, hero=True))

    def _ranged_khazix(self, owner, captain, values):
        lane = self.six_star_lane(owner, front=True)
        if not lane:
            return False
        if not self.dash(owner, lane[0]):
            return False
        nearby = self.ranged_foes(owner, radius=450)
        target = next((u for u in nearby if self.ranged_isolated(owner, u)), lane[0])
        isolated = self.ranged_isolated(owner, target)
        if captain:
            self._add_buff(owner, 'purify', 1, source=owner)
            self._add_buff(owner, 'fleeup', 1, 6000)
            if self.ranged_hit(owner, target, values[int(isolated)], 1, critical=isolated) and (target['hp'] <= 0 or isolated and target['hp'] < .35*target['hp_max']):
                self.ranged_cd(owner, NORMAL_CD)
                self.ranged_cd(owner, CAPTAIN_CD, 1)
                self.ranged_heal(owner, owner, owner['hp_max']*.22)
        else:
            self.ranged_hit(owner, target, values[int(isolated)],
                            1, penetration=.50 if isolated else 0)
        return True

    def _ranged_teemo(self, owner, captain, values):
        if captain:
            self._check_move(owner, False, 200)
            self._add_buff(owner, 'fleeup', 1, 5000)
            pool = self.state(owner).setdefault('ranged_mushrooms', {})
            pool[owner['line']] = min(6, pool.get(owner['line'], 0)+3)-1
            target = next(iter(self.six_star_lane(owner, front=True)), None)
            if target:
                for enemy in self.ranged_foes(owner, target, 320):
                    if self.ranged_hit(owner, enemy, values[0]):
                        self.ranged_status(owner, enemy, 'weak', 2, .35)
            return True
        target = self.ranged_high(self.ranged_foes(owner))
        if not target:
            return False
        if self.ranged_hit(owner, target, values[0]) and form_c(owner)!=1:
            self.ranged_dot(owner, target, 'ranged_dart', 'poison', values[1], 3)
            self.ranged_state(target, 'ranged_blind', 2, debuff=True)
        return True

    def janna_pulse(self, owner, ratio, *, opening=False):
        heal = int(self._get_damage(owner)*ratio)
        for ally in self.six_followup_allies(owner):
            self._add_buff(ally, 'purify', 1, 2 if opening else 1, source=owner)
            self.ranged_heal(owner, ally, heal)

    def _ranged_janna(self, owner, captain, values):
        if captain:
            if self._buff(owner, 'silence') or self.state(owner).get('janna_channel'):
                return False
            self.state(owner)['janna_channel'] = values[0]
            for target in self.ranged_foes(owner, radius=550):
                self.ranged_push(target, 600)
            if self.state(owner).get('janna_channel'):
                self.janna_pulse(owner, values[0], opening=True)
        else:
            choices = self.ranged_allies(owner, exclude=True)
            primary = self.ranged_high(choices) or owner
            recipients = [primary]
            form = owner.get('battle_form')
            if form == 'spec2' and len(choices)>1:
                sign = 1 if self._team_number(owner)==1 else -1
                recipients.append(min((u for u in choices if u is not primary), key=lambda u: u['pos']*sign))
            for ally in recipients:
                self._add_buff(ally, 'purify', 1, 2, source=owner)
                if form != 'spec1':
                    self._add_buff(ally, 'fleeup', 2, 5000, source=owner)
                previous = self._buff(ally, 'shield')
                self.ranged_shield(owner, ally, owner['hp_max']*values[0])
                active = self._buff(ally, 'shield')
                if active is not None and active is not previous:
                    self.ranged_state(ally, ('ranged_eye', owner['_owner_token']), 2, shield=active,
                                      boost=0 if form=='spec1' else .60 if form=='spec2' else .30)
            target = next(iter(self.six_star_lane(owner, front=True)), None)
            if target:
                near = abs(target['pos']-owner['pos']) <= 400
                if self.ranged_hit(owner, target, 0, raw=owner['hp_max']*values[1]):
                    self.ranged_push(target, 250)
                    if self.ranged_dispel(target, all_buffs=True) or near:
                        self.ranged_status(owner, target, 'stun', 1)
        return True

    def ranged_dispel(self, target, *, all_buffs=False):
        return self._remove_all_good(target, None if all_buffs else 1) > 0

    def ranged_delay(self, target, mode, duration, entry):
        owner = entry['owner']
        ctx = self._context(owner)
        data = dict(entry, damage=ctx['damage_factor'], effect=ctx['effect_factor'])
        key = ('ranged_delay', mode, owner['_owner_token'])
        self.ranged_state(target, key, duration, entry=data)
        self.state(target)[key]['debuff'] = mode == 'vladimir'

    def ranged_detonate(self, target, mode, entry):
        owner = entry['owner']
        if owner['hp'] <= 0:
            return
        with self.context(owner, 'response', damage=entry.get('damage', 1), effect=entry.get('effect', 1)):
            if mode == 'fizz':
                bonus = (target['hp_max']-target['hp'])*entry['hp_ratio']
                for enemy in self.ranged_foes(owner, target, 300):
                    if self.ranged_hit(owner, enemy, entry['ratio'], bonus=bonus):
                        self.ranged_status(owner, enemy, 'stun', 1)
                        self.ranged_fizz_wound(owner, enemy)
            elif mode == 'vladimir':
                self.ranged_hit(owner, target, entry['ratio'], bonus=owner['hp_max']*entry['hp_ratio'])
                if self.hero(target):
                    self.ranged_heal(owner, owner, owner['hp_max']*.14)

    def ranged_firework(self, target, entry, layers, multiplier=1):
        owner = entry['owner']
        if owner['hp'] <= 0:
            return
        base, layer = entry['values']
        with self.context(owner, 'response'):
            for enemy in self.ranged_foes(owner, target, {'spec1':150,'spec2':450}.get(owner.get('battle_form'),300)):
                self.ranged_hit(owner, enemy, multiplier*(base+layers*layer), 1)
        if layers == 4:
            self.ranged_cd(owner, NORMAL_CD, 2)

    def ranged_owner_turn(self, owner):
        state = self.state(owner)
        serial = state['serial']
        for key, entry in tuple(state.items()):
            if not isinstance(entry, dict) or entry.get('until', serial+1) > serial or key not in state:
                continue
            if isinstance(key, tuple) and key[0] == 'ranged_delay':
                state.pop(key)
                if key[1] == 'vladimir':
                    state.pop(('ranged_plague', key[2]), None)
                self.ranged_detonate(owner, key[1], entry['entry'])
            elif isinstance(key, tuple) and key[0] == 'ranged_firework':
                state.pop(key)
                self.ranged_firework(owner, entry, entry['layers'])
            elif key == 'ranged_hourglass':
                state.pop(key)
                self.ranged_heal(entry['owner'], owner, entry['amount'])
                self.ranged_cd(owner, CAPTAIN_CD, 2)
        if owner['hp'] <= 0 or self._buff(owner, 'camille_wild'):
            return
        kind = self.ranged_kind(owner)
        self.master_skin_turn(owner)
        self.master_turn(owner, kind)
        if self.round_index > 0 and state.get('ranged_periodic_round') != self.round_index:
            state['ranged_periodic_round'] = self.round_index
            if kind == 'teemo':
                pool = state['ranged_mushrooms']
                pool[owner['line']] = min(6, pool.get(owner['line'], 0)+1)
            elif kind == 'zilean' and owner.get('battle_form') == 'spec1':
                team = sorted(self.ranged_allies(owner, exclude=True), key=lambda u: -u.get(NORMAL_CD, -1))
                for ally in team[:2]:
                    self.ranged_cd(ally, NORMAL_CD, 2)
                    self._add_buff(ally, 'hitup', 1, 3000)
            elif kind == 'zilean' and owner.get('battle_form') != 'spec2':
                ally = self.ranged_high(self.ranged_allies(owner, exclude=True)) or owner
                fields = [field for field, slot in ((NORMAL_CD, 'skill'), (CAPTAIN_CD, 'leader_skill')) if ally.get(slot)]
                if fields:
                    self.ranged_cd(ally, max(fields, key=lambda field: ally.get(field, -1)), 1)
                self._add_buff(ally, 'hitup', 1, 3000)
        if kind in ('lulu', 'taric', 'orianna'):
            self.ranged_link(owner, kind)

    def ranged_lethal(self, target):
        state = self.state(target)
        if self.ranged_kind(target) == 'anivia' and target.get('battle_form') != 'spec1' and not state.get('ranged_egg'):
            state['ranged_egg'] = True
            target['hp'] = max(1, int(target['hp_max']*.60))
            self._remove_all_debuff(target)
            self.ranged_shield(target, target, target['hp_max']*.30)
            self.ranged_cd(target, NORMAL_CD)
            self.ranged_cd(target, CAPTAIN_CD)
        elif passive_effect(target) == 'skin2_1216_2' and not state.get('master_reborn'):
            state['master_reborn'] = True
            passive = self.master_skin_values(target.get('skillB'))
            target['hp'] = max(1,int(target['hp_max']*passive.get('eggHp',.3)))
            self.ranged_state(target,'master_egg',2)
        elif state.get('ranged_hourglass'):
            del state['ranged_hourglass']
            target['hp'] = max(1, int(target['hp_max']*.60))
            self._add_buff(target, 'strong', 2, .45)
            self.ranged_cd(target, NORMAL_CD)
            self.ranged_cd(target, CAPTAIN_CD)

    def ranged_death(self, dead):
        state = self.state(dead)
        if state.get('ranged_death_handled'):
            return
        state['ranged_death_handled'] = True
        for key, entry in tuple(state.items()):
            if not isinstance(key, tuple) or key not in state:
                continue
            if key[0] == 'ranged_delay':
                state.pop(key)
                self.ranged_detonate(dead, key[1], entry['entry'])
            elif key[0] == 'ranged_firework':
                cast = self._context(entry['owner'])
                if not cast or not cast.get('ranged_no_firework'):
                    state.pop(key)
        for owner in self.opponent_observers(dead):
            if owner['line'] != dead['line'] or not self.hero(dead) or self._buff(owner, 'camille_wild'):
                continue
            kind = self.ranged_kind(owner)
            if kind == 'fiddlesticks':
                self.ranged_fear(owner)
            elif kind == 'twitch' and self.ranged_twitch_layers(owner, dead):
                self._add_buff(owner, 'fleeup', 1, 5000)
                self.ranged_cd(owner, NORMAL_CD)

    def ranged_fear(self, owner):
        for enemy in self.ranged_foes(owner, radius=400):
            covered = self.garen_interceptor(enemy, owner) is not None
            landed = self._hostile_effect_lands(owner, enemy)
            if covered or landed:
                self.ranged_status(owner, enemy, 'silence', 1)
            if landed:
                self.ranged_status(owner, enemy, 'sunder', 2, .30)
        self.ranged_cd(owner, CAPTAIN_CD, 1)

    def ranged_dice(self, owner, *, kill=False):
        value = 6 if kill else 3 + self.rng.get_random(4)
        self._add_buff(owner, 'strong', 2, value*.07)
        self._add_buff(owner, 'critup', 2, value*700)
        if value == 6 and form_c(owner) == 2:
            self.ranged_repeat(self.ranged_high(self.ranged_allies(owner, exclude=True)) or owner)

    def ranged_event(self, owner, event, source, target, amount=0, overheal=0):
        if owner is None:
            return
        if event == 'basic_attack':
            self.learn_record(owner, 'basic')
        self.master_event(owner,event,source,target,amount,overheal)
        if event == 'death':
            contributors = self.state(owner).pop('ranged_contributors', {})
            if self.hero(owner):
                for ally in contributors.values():
                    if ally is not source and ally['hp'] > 0 and not self._buff(ally, 'camille_wild'):
                        self.ranged_takedown(ally, owner)
            return
        if owner['hp'] <= 0 or self._buff(owner, 'camille_wild'):
            return
        kind = self.ranged_kind(owner)
        if event == 'kill' and target and self.hero(target):
            self.ranged_takedown(owner, target)
        elif (event == 'damage_dealt' and kind in ('fizz', 'twistedfate', 'khazix', 'tristana', 'veigar') and self.hero(owner)
              and target and self.hero(target) and self._team_number(owner) != self._team_number(target)):
            self.state(target).setdefault('ranged_contributors', {})[owner['_owner_token']] = owner
            if kind == 'khazix' and self.state(owner).get('ranged_evolution') and self.ranged_isolated(owner, target):
                self.ranged_heal(owner, owner, .35*amount, lifesteal=True)
        elif event == 'dodge' and kind == 'fizz':
            self.ranged_fizz_recover(owner)
        elif event == 'damage_taken' and kind == 'fiddlesticks':
            state = self.state(owner)
            if owner['hp'] < .5*owner['hp_max'] and not state.get('ranged_frightened'):
                state['ranged_frightened'] = True
                self.ranged_fear(owner)
        elif event == 'miss' and target:
            ctx = self._context(owner)
            if ctx and ctx['kind'] == 'basic':
                self.ranged_mushroom(owner)
        elif event == 'hit' and target:
            ctx = self._context(owner)
            if ctx and ctx['kind'] in ('basic', 'active') and ctx.get('six_slot') != 'skillB':
                self.ranged_on_hit(owner, target, kind, ctx)

    def ranged_takedown(self, owner, victim):
        kind = self.ranged_kind(owner)
        if kind == 'fizz':
            self.ranged_fizz_recover(owner)
        elif kind == 'twistedfate':
            self.ranged_dice(owner, kill=True)
        elif kind == 'khazix':
            if self.learn_devourer(owner):
                self.learn_take(owner, victim)
                self.ranged_heal(owner, owner, owner['hp_max']*.25)
                return
            state = self.state(owner)
            state['ranged_evolution'] = min(2, state.get('ranged_evolution', 0)+1)
            if state['ranged_evolution'] == 2:
                self.ranged_cd(owner, NORMAL_CD)
                self.ranged_cd(owner, CAPTAIN_CD)
        elif kind == 'tristana':
            self.ranged_cd(owner, NORMAL_CD, 2)
        elif kind == 'veigar':
            self.master_veigar_add(owner, 3)

    def ranged_fizz_recover(self, owner):
        self.ranged_cd(owner, NORMAL_CD, 1)
        self.ranged_heal(owner, owner, owner['hp_max']*.10)

    def ranged_fizz_wound(self, owner, target):
        ratio = mechanic_value(self._config, owner, 'fizz_trident_dot_ratio', .60)
        if owner.get('battle_form')=='spec2': ratio += 1.60
        self.ranged_dot(owner, target, 'ranged_trident', 'bleed', ratio, 2)
        self.ranged_state(target, ('ranged_wound', owner['_owner_token']), 2, debuff=True, reduction=.60 if owner.get('battle_form')=='spec2' else .35)

    def ranged_on_hit(self, owner, target, kind, ctx):
        if kind == 'tristana' and not ctx.get('ranged_no_firework'):
            key = ('ranged_firework', owner['_owner_token'])
            entry = self.state(target).get(key)
            if entry:
                entry['layers'] += 1
                if entry['layers'] == 4:
                    self.state(target).pop(key)
                    self.ranged_firework(target, entry, 4)
        if target['hp'] <= 0:
            return
        if kind == 'fizz':
            self.ranged_fizz_wound(owner, target)
        elif kind == 'twitch':
            stacks = ctx.get('ranged_poison_layers', 1)
            if stacks and not self._status_immune(target):
                layers = min(6, self.ranged_twitch_layers(owner, target)+stacks)
                self.ranged_dot(owner, target, 'ranged_twitch_poison', 'poison', (.35, .85, 0)[form_c(owner)]*layers, 3)
                key = ('ranged_twitch_poison', owner['_owner_token'])
                self.ranged_state(target, key, 3, layers=layers)
        elif kind == 'cassiopeia' and form_c(owner)!=1:
            self.ranged_ground_apply(owner, target)
        elif kind == 'brand' and ctx['kind'] == 'active':
            self.ranged_brand_stack(owner, target, ctx.get('ranged_brand_layers', 1))
        if ctx['kind'] == 'basic':
            state = self.state(owner)
            if kind == 'taric' and state.get('ranged_bravado', 0):
                state['ranged_bravado'] -= 1
                defense = self._get_de_ph(owner)+self._get_de_ma(owner)
                with self.context(owner, 'response'):
                    if owner.get('battle_form') != 'spec2':
                        self.ranged_hit(owner, target, 0, raw=1.25*defense, defense=defense, sure=True)
                self.ranged_cd(owner, NORMAL_CD, 1)

    def ranged_basic_finished(self, owner, target, landed):
        if landed and owner.get('_siege_grade'):
            import siege_battle
            siege_battle.turret_hit(self, owner, target)
        self.master_basic(owner, target, landed, self.ranged_kind(owner))
        if self.ranged_kind(owner) == 'teemo' and owner['hp'] > 0:
            state = self.state(owner)
            state['ranged_teemo_basic'] = (state.get('ranged_teemo_basic', 0)+1) % 3
            if state['ranged_teemo_basic'] == 0 and target['hp'] > 0 and landed:
                self.ranged_state(target, 'ranged_blind', 1, debuff=True)
        self.ranged_cooperate(owner, target if landed else None)

    def ranged_cooperate(self, ally, target):
        import siege_battle
        siege_battle.cooperate(self, ally)
        if ally['hp'] <= 0:
            return
        for owner in self.ranged_allies(ally):
            if self._buff(owner, 'camille_wild'):
                continue
            kind = self.ranged_kind(owner)
            if kind not in ('orianna', 'lulu') or self.ranged_link(owner, kind) is not ally:
                continue
            if kind == 'orianna':
                if owner.get('battle_form') == 'spec2':
                    continue
                if owner.get('battle_form') == 'spec1':
                    with self.context(owner, 'response'):
                        for enemy in self.ranged_foes(owner, ally, 450):
                            self.ranged_hit(owner, enemy, 1.8)
                    continue
                victim = next(iter(self.ranged_foes(owner, ally, 300, 1)), None)
            else:
                victim = target
            if victim is None or victim['hp'] <= 0:
                continue
            with self.context(owner, 'response'):
                if kind == 'orianna':
                    self.ranged_hit(owner, victim, .95)
                else:
                    if owner.get('battle_form') == 'spec1':
                        for _ in range(3):
                            self.ranged_hit(owner, victim, 0, raw=.75*self._get_damage(ally)+.05*owner['hp_max'])
                    else:
                        self.ranged_hit(owner, victim, 0, raw=.55*self._get_damage(ally)+.03*owner['hp_max'])

    def ranged_twitch_layers(self, owner, target):
        dots = target.get('_manual_dots', {})
        if (owner['_owner_token'], 'ranged_twitch_poison') not in dots:
            return 0
        return self.state(target).get(('ranged_twitch_poison', owner['_owner_token']), {}).get('layers', 0)

    def ranged_brand_stack(self, owner, target, count):
        if self._status_immune(target):
            return
        key = (owner['_owner_token'], 'ranged_brand_burn')
        dots = target.get('_manual_dots', {})
        layers = dots.get(key, {}).get('layers', 0)+count
        if layers < 3:
            self.ranged_dot(owner, target, 'ranged_brand_burn', 'burn', .40*layers, 3)
            dots = target.get('_manual_dots', {})
            if key in dots:
                dots[key]['layers'] = layers
            return
        dots.pop(key, None)
        amount = (min(.25*target['hp_max'], self._get_damage(owner)*8)
                  if form_c(owner)==1 else .16*target['hp_max'])
        if form_c(owner)!=1 and (target.get('isBoss') or (self._avatar_definition(target) or {}) .get('isBoss')):
            amount = min(amount, self._get_damage(owner)*3.8)
        with self.context(owner, 'response'):
            for enemy in [target] if form_c(owner)==1 else self.ranged_foes(owner, target, 320):
                self.ranged_hit(owner, enemy, 0, raw=amount, sure=True)

    def ranged_ground(self, owner, target):
        return self.state(target).get(('ranged_ground', owner.get('_owner_token')))

    def ranged_ground_apply(self, owner, target):
        state = self.ranged_ground(owner, target)
        removed = state['removed'] if state else min(6000, self._get_flee(target))
        self.ranged_state(target, ('ranged_ground', owner['_owner_token']), 2,
                          debuff=True, owner=owner, removed=max(0, removed))

    def ranged_intercept(self, mover):
        ctx = self._context(mover)
        if not ctx or ctx['kind'] != 'active':
            return False
        for key, state in tuple(self.state(mover).items()):
            if not isinstance(key, tuple) or key[0] != 'ranged_ground':
                continue
            owner = state['owner']
            if owner['hp'] > 0 and owner['line'] == mover['line']:
                with self.context(owner, 'response'):
                    self.ranged_fangs(owner, mover, owner['skill']['skills'][0][4:])
            ctx['ftc_move_interrupted'] = True
            return True
        return False

    def ranged_mushroom(self, mover):
        for owner in self.opponent_observers(mover):
            if owner['line'] != mover['line'] or not self.state(owner).get('ranged_mushrooms'):
                continue
            pool = self.state(owner)['ranged_mushrooms']
            if pool.get(mover['line'], 0):
                pool[mover['line']] -= 1
                with self.context(owner, 'response'):
                    for target in self.ranged_foes(owner, mover, 400 if form_c(owner)==1 else 250):
                        scale, hp = ((1.75, .08), (3.5, .15), (1, 0))[form_c(owner)]
                        self.ranged_hit(owner, target, scale, bonus=hp*(target if form_c(owner) else mover)['hp_max'])

    def ranged_moved(self, mover, old_line, old_pos, *, forced=False, advance=False):
        if old_line != mover['line']:
            self.link_exit107(mover)
        elif guest := self.state(mover).get('passenger'):
            guest['pos'] = mover['pos']
        if old_line == mover['line'] and old_pos == mover['pos']:
            return
        if self.ranged_kind(mover) == 'twistedfate' and old_line != mover['line']:
            self.ranged_dice(mover)
        self.state(mover)['ranged_advance'] = self.round_index
        if not forced and advance:
            ctx = self._context(mover)
            if ctx and ctx['kind'] == 'active':
                self.ranged_mushroom(mover)
        for owner in self.opponent_observers(mover):
            if owner['line'] != mover['line'] or self.ranged_kind(owner) != 'janna' or not self.hero(mover):
                continue
            if owner.get('battle_form') == 'spec2': continue
            storm = owner.get('battle_form') == 'spec1'
            radius = 550 if storm else 350
            protected = [owner] + [u for u in self.ranged_allies(owner, exclude=True)
                                   if self.ranged_eye(owner, u)]
            entered = any(abs(mover['pos']-u['pos']) <= radius
                          and (old_line != u['line'] or abs(old_pos-u['pos']) > radius) for u in protected)
            if (entered and self.ranged_limit(owner, ('ranged_tornado', mover['_owner_token']), 1)
                    and self._hostile_effect_lands(owner, mover)):
                self.ranged_push(mover, 650 if storm else 320)
                self.ranged_status(owner, mover, 'weak', 2, .6 if storm else .30)

    def ranged_eye(self, owner, ally):
        entry = self.state(ally).get(('ranged_eye', owner['_owner_token']))
        return bool(entry and self._buff(ally, 'shield') is entry['shield'] and entry['shield'].value > 0)

    def ranged_defense_bonus(self, unit):
        state = self.state(unit)
        factor = 1 + .10*state.get('ranged_giant', {}).get('layers', 0)
        flat = 0
        for owner in self.ranged_allies(unit):
            kind = self.ranged_kind(owner)
            source = self.state(owner)
            link = source.get('ranged_link')
            # Defense reads may receive a shallow stat snapshot, with the actual host's battle state.
            if kind == 'orianna' and link and self.state(link) is state:
                factor += source.get('ranged_ball_defense', 0)
            elif kind == 'taric' and owner.get('battle_form') != 'spec2' and (owner is unit or link is unit):
                flat += .45*owner['de_ph']
        return flat, factor

    def ranged_incoming(self, target, amount, kind, source, dot_kind):
        amount = self.promoted_incoming(target, amount, kind, source, dot_kind)
        amount = self.master_skin_incoming(target, amount, kind, source, dot_kind)
        state = self.state(target)
        if kind == 4:
            wounds = [entry['reduction'] for key, entry in state.items()
                      if isinstance(key, tuple) and key[0] == 'ranged_wound']
            if self.ranged_kind(target) == 'vladimir' and target.get('battle_form') != 'spec2' and target['hp'] <= .60*target['hp_max']:
                amount *= 1.35
            return int(amount*(1-max(wounds, default=0)))
        if kind in (1, 2, 3, 6, 7, 8):
            if source is not None:
                hero = self.ranged_kind(source)
                if hero == 'fiddlesticks' and (self._buff(target, 'silence') or self._buff(target, 'stun')):
                    amount *= 1.30
                if hero == 'vladimir' and source.get('battle_form') != 'spec2' and source['hp'] > .60*source['hp_max']:
                    ctx = self._context(source)
                    if ctx and ctx['kind'] != 'basic' or dot_kind:
                        amount *= 1.20
                bound = self.ranged_ground(source, target)
                if bound:
                    amount *= 1+(bound['removed']//1000)*.10
            if any(isinstance(key, tuple) and key[0] == 'ranged_plague' for key in state):
                amount *= 1.20
            if not dot_kind and kind <= 3:
                reductions = [state.get('ranged_pool', {}).get('reduction', 0), .4 if state.get('twin_turns') else 0]
                for key, value in state.items():
                    if isinstance(key, tuple) and key[0] in ('ranged_sanctuary', 'ranged_monsoon'):
                        reductions.append(value['reduction'])
                amount *= 1-max(reductions)
        return amount

    def _get_damage(self, unit):
        value = super()._get_damage(unit)
        state = self.state(unit)
        value += state.get('ranged_ap', 0)
        master = state.get('master_owner')
        if master and unit.get('master_pet') == 'wolf':
            value *= (1+.08*self.state(master).get('master_marks', 0))/(1+.08*state['master_spawn_marks'])
            if self.state(master).get('master_respite'):
                value *= 1.4
        elif self.ranged_kind(unit) == 'kindred':
            value *= 1+.08*state.get('master_marks', 0)
        value *= 1+(.06,.03,.10)[form_c(unit)]*state.get('master_evil', 0)+.07*state.get('master_charge', 0)
        value *= 1-state.get('ranged_polymorph', {}).get('attack', 0)
        shield = self._buff(unit, 'shield')
        if shield and shield.value > 0:
            value *= 1 + max((entry.get('boost', .30) for key, entry in state.items()
                              if isinstance(key, tuple) and key[0]=='ranged_eye' and entry['shield'] is shield), default=0)
        if stacks := state.get('ranged_frost', {}).get('stacks', 0):
            value *= 1+.15*stacks
        return value

    def _get_de_ph(self, unit, ignore_sunder=False):
        value = super()._get_de_ph(unit, ignore_sunder)
        flat, factor = self.ranged_defense_bonus(unit)
        stacks = sum(self.ranged_twitch_layers(owner, unit) for owner in self.opponent_observers(unit)
                     if self.ranged_kind(owner) == 'twitch' and form_c(owner) != 1)
        return int((value+flat)*factor*(1-min(.90, .05*stacks)))

    def _get_de_ma(self, unit, ignore_sunder=False):
        value = super()._get_de_ma(unit, ignore_sunder)
        flat, factor = self.ranged_defense_bonus(unit)
        return int((value+flat)*factor)

    def _defense_against(self, source, target, damage_type):
        value = super()._defense_against(source, target, damage_type)
        ctx = self._context(source) if source is not None else None
        pen = ctx.get('ranged_pen') if ctx else None
        return int(value*(1-pen[1])) if pen and pen[0] == damage_type else value

    def _get_flee(self, unit):
        from laughing_batman_battle import secondary
        value = super()._get_flee(unit)
        if any(self.ranged_kind(owner) == 'janna' for owner in self.ranged_allies(unit)):
            value += 3000
        return max(0, secondary(self, unit, value)-max((entry['removed'] for key, entry in self.state(unit).items()
                                 if isinstance(key, tuple) and key[0] == 'ranged_ground'), default=0))

    def _get_hit(self, unit):
        return self._hit_before_master_reduction(unit) - self._master_hit_reduction(unit)

    def _master_hit_reduction(self, unit):
        return sum(entry['amount'] for key, entry in self.state(unit).items()
                   if isinstance(key, tuple) and key[0] == 'master_hitdown')

    def _hit_before_master_reduction(self, unit):
        value = super()._get_hit(unit)
        ctx = self._context(unit)
        if ctx:
            value += ctx.get('master_hit', 0)
        if (ctx and self.ranged_kind(unit) == 'nidalee' and (target := ctx.get('ranged_aim'))
                and self.marked(unit, target, 'ranged_hunt')):
            return value+3500
        return value

    def _get_crit(self, unit):
        state = self.state(unit)
        return super()._get_crit(unit)+(260 if form_c(unit)==2 else 180)*state.get('master_evil', 0)+800*state.get('master_charge', 0)

    def _get_speed(self, unit):
        value = super()._get_speed(unit)
        for owner in self.ranged_allies(unit):
            if self.state(owner).get('ranged_ball_defense') and self.state(owner).get('ranged_link') is unit:
                value = int(value*{'spec1':1.8, 'spec2':1}.get(owner.get('battle_form'), 1.30))
                break
        shield = self._buff(unit, 'shield')
        if shield and shield.value > 0 and any(isinstance(key,tuple) and key[0]=='ranged_eye'
                and entry['shield'] is shield and entry.get('boost')==.6 for key,entry in self.state(unit).items()):
            value = int(value*1.8)
        return int(value*1.30) if any(self.ranged_kind(owner) == 'janna' for owner in self.ranged_allies(unit)) else value

    def _get_raw_attack_range(self, unit):
        base = super()._get_raw_attack_range(unit)
        state = self.state(unit)
        kind = self.ranged_kind(unit)
        if kind == 'nidalee':
            return 350 if state.get('ranged_cougar') else 650
        if kind == 'kindred':
            return base+25*state.get('master_marks', 0)
        if kind == 'tristana':
            return 750+50*min(4, self.round_index//2)
        return base+(250 if state.get('ranged_spray') else 0)

    def _is_ranged_skill_caster(self, unit):
        if self.state(unit).get('ranged_cougar'):
            return False
        return super()._is_ranged_skill_caster(unit)

    def _roll_attack(self, attacker, target, **options):
        critical = super()._roll_attack(attacker, target, **options)
        if critical > 1 and self.ranged_kind(attacker) == 'tristana':
            critical *= 1+.08*min(4, self.round_index//2)
        return critical


    def ranged_stunned(self, target):
        context = self._context()
        source = context['owner'] if context else None
        if passive_effect(source) == 'leona_sunlight':
            self.ranged_state(target, ('master_sunlight', self.state(source)['index']), 3, owner=source)
        for owner in self.opponent_observers(target):
            if (owner['line'] == target['line'] and self.ranged_kind(owner) == 'anivia'
                    and not self._buff(owner, 'camille_wild')):
                state = self.state(owner)
                stacks = min(3, 1+state.get('ranged_frost', {}).get('stacks', 0))
                self.ranged_state(owner, 'ranged_frost', 2, stacks=stacks)
