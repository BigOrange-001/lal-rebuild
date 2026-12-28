"""Battle rules for the eight six-star skin updates."""
from form_group_c import form_c
from six_star_ranged_battle_106 import CAPTAIN_CD, NORMAL_CD


class SkinReworkBattle:
    @staticmethod
    def rework_kind(unit):
        actions = (unit.get('skillB') or {}).get('skills') or []
        key = actions[0][1] if actions and actions[0][0] == 'manual_ability' else ''
        return int(key.split('_')[2]) if key.startswith('skin_rework_') else 0

    def rework_state(self, unit):
        return self.state(unit).setdefault('skin_rework', {})

    def rework_allies(self, owner, *, lane=True):
        return [u for u in self.ranged_roster(owner)
                if u['hp'] > 0 and (not lane or u['line'] == owner['line'])]

    def rework_front(self, owner, radius, maximum=None, *, lane=None):
        lane = owner['line'] if lane is None else lane
        foes = self.candidates(owner, 3-self._team_number(owner), lane, owner['pos'], self._LINE_POS+1, -1, order='front')
        return [u for u in foes if abs(u['pos']-foes[0]['pos']) <= radius][:maximum]

    def rework_hit(self, owner, target, ratio, kind=2, *, sure=False, critical=False, penetration=0, bonus=0):
        if self._context(owner) is None:
            with self.context(owner, 'reaction'):
                return self.rework_hit(owner, target, ratio, kind, sure=sure, critical=critical,
                                       penetration=penetration, bonus=bonus)
        return self.ranged_hit(owner, target, ratio, kind, sure=sure, critical=critical,
                               penetration=penetration, bonus=bonus)

    def rework_retreat(self, owner, radius, distance):
        if any(abs(u['pos']-owner['pos']) <= radius for u in self.six_star_lane(owner)):
            self._check_move(owner, False, distance)

    def rework_dispel(self, target, count):
        return self._remove_all_good(target, count)

    def rework_wanted(self, target, attacker):
        data = self.state(target).get('skin_rework', {}).get('wanted', {}).get(self._team_number(attacker))
        return data and self.state(target)['serial'] <= data[1]

    def rework_mark(self, owner, target):
        if target['hp'] <= 0:
            return
        team = self._team_number(owner)
        marks = self.rework_state(target).setdefault('wanted', {})
        self._rework_mark_serial = getattr(self, '_rework_mark_serial', 0) + 1
        marks[team] = (owner, self.state(target)['serial'] + 2, self._rework_mark_serial)
        live = [u for u in self.opponents(owner) if self.rework_wanted(u, owner)]
        if len(live) > 2:
            oldest = min(live, key=lambda u: self.rework_state(u)['wanted'][team][2])
            del self.rework_state(oldest)['wanted'][team]

    def rework_blind(self, owner, target):
        self.ranged_state(target, 'skin_rework_blind', 1, debuff=True)

    def rework_blind_attack(self, source, ctx):
        if not ctx or ctx['kind'] != 'basic':
            return False
        if 'skin_blind' not in ctx:
            ctx['skin_blind'] = bool(self.state(source).pop('skin_rework_blind', None))
        return ctx['skin_blind']

    def rework_dodge(self, unit):
        return sum(self.rework_state(unit).get(key, (0, -1))[0] for key in ('teemo_dodge', 'teemo_team_dodge')
                   if self.state(unit)['serial'] <= self.rework_state(unit).get(key, (0, -1))[1])

    def rework_dodge_buff(self, target, key, points, rounds):
        self.rework_state(target)[key] = (points, self.state(target)['serial'] + rounds)

    def rework_teemo(self, owner, slot, v, foes):
        if slot == 0:
            self.rework_retreat(owner, 550, 450)
            self.rework_dodge_buff(owner, 'teemo_dodge', 20, 1)
            target = self.ranged_high(foes)
            for shot in range(3):
                if self.rework_hit(owner, target, v[0]):
                    if target['hp'] > 0:
                        self._add_manual_skill_dot(target, (owner['_owner_token'], 'skin_teemo', shot),
                                                   'poison', self._get_damage(owner)*v[1], 0, 2, owner, 2, False)
                    if shot == 2:
                        self.rework_blind(owner, target)
            return
        for ally in self.rework_allies(owner):
            self.add_purify_charges(ally, 1)
            self.rework_dodge_buff(ally, 'teemo_team_dodge', 15, 2)
            self._add_buff(ally, 'strong', 2, .20)
        counts = {}
        for _ in range(6):
            target = self.ranged_low([u for u in foes if u['hp'] > 0])
            if self.rework_hit(owner, target, v[0]):
                counts[id(target)] = counts.get(id(target), 0) + 1
                if counts[id(target)] % 3 == 0:
                    self.rework_hit(owner, target, v[1], 3, sure=True)

    def rework_caitlyn(self, owner, slot, v, foes, row):
        if slot == 0:
            if owner.get('battle_form')!='spec2': self.rework_retreat(owner, 850, 550)
            target = self.ranged_high(foes)
            if self.rework_hit(owner, target, v[0], 1):
                if owner.get('battle_form')!='spec2': self.ranged_status(owner, target, 'root', 1)
                self.rework_mark(owner, target)
                if owner.get('battle_form')=='spec2': self._check_move(target,True,500,forced=True)
                if row.get('skinReworkBond'):
                    self.rework_dispel(target, 1)
            if owner.get('battle_form')!='spec1' and target['hp'] > 0:
                self._focus_fire(sorted(self.rework_allies(owner), key=lambda u: u['aid']), target)
            self.rework_caitlyn_count(owner, target)
            return
        enemies = self.opponents(owner)
        target = self.ranged_low([u for u in enemies if self.rework_wanted(u, owner)])
        target = target or self.ranged_low([u for u in enemies if self.hero(u)])
        if not target:
            return
        state = self.rework_state(owner)
        state['execution'] = (target, self.round_index)
        shield = .35 if self._buff_value(target,'shield') > 0 else 0
        execute = .30 if target['hp'] < .40*target['hp_max'] or self._rooted(target) or self._buff(target, 'stun') else 0
        self.rework_hit(owner, target, v[0]*(1+shield+execute), 1, sure=True)

    def rework_caitlyn_shot(self, owner, target):
        if target is not None and target['hp'] > 0 and owner['hp'] > 0:
            ratio = owner['skillB']['skills'][0][4]
            with self.context(owner, 'reaction'):
                self.rework_hit(owner, target, ratio, 1, critical=bool(self.rework_wanted(target, owner)))

    def rework_caitlyn_count(self, owner, target):
        state = self.rework_state(owner)
        state['caitlyn_casts'] = (state.get('caitlyn_casts', 0) + 1) % 3
        if state['caitlyn_casts'] == 0:
            if target is None or target['hp'] <= 0:
                foes = self.opponents(owner)
                target = self.ranged_low([u for u in foes if self.rework_wanted(u, owner)])
                target = target or self.ranged_high(self.six_star_lane(owner))
            self.rework_caitlyn_shot(owner, target)

    def rework_focus(self, target):
        if target['hp'] <= 0:
            return
        opposite = self.a if self._team_number(target) == 2 else self.b
        for owner in opposite:
            if (owner['hp'] > 0 and self.rework_kind(owner) == 1211 and self.rework_wanted(target, owner)
                    and self.ranged_limit(owner, 'skin_caitlyn_follow', 2)):
                self.rework_caitlyn_shot(owner, target)

    def rework_lee_shields(self, owner):
        if self.rework_kind(owner) != 1215 or owner['hp'] <= 0:
            return
        hp, attack, _ = owner['skillB']['skills'][0][4:]
        partner = self.ranged_low([u for u in self.rework_allies(owner) if u is not owner])
        shield = owner['hp_max']*hp + self._get_damage(owner)*attack
        self.ranged_shield(owner, owner, shield if partner else 1.5*shield)
        if partner:
            self.ranged_shield(owner, partner, shield)

    def rework_lee(self, owner, slot, v, foes):
        target = foes[0]
        if slot == 0:
            self.rework_hit(owner, target, v[0], 1)
            if target['hp'] > 0:
                self.dash(owner, target)
                scale = 1 if owner.get('battle_form')=='spec1' else 1+.4*(1-target['hp']/target['hp_max'])
                if self.rework_hit(owner,target,v[1]*scale,1) and owner.get('battle_form')!='spec2':
                    self.ranged_push(target,700 if owner.get('battle_form')=='spec1' else 300)
            return
        self.dash(owner, target)
        if self._skill_motion_interrupted(owner):
            return
        home = self._LINE_POS if self._team_number(target) == 1 else 0
        beginning = target['pos']
        if abs(beginning-home) <= 200:
            if not self._hostile_effect_lands(owner, target):
                return
            target['hp'] = 0
            state = self.state(target)
            state['death_handled'] = True
            state['skin_removed'] = True
        else:
            if not self.rework_hit(owner, target, v[0], 1):
                return
            destination = beginning + (1 if home else -1)*min(800, abs(home-beginning))
            if target['hp'] > 0:
                self.ranged_status(owner, target, 'stun', 1)
                self.ranged_push(target, 800)
                destination = target['pos']
            lo, hi = sorted((beginning, destination))
            for other in foes[1:]:
                if lo-400 <= other['pos'] <= hi+400 and self.rework_hit(owner, other, v[1], 1):
                    self.ranged_status(owner, other, 'stun', 1)
        self._check_move(owner, False, 500)

    def rework_riven(self, owner, slot, v, foes, row):
        state = self.rework_state(owner)
        if slot == 1:
            self._remove_all_debuff(owner)
            self._add_buff(owner, 'strong', 2, .35)
            self._add_buff(owner, 'critup', 2, 3000)
            self.ranged_shield(owner, owner, owner['hp_max']*v[2])
            state['riven_ult'] = (self.state(owner)['serial']+2, v[1])
            for target in foes:
                self.rework_hit(owner, target, v[0], 1)
            return
        self.ranged_shield(owner, owner, owner['hp_max']*v[2]+self._get_damage(owner)*v[3])
        if owner.get('battle_form')=='spec2':
            ally = self.ranged_high([u for u in self.rework_allies(owner) if u is not owner and self.hero(u)])
            if ally: self.ranged_shield(owner,ally,owner['hp_max']*v[2]+self._get_damage(owner)*v[3])
        self.dash(owner, foes[0])
        if self._skill_motion_interrupted(owner):
            return
        targets = foes if state.get('riven_ult') else self.rework_front(owner, 450)
        stacks = {}
        for strike in range(3):
            for target in targets:
                if self.rework_hit(owner, target, v[0 if strike < 2 else 1], 1):
                    if strike == 2:
                        if owner.get('battle_form')!='spec1': self.ranged_status(owner, target, 'stun', 1)
                    else:
                        key = id(target)
                        stacks[key] = stacks.get(key, 0) + 1
                        self.ranged_status(owner, target, 'sunder', 2, .15*stacks[key])
        if row.get('skinReworkBond'):
            self.add_purify_charges(owner, 1)
            self.ranged_shield(owner, owner, 1.2*self._get_damage(owner))

    def rework_isolated(self, owner, target):
        if owner.get('battle_form')=='spec1':
            return bool(target and self.hero(target) and target['hp'] < .55*target['hp_max'])
        return target is not None and self.hero(target) and (target['hp'] < .35*target['hp_max'] or not any(
            u is not target and self.hero(u) and u['line'] == target['line']
            and abs(u['pos']-target['pos']) <= 400 for u in self.opponents(owner)))

    def rework_evolve(self, owner):
        state = self.rework_state(owner)
        if 'evolutions' not in state:
            stats = (self._get_crit(owner), self._get_hit(owner), self._get_flee(owner), self._get_tough(owner))
            order = sorted(range(4), key=lambda i: -stats[i])
            state['evolution_order'] = list(dict.fromkeys(min(i, 2) for i in order))
            state['evolutions'] = set()
        order = state['evolution_order']
        if order:
            state['evolutions'].add(order.pop(0))

    def rework_khazix_target(self, owner):
        state = self.rework_state(owner)
        foes = [u for u in self.six_star_lane(owner, front=True) if self.hero(u)]
        if self.rework_kind(owner) == 1097 and state.get('evolutions', set()) & {2, 3}:
            from itertools import groupby
            opponents = self.opponents(owner)
            lanes = {u['line'] for u in self.rework_allies(owner, lane=False)} - {owner['line']}
            sign = -1 if self._team_number(owner) == 1 else 1
            ordered = sorted((u for u in opponents if u['line'] in lanes and self.hero(u)),
                             key=lambda u: (u['line'], sign*u['pos']))
            for _, group in groupby(ordered, key=lambda u: u['line']):
                target = next(group)
                if self.rework_isolated(owner, target):
                    return target
        return next(iter(foes), None)

    def rework_khazix(self, owner, slot, v, foes):
        if owner.get('battle_form') == 'spec2':
            self.learn_khazix(owner, slot, v, foes)
            return
        evolved = self.rework_state(owner).get('evolutions', set())
        passive = owner.get('skillB')
        if slot == 1:
            target = self.rework_khazix_target(owner)
            self.add_purify_charges(owner, 1)
            self._add_buff(owner, 'fleeup', 1, 6000)
            self.dash(owner, target)
            if self.rework_hit(owner, target, v[0], 1, critical=self.rework_isolated(owner, target)):
                self.ranged_status(owner, target, 'root', 1)
                for other in self.ranged_foes(owner, target, 450):
                    if other is not target:
                        self.ranged_push(other, 550)
            if passive:
                self.rework_evolve(owner)
            return
        if 1 in evolved:
            for target in self.ranged_foes(owner, radius=900, maximum=3, forward=True):
                if self.rework_hit(owner, target, passive['skills'][0][5], 1):
                    self.ranged_status(owner, target, 'sunder', 2, .25)
                    self.ranged_state(target, ('ranged_wound', owner['_owner_token']), 2, debuff=True, reduction=.50)
        front = next(iter(self.six_star_lane(owner, front=True)), None)
        if not front:
            return
        self.dash(owner, front)
        targets = self.ranged_foes(owner, radius=450)
        target = next((u for u in targets if self.rework_isolated(owner, u)), targets[0] if targets else None)
        if target is None:
            return
        isolated = self.rework_isolated(owner, target)
        bonus = min((target['hp_max']-target['hp'])*passive['skills'][0][4], 2*self._get_damage(owner)) if isolated and 0 in evolved else 0
        ctx = self._context(owner)
        before = ctx.get('hp_damage', 0)
        if self.rework_hit(owner, target, v[1] if isolated else v[0], 1, penetration=.45 if isolated else 0, bonus=bonus) and isolated and 0 in evolved:
            self.ranged_heal(owner, owner, (ctx.get('hp_damage', 0)-before)*.35, lifesteal=True)

    def rework_anivia(self, owner, slot, v, foes):
        stunned = [u for u in self.opponents(owner) if self._buff(u, 'stun')]
        if slot == 0:
            targets = [foes[0]]
            high = self.ranged_high(foes)
            if high is not foes[0]:
                targets.append(high)
            for target in targets:
                if self.rework_hit(owner, target, v[0]):
                    self.ranged_status(owner, target, 'weak', 2, .25)
                    self.ranged_status(owner, target, 'sunder', 2, .25)
                    if owner.get('battle_form') == 'spec1':
                        self.ranged_status(owner, target, 'stun', 1)
            if owner.get('battle_form') == 'spec2':
                allies = self.rework_allies(owner, lane=False)
                for ally in sorted(allies, key=lambda u: u['hp']/u['hp_max'])[:2]:
                    self.ranged_shield(owner, ally, v[2] * owner['hp_max'])
            for target in [u for u in stunned if u['hp'] > 0][:2]:
                self.rework_hit(owner, target, v[1], sure=True, critical=True)
            return
        self._remove_all_debuff(owner)
        other = self.ranged_low([u for u in self.rework_allies(owner) if u is not owner])
        for ally in (owner, other):
            if ally is not None:
                self.ranged_shield(owner, ally, v[2]*owner['hp_max'])
        for target in foes + [u for u in stunned if not any(u is foe for foe in foes)]:
            shield = self._buff_value(target,'shield') > 0
            if self.rework_hit(owner, target, v[0]):
                self.rework_dispel(target, 2)
                if any(target is u for u in stunned):
                    self.rework_hit(owner, target, v[1]*(1.4 if shield else 1), 3, sure=True)

    def rework_ekko(self, owner, slot, v):
        state = self.rework_state(owner)
        if slot == 0:
            targets = self.rework_front(owner, 600, 1 if form_c(owner)==1 else 2)
            phase = state.pop('ekko_phase', 0)
            if phase and targets:
                self.dash(owner, targets[0])
                self.rework_ekko_strike(owner, targets[0], phase)
            for _ in range(2):
                for target in targets:
                    self.rework_ekko_strike(owner, target, v[0])
            return
        lane, pos, prior_loss = state.get('ekko_previous') or state.get('ekko_record', (owner['line'], owner['pos'], 0))
        # Rewind never reopens a finished lane. Resolve the burst where Ekko
        # actually lands, including when a root or an interception stops him.
        if lane == owner['line'] or (lane in self.kaisa_open_lanes() and
                                    any(u['line'] == lane for u in self.opponents(owner))):
            self._reline(owner, lane, pos)
        lane = owner['line']
        self._remove_all_debuff(owner)
        amount = min(.45*owner['hp_max'], max(0, state.get('ekko_lost', 0)-prior_loss)*v[2])
        overflow = self.ranged_heal(owner, owner, amount)
        if overflow > 0:
            self.ranged_shield(owner, owner, overflow*.5)
        key = ('skin_ekko', owner['_owner_token'])
        for target in self.rework_front(owner, 600, lane=lane):
            marked = bool(self.rework_state(target).get(key))
            if self.rework_ekko_strike(owner, target, v[0]) and marked:
                self.ranged_status(owner, target, 'stun', 1)
        state['ekko_phase'] = v[1]

    def rework_ekko_strike(self, owner, target, ratio):
        landed = self.rework_hit(owner, target, ratio)
        if landed:
            self.rework_ekko_ring(owner, target)
        return landed

    def rework_ekko_ring(self, owner, target):
        if self.rework_kind(owner) != 1140 or target['hp'] <= 0:
            return
        key = ('skin_ekko', owner['_owner_token'])
        marks = self.rework_state(target)
        marks[key] = (marks.get(key, 0)+1) % 3
        if marks[key]:
            return
        state = self.rework_state(owner)
        damage, shield = owner['skillB']['skills'][0][4:]
        self.rework_hit(owner, target, damage, sure=True)
        self.ranged_status(owner, target, 'weak', 1, .50 if form_c(owner)==2 else .15)
        self.ranged_shield(owner, owner, shield*self._get_damage(owner))
        self._add_buff(owner, 'fleeup', 1, 15000 if form_c(owner)==2 else 2500)
        action = getattr(self, '_skin_action', 0)
        if form_c(owner)!=1 and state.get('ekko_retreat') != action:
            state['ekko_retreat'] = action
            self._check_move(owner, False, 350)
        state['ekko_bursts'] = (state.get('ekko_bursts', 0)+1) % 3
        if not state['ekko_bursts']:
            self.ranged_cd(owner, CAPTAIN_CD, 1)

    def garen_partner(self, owner):
        if owner.get('morde_ghost'):
            return None
        state = self.rework_state(owner)
        partner = state.get('garen_guard')
        if partner is None or partner['hp'] <= 0:
            # Opening order breaks ties. Stuns and lane changes suspend a vow
            # without freeing its partner for a second knight.
            reserved = {id(ally) for knight in self._vow_knights
                        if knight is not owner and knight['hp'] > 0
                        and (ally := self.rework_state(knight).get('garen_guard')) is not None}
            partner = self.ranged_high(u for u in self.ranged_allies(owner, exclude=True)
                                       if id(u) not in reserved)
            state['garen_guard'] = partner
        # A temporary attack boost or a lane change cannot steal a living vow.
        if partner is not None and partner['line'] == owner['line']:
            return partner

    def garen_guardian(self, target):
        if target['hp'] > 0:
            return next((u for u in self._vow_knights if u is not target and u['hp'] > 0
                         and self._team_number(u) == self._team_number(target)
                         and self.garen_partner(u) is target), None)

    def garen_will(self, owner, gain):
        state = self.rework_state(owner)
        layers = min(5, state.get('garen_charge', 0) + gain)
        if owner['hp'] <= 0 or layers == state.get('garen_charge'):
            return
        state['garen_charge'] = layers
        base = state.setdefault('garen_base_hp', owner['hp_max'])
        total = int(base * owner['skillB']['skills'][0][6] * layers + .5)
        increase = total - state.get('garen_hp_bonus', 0)
        state['garen_hp_bonus'] = total
        owner['hp_max'] += increase
        owner['hp'] += increase
        owner['_vow_recovery'] = 1 + layers * owner['skillB']['skills'][0][7]

    def garen_interceptor(self, target, source):
        if not self._vow_knights or source is None or self._team_number(source) == self._team_number(target):
            return None
        owner = self.garen_guardian(target)
        return owner if owner is not None and not self._buff(owner, 'stun') else None

    def garen_control_target(self, target, source, kind=None):
        if not self._vow_knights or source is None or self._team_number(source) == self._team_number(target):
            return target
        owner = self.garen_guardian(target)
        if owner is None:
            return target
        # Resolve the transferred control once, before marks, will or cleanse.
        if not self._buff(owner, 'stun') and not self._hostile_effect_lands(source, owner):
            return None
        if self.hero(source):
            self.rework_state(owner)['villain'] = (source, self.state(owner)['serial'] + 3)
        if self._buff(owner, 'stun'):
            return target
        # A stun taken for the carry must not cut off the rest of that same cast.
        cast = self._context(source)
        if kind == 'stun' and cast is not None:
            cast.setdefault('vow_stuns', {})[id(target)] = owner
        self.garen_will(owner, 2)
        return owner

    def garen_damage(self, target, amount, source, *, direct):
        # Split settled damage once, before either shield. Only the receiving
        # knight's own mitigation applies to the transferred portion.
        if amount <= 0 or target['hp'] <= 0:
            return amount
        if direct and source is not None and self._team_number(source) != self._team_number(target):
            guard = self.garen_guardian(target)
            cast = self._context(source)
            covered = cast is not None and cast.get('vow_stuns', {}).get(id(target)) is guard
            if guard and (covered or not self._buff(guard, 'stun')):
                share = int(amount * guard['skillB']['skills'][0][4] + .5)
                if share:
                    taken = int(share * .6) if guard.get('battle_form') == 'spec1' else share
                    self._injured(guard, taken, 8, source=source, derived=True,
                                  receipt={'vow_share': taken})
                    self.garen_will(guard, 1)
                    amount -= share
        if self.rework_kind(target) == 1201:
            layers = self.rework_state(target).get('garen_charge', 0)
            # Work in percentage points so 700 at 30% reduction lands for 490.
            reduction = round(100 * target['skillB']['skills'][0][5]) * layers
            amount = int(amount * (100 - reduction) / 100)
        return amount

    def garen_shields(self, owner, rate, ally_only=False):
        for ally in (None if ally_only else owner, self.garen_partner(owner)):
            if ally is not None:
                self.ranged_shield(owner, ally, owner['hp_max'] * rate)

    def garen_verdict_target(self, owner, foes):
        villain, until = self.rework_state(owner).get('villain', (None, -1))
        if self.state(owner)['serial'] <= until and any(u is villain for u in foes):
            return villain, True
        return min((u for u in foes if self.hero(u)),
                   key=lambda u: (u['hp'], self.state(u)['index']), default=None), False

    def rework_garen(self, owner, slot, v, foes):
        if slot == 0:
            for index, target in enumerate(self.rework_front(owner, 400)):
                if self.rework_hit(owner, target, v[0], 1) and index == 0 and owner.get('battle_form') != 'spec1':
                    self.ranged_status(owner, target, 'silence', 1)
            self.garen_shields(owner, v[1] + v[2] * self.rework_state(owner).get('garen_charge', 0),
                               ally_only=owner.get('battle_form') == 'spec2')
            return True
        target, marked = self.garen_verdict_target(owner, foes)
        if target is None:
            return False
        ratio = (v[0] + v[1] * self.rework_state(owner).get('garen_charge', 0)) * (1 + v[2] if marked else 1)
        if self.rework_hit(owner, target, ratio, 3) and target['hp'] <= 0 and owner['hp'] > 0:
            self.ranged_heal(owner, owner, v[3] * owner['hp_max'])
            self.add_purify_charges(owner, 1)
            self.garen_shields(owner, v[4])
        return True

    def rework_cast(self, owner, key, skill):
        _, _, number, slot = key.split('_')
        number, slot = int(number), int(slot)
        if slot == 2:
            return False
        foes = self.six_star_lane(owner, front=True)
        if slot == 1 and number == 1097:
            if not self.rework_khazix_target(owner):
                return False
        elif slot == 1 and number == 1211:
            if not any(self.hero(u) or self.rework_wanted(u, owner) for u in self.opponents(owner)):
                return False
        elif slot == 1 and number == 1216:
            if not foes and not any(self._buff(u, 'stun') for u in self.opponents(owner)):
                return False
        elif not foes:
            return False
        values = skill['skills'][0][4:]
        if number == 1201:
            return self.rework_garen(owner, slot, values, foes)
        if number == 1211:
            self.rework_caitlyn(owner, slot, values, foes, self.six_star_row(skill))
        elif number == 1210:
            self.rework_riven(owner, slot, values, foes, self.six_star_row(skill))
        elif number == 1140:
            self.rework_ekko(owner, slot, values)
        else:
            cast = {1209:self.rework_teemo, 1215:self.rework_lee, 1097:self.rework_khazix,
                    1216:self.rework_anivia}[number]
            cast(owner, slot, values, foes)
        return True

    def rework_opening(self, unit):
        kind = self.rework_kind(unit)
        if kind == 1201:
            self.garen_partner(unit)
        elif kind == 1215:
            self.rework_lee_shields(unit)
        elif kind == 1097:
            self.rework_evolve(unit)

    def rework_shield_received(self, unit):
        if self.rework_kind(unit) == 1210:
            state = self.rework_state(unit)
            state['riven_basic'] = min(2, state.get('riven_basic', 0)+1)

    def rework_basic(self, owner, target, ctx):
        kind = self.rework_kind(owner)
        if not kind or owner['hp'] <= 0:
            return
        if kind == 1211:
            self.rework_caitlyn_count(owner, target)
            return
        state = self.rework_state(owner)
        landed = id(target) in ctx['targets']
        with self.context(owner, 'reaction') as extra:
            if kind == 1209:
                darts = state.pop('teemo_darts', 0)
                if not ctx.get('skin_blind'):
                    for _ in range(darts):
                        self.rework_hit(owner, target, owner['skillB']['skills'][0][4])
            elif kind == 1215 and state.pop('lee_basic', False) and landed:
                self.rework_hit(owner, target, owner['skillB']['skills'][0][6], 1, sure=True)
                self.ranged_heal(owner, owner, .35*(ctx.get('hp_damage', 0)+extra.get('hp_damage', 0)), lifesteal=True)
            elif kind == 1210 and state.get('riven_basic', 0):
                state['riven_basic'] -= 1
                if not ctx.get('skin_blind'):
                    for enemy in self.ranged_foes(owner, radius=420, forward=True):
                        self.rework_hit(owner, enemy, owner['skillB']['skills'][0][4], 1)
                    self.ranged_heal(owner, owner, .35*(ctx.get('hp_damage', 0)+extra.get('hp_damage', 0)), lifesteal=True)
            elif kind == 1140 and landed:
                self.rework_ekko_ring(owner, target)

    def rework_moved(self, unit, old_line, old_pos, forced):
        if (unit['line'], unit['pos']) == (old_line, old_pos):
            return
        if forced:
            self.rework_focus(unit)
        elif abs(unit['pos']-old_pos) >= 300:
            for ally in self.rework_allies(unit):
                if self.rework_kind(ally) == 1209 and form_c(ally)!=1:
                    state = self.rework_state(ally)
                    state['teemo_darts'] = min(6 if form_c(ally)==2 else 3, state.get('teemo_darts', 0)+(2 if form_c(ally)==2 else 1))

    def rework_crit_damage(self, owner):
        return max((1.45 if u.get('battle_form')=='spec2' else 1.18 for u in self.rework_allies(owner)
                    if self.rework_kind(u)==1210 and self._buff_value(u,'shield')>0),default=1)

    def rework_incoming(self, target, amount, kind, source, dot_kind):
        if source is not None and self.rework_kind(source) == 1211 and kind in (1,2,3,6,7,8) and abs(source['pos']-target['pos']) > 1000:
            amount *= 1.2
        if kind not in (1, 2, 3) or dot_kind or source is None or self._team_number(source) == self._team_number(target):
            return amount
        state = self.rework_state(target)
        if state.get('anivia_egg'):
            amount *= .50
        if self.rework_kind(target) == 1210 and target.get('battle_form')!='spec2' and self._buff_value(target,'shield') > 0:
            amount *= .80
        return amount

    def rework_lethal(self, target):
        if self.rework_kind(target) != 1216 or target.get('battle_form') == 'spec1':
            return False
        state = self.rework_state(target)
        if state.get('anivia_used'):
            return False
        state['anivia_used'] = state['anivia_egg'] = True
        target['hp'] = max(1, int(.45*target['hp_max']))
        return True

    def rework_turn(self, owner):
        kind = self.rework_kind(owner)
        if kind == 1140:
            state = self.rework_state(owner)
            state['ekko_previous'] = state.get('ekko_record')
            state['ekko_record'] = (owner['line'], owner['pos'], state.get('ekko_lost', 0))
        elif kind == 1216:
            state = self.rework_state(owner)
            if state.get('anivia_egg'):
                if not state.get('anivia_skipped'):
                    state['anivia_skipped'] = True
                    return True
                del state['anivia_egg']
                owner['hp'] = max(1, int(.60*owner['hp_max']))
                self.add_purify_charges(owner, 1)
                self.ranged_cd(owner, NORMAL_CD)
                with self.context(owner, 'reaction'):
                    for target in self.six_star_lane(owner):
                        if self.rework_hit(owner, target, owner['skillB']['skills'][0][5]):
                            self.ranged_status(owner, target, 'weak', 2, .35)
        return False

    def rework_event(self, owner, event, source, target, amount):
        kind = self.rework_kind(owner)
        if event == 'turn_end' and kind and owner['hp'] > 0:
            state = self.rework_state(owner)
            if kind == 1210 and state.get('riven_ult') and self.state(owner)['serial'] >= state['riven_ult'][0]:
                _, ratio = state.pop('riven_ult')
                with self.context(owner, 'reaction'):
                    for enemy in self.six_star_lane(owner):
                        self.rework_hit(owner, enemy, ratio*(1+.60*(1-enemy['hp']/enemy['hp_max'])), 1)
        elif event == 'damage_taken' and kind == 1140:
            state = self.rework_state(owner)
            state['ekko_lost'] = state.get('ekko_lost', 0)+amount
        elif event == 'dodge' and source and source['hp'] > 0:
            for ally in self.rework_allies(owner):
                if self.rework_kind(ally) == 1209 and form_c(ally)!=2 and self.ranged_limit(ally, 'skin_teemo_counter', 3):
                    hit, heal = ally['skillB']['skills'][0][4:]
                    with self.context(ally, 'reaction'):
                        for _ in range(1 if form_c(ally)==1 else 2):
                            self.rework_hit(ally, source, hit, sure=True)
                        self.ranged_heal(ally, owner, self._get_damage(ally)*heal)
        elif event == 'hit' and target and target['hp'] > 0 and self._buff(target, 'stun'):
            if (self._context(owner) or {}).get('skin_ice_assist'):
                return
            for ally in self.rework_allies(owner, lane=False):
                if ally is not owner and self.rework_kind(ally) == 1216 and ally.get('battle_form') != 'spec2' and not self.rework_state(ally).get('anivia_egg') and self.ranged_limit(ally, 'skin_anivia_follow', 4):
                    with self.context(ally, 'reaction') as ctx:
                        ctx['skin_ice_assist'] = True
                        self.rework_hit(ally, target, ally['skillB']['skills'][0][4])
        elif event == 'damage_dealt' and kind == 1097 and target and self.hero(target):
            self.rework_state(target).setdefault('kha_contributors', {})[owner['_owner_token']] = owner
        elif event == 'death':
            if kind == 1201:
                self.rework_state(owner).pop('garen_guard', None)
            for knight in self._vow_knights:
                if knight['hp'] > 0 and self.rework_state(knight).get('garen_guard') is owner:
                    self.garen_partner(knight)
            for kha in self.rework_state(owner).pop('kha_contributors', {}).values():
                if kha['hp'] > 0 and 2 in self.rework_state(kha).get('evolutions', ()):
                    self.ranged_cd(kha, NORMAL_CD)
                    self.ranged_heal(kha, kha, .20*kha['hp_max'])
            for caitlyn in self.a if self._team_number(owner) == 2 else self.b:
                if self.rework_kind(caitlyn) != 1211 or caitlyn['hp'] <= 0:
                    continue
                state = self.rework_state(caitlyn)
                watched = state.get('execution')
                if watched and watched[0] is owner and watched[1] == self.round_index:
                    del state['execution']
                    if (ctx := self._context(caitlyn)) and (ctx.get('skill') or {}).get('skills', [[None, None]])[0][1] == 'skin_rework_1211_1':
                        caitlyn['_ability_cd_override'] = 2
                    else:
                        self.ranged_cd(caitlyn, CAPTAIN_CD, 1)
                    for ally in self.rework_allies(caitlyn, lane=False):
                        self.ranged_heal(caitlyn, ally, .90*self._get_damage(caitlyn))
                        self._add_buff(ally, 'strong', 2, .20)
