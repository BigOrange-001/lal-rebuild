"""Battle simulation for the fourth six-star balance batch."""

from form_group_c import form_c
import copy
from combat_rules import ratio_enabled
from rune_wars_volibear_battle import blocks_shield, unstoppable



class SixStarNextBattle:
    def six_next_passive(self, unit, name):
        actions = (unit.get('skillB') or {}).get('skills', [])
        return actions[0] if actions and actions[0][:2] == ['manual_ability', f'six_next_{name}_p'] else None

    def six_next_radius(self, owner, target, radius, maximum=-1, excluded=()):
        return self.candidates(owner, 3-self._team_number(owner), target['line'],
                               target['pos'], radius, maximum, excluded=excluded)

    def six_next_heal(self, owner, amount):
        if owner['hp'] > 0 and amount > 0:
            self._injured(owner, int(amount), 4, source=owner, fixed_recovery=True)

    def six_next_stack_shield(self, owner, key, amount):
        if amount <= 0 or owner['hp'] <= 0 or blocks_shield(self, owner):
            return
        if self._buff(owner, 'evil'):
            self._remove_buff(owner, 'evil')
            return
        from abyss_equip_passives import amplify_shield
        from battle_engine import _Buff
        if ratio_enabled(self._combat_rules):
            amount *= self._precision_recovery(owner)
        shield = owner['_buffs'].setdefault(key, _Buff('shield', 2, 0, owner))
        shield.round = 2
        shield.value += int(amplify_shield(owner, 'shield', amount))

    def six_next_raw(self, owner, target, amount, kind, defense_base=None, *, no_crit=False):
        if owner['hp'] > 0 and target['hp'] > 0 and amount > 0:
            if kind == 3:
                amount /= self._real_damage_rate
            self._native_damage(owner, target, 1, kind, raw_override=amount, defense_base=defense_base, no_crit=no_crit)

    # Aurelion Sol's chain lightning, every star (client Avatar.aoxingChain106): no range
    # limit, crosses lanes, at most five targets, a lone enemy takes three times the first bolt.
    AOXING_CHAIN_MAX = 5
    AOXING_CHAIN_SOLO = 3

    def aoxing_chain_targets(self, owner):
        """Nearest enemy in his lane (else the nearest lane), then the unhit enemy nearest the last."""
        pool = self.opponents(owner)
        targets = []
        lane, at = owner['line'], owner['pos']
        while len(targets) < self.AOXING_CHAIN_MAX:
            left = [u for u in pool if all(u is not hit for hit in targets)]
            if not left:
                break
            target = min(left, key=lambda u: (abs(u['line']-lane), abs(u['pos']-at), self.state(u)['index']))
            targets.append(target)
            lane, at = target['line'], target['pos']
        return targets

    def aoxing_chain(self, owner, first, bounce, strike):
        """strike(target, ratio) -> landed; returns True when an enemy hero was hit."""
        targets = self.aoxing_chain_targets(owner)
        hero = False
        for i, target in enumerate(targets):
            ratio = bounce if i else first*(self.AOXING_CHAIN_SOLO if len(targets) == 1 else 1)
            if strike(target, ratio) and self.hero(target):
                hero = True
        return hero

    def six_next_lightning(self, owner, action):
        def strike(target, ratio):
            if target['hp'] > 0 and owner['hp'] > 0:
                self._native_damage(owner, target, ratio, 2)
            return False
        self.aoxing_chain(owner, action[4], action[5], strike)

    def six_next_copy_normal(self, clone, owner):
        clone.update(skill=copy.deepcopy(owner.get('skill')), skillB=None, leader_skill=None,
                     book_skill=None, manualActionTypeOverride=1)

    def six_next_execute(self, owner, kind, skill):
        a = skill['skills'][0]
        state = self.state(owner)
        foes = self.six_star_lane(owner)
        defenses = self._get_de_ph(owner)+self._get_de_ma(owner)
        if kind == 'six_next_graves_n':
            targets = self.six_star_lane(owner, 600)
            if not targets or not self.dash(owner, targets[0]):
                return False
            state['next_graves_basic'] = state.get('next_graves_basic',0)+a[5]
            if a[4]: self._add_manual_battle_stack(owner,'defense',a[4],-1)
            self._basic_attack(owner, targets[0])
        elif kind == 'six_next_shyvana_c':
            targets = self.opponents(owner) if state.get('next_dragon') else foes
            for target in targets:
                self._native_damage(owner, target, a[4], 2)
                if target['hp'] > 0:
                    self._add_manual_skill_dot(target, f'next_dragon_{state["index"]}', 'burn',
                                               self._get_damage(owner)*a[5], 0, 3, owner, 2, False)
            return bool(targets)
        elif kind == 'six_next_riven_n':
            targets = self.six_star_lane(owner, 450)
            if not targets or not self.dash(owner, targets[0]):
                return False
            primary = targets[0]
            stage = state.get('riven_step', 0) % 3
            state['riven_step'] = (stage+1) % 3
            self._context(owner)['six_next_leech'] = a[7]
            for target in [primary, *self.six_next_radius(owner, primary, 200, 2, (primary,))]:
                self._native_damage(owner, target, a[4+stage], 1)
                if stage == 2 and target['hp'] > 0:
                    self.control(owner, target, 'stun', 1)
            if stage == 1 and a[8]:
                self._add_buff(owner, 'shield', 2, self._get_damage(owner)*a[8], source=owner)
        elif kind == 'six_next_riven_c':
            self._add_buff(owner, 'strong', 2, a[6], source=owner)
            self._add_buff(owner, 'shield', 2, owner['hp_max']*a[7], source=owner)
            for target in foes:
                ratio = a[4]+(a[5]-a[4])*(1-target['hp']/target['hp_max'])
                self._native_damage(owner, target, ratio, 1)
            state['riven_step'] = 2
            return bool(foes)
        elif kind == 'six_next_sivir_p':
            if self._buff(owner, 'purify'):
                return False
            self._add_buff(owner, 'purify', 1, 1)
        elif kind == 'six_next_diana_n':
            guard = owner.get('battle_form') == 'spec2'
            targets = [] if guard else self.six_star_lane(owner, abs(skill['pl'][2]))
            if not guard and not targets:
                return False
            shield = owner['hp_max']*a[4]+defenses*a[5]
            self._add_buff(owner, 'shield', 2, shield, source=owner)
            if guard: return True
            hits = 0
            for target in targets:
                # Diana's damage comes from her defenses, so the target's defense is measured against them.
                self.six_next_raw(owner, target, shield*a[6], 2, defenses)
                hits += bool(self._ability_last_hit)
            if hits >= 3:
                self.six_next_stack_shield(owner, 'next_diana_shield', shield)
            return True
        elif kind == 'six_next_diana_c':
            if not foes:
                return False
            team = self._team_number(owner)
            if not self.dash(owner,foes[0]): return False
            anchor = owner['pos'] + (-200 if team == 1 else 200)
            hits = 1
            for target in foes:
                if unstoppable(self, target):
                    continue
                start = target['pos']
                self._reline(target, owner['line'], anchor, forced=True)
                hits += abs(target['pos']-start) >= 100
            for _ in range(hits):
                for target in foes:
                    self.six_next_raw(owner, target, defenses*a[4], 2, defenses)
        elif kind == 'six_next_karthus_c':
            if state.get('next_requiem') or not self.opponents(owner):
                return False
            state['next_requiem'] = a[4]
        elif kind == 'six_next_aoxing_n':
            if state.get('next_storm') or not self.opponents(owner):
                return False
            if state.get('next_charge', 0) >= (2 if form_c(owner)==2 else 5):
                state['next_storm'] = a
            else:
                self.six_next_lightning(owner, a[:4]+[a[4]*.6, a[5]*.6] if form_c(owner)==2 else a)
                state['next_charge'] = state.get('next_charge', 0)+1
        elif kind == 'six_next_aoxing_c':
            if state.get('next_charge', 0) < (2 if form_c(owner)==2 else 5):
                state['next_charge'] = state.get('next_charge', 0)+1
            elif (owner.get('skill') or {}).get('skills'):
                for _ in range(3):
                    self.six_next_lightning(owner, owner['skill']['skills'][0])
        elif kind == 'six_next_aoxing_p':
            for target in self.opponents(owner):
                self.six_next_raw(owner, target, target['hp']*a[4], 3)
                self.control(owner, target, 'stun', 1)
        elif kind == 'six_next_leblanc_n':
            targets = self.six_star_lane(owner, 1500)
            if not targets:
                return False
            target = targets[0]
            token = owner.get('summon_owner_token')
            mark_owner = next((u for u in owner.get('_team', []) if token and u.get('_owner_token')==token), owner)
            if self.marked(mark_owner, target, 'next_mirror'):
                self.state(target).pop(('mark', 'next_mirror', self.state(mark_owner)['index']), None)
                self._native_damage(owner, target, a[5]/self._real_damage_rate, 3)
                if form_c(mark_owner)!=2: self.control(owner, target, 'silence', 1)
            else:
                self._native_damage(owner, target, a[4], 2)
                if self._ability_last_hit:
                    self.mark(mark_owner, target, 'next_mirror', 2)
        elif kind in ('six_next_baron_n', 'six_next_baron_c'):
            if kind.endswith('_c'):
                self._context(owner)['baron_captain'] = True
                for target in foes:
                    self._native_damage(owner, target, a[4], 2)
                    if target['hp'] > 0:
                        self._add_buff(target, 'curse', 2, source=owner)
                self._add_buff(owner, 'shield', 2, owner['hp_max']*a[5], source=owner)
            else:
                if form_c(owner)==1:
                    foes=sorted((u for u in foes if self.hero(u)),key=lambda u:-u['hp_max'])[:1]
                for target in foes:
                    cursed = self._buff(target, 'curse')
                    self._add_buff(target, 'curse', 2, source=owner)
                    self._native_damage(owner, target, a[4], 2)
                    if cursed and cursed.source is owner and self._ability_last_hit:
                        self.six_next_heal(owner, self._get_damage(owner)*a[5])
            return bool(foes)
        elif kind == 'six_next_maokai_n':
            targets = self.six_star_lane(owner, 1500, front=True)
            if not targets or owner.get('battle_form') != 'spec1' and not self.dash(owner, targets[0]):
                return False
            primary = targets[0]
            nearby = self.six_next_radius(owner, primary, 300)
            self._native_damage(owner, primary, a[4], 2)
            self.control(owner, primary, 'stun', 1)
            for target in nearby:
                self.six_next_raw(owner, target, owner['hp_max']*a[5], 2, no_crit=True)
                if target['hp'] > 0:
                    if owner.get('battle_form') != 'spec1':
                        self._check_move(target, False, 400, forced=True)
                    self.control(owner, target, 'weak', 2, a[6]/(1-a[6]))
        elif kind == 'six_next_maokai_c':
            for lane in sorted({u['line'] for u in self.opponents(owner)}):
                targets = self.candidates(owner, 3-self._team_number(owner), lane, owner['pos'],
                                          self._LINE_POS, 1, order='front')
                if targets:
                    self.control(owner, targets[0], 'stun', 2)
                    self.six_next_raw(owner, targets[0], owner['hp_max']*a[4], 2, no_crit=True)
        else:
            return False
        return True

    def six_next_rage(self, owner):
        if not self.six_next_passive(owner, 'shyvana') or owner['hp'] <= 0:
            return
        state = self.state(owner)
        if state.get('next_dragon'):
            return
        state['next_rage'] = state.get('next_rage', 0)+5
        if state['next_rage'] >= (150 if owner.get('battle_form')=='spec2' else 100):
            state['next_dragon'] = True
            self._remove_all_debuff(owner)
            owner['hp_max'] = int(owner['hp_max']*(1.45 if owner.get('battle_form')=='spec1' else 2))
            owner['hp'] = owner['hp_max']
            for key, factor in (('ap', 1.6), ('de_ph', 1.5), ('de_ma', 1.5)):
                if key != 'ap' and owner.get('battle_form')=='spec1': continue
                owner[key] = int(owner[key]*factor)

    def six_next_spawn_mirror(self, owner, dodger, passive):
        generation = dodger.get('next_mirror_generation', 0)
        if form_c(owner)==1 or generation >= int(passive[6]):
            return
        clone = self._spawn_summon(owner, owner['aid'], passive[4], 4 if form_c(owner)==2 else 3, position_anchor=dodger, action_type=1)
        if clone is None:
            return
        self.six_next_copy_normal(clone, owner)
        clone['next_mirror_generation'] = generation + 1
        self.six_next_register_mirror(owner, clone)

    def six_next_register_mirror(self, owner, clone, captain=False):
        state = self.state(owner)
        living = [u for u in state.get('next_mirrors', []) if u['hp'] > 0]
        if captain:
            previous = next((u for u in living if u.get('next_mirror_captain')), None)
            if previous is not None:
                living = [u for u in living if u is not previous]
                previous['hp'] = 0
                self.death(previous)
            clone['next_mirror_captain'] = True
        passive = self.six_next_passive(owner, 'leblanc')
        limit = int(passive[5]) if passive else 8
        if len(living) >= limit:
            old = living.pop(0)
            old['hp'] = 0
            self.death(old)
        living.append(clone)
        state['next_mirrors'] = living

    def six_next_event(self, owner, event, target):
        if owner['hp'] <= 0 or event not in ('turn_start', 'dodge', 'basic_attack'):
            return
        state = self.state(owner)
        if event == 'turn_start' and (passive := self.six_next_passive(owner, 'baron')):
            keys = ('hp_max', 'ap', 'de_ph', 'de_ma')
            base = state.setdefault('next_baron_base', {key: owner[key] for key in keys})
            if 'baron_entry_hp' in state:
                base['hp_max'] = state['baron_entry_hp']
            scale = sum(bool(self._buff(u, 'curse')) for u in self.six_star_lane(owner))*passive[4]
            for key in keys:
                owner[key] += int(base[key]*scale)
            owner['hp'] += int(base['hp_max']*scale)
        if event == 'dodge':
            mirror_owner = owner
            if owner.get('next_mirror_generation'):
                token = owner.get('summon_owner_token')
                mirror_owner = next((u for u in owner.get('_team', []) if u.get('_owner_token') == token), None)
            if mirror_owner is not None and (passive := self.six_next_passive(mirror_owner, 'leblanc')):
                self.six_next_spawn_mirror(mirror_owner, owner, passive)
        if event != 'basic_attack' or target is None:
            return
        if passive := self.six_next_passive(owner, 'maokai'):
            if owner.get('battle_form') == 'spec2':
                for foe in self.ranged_foes(owner, target, 350):
                    self.six_next_raw(owner, foe, owner['hp_max']*passive[4], 2, no_crit=True)
            else:
                self.six_next_heal(owner, owner['hp_max']*passive[4])
                if owner.get('battle_form') == 'spec1':
                    ally = self.ranged_low([u for u in self.ranged_allies(owner) if u is not owner
                                            and self.hero(u) and abs(u['pos']-owner['pos']) <= 500])
                    if ally: self.ranged_heal(owner, ally, owner['hp_max']*.2)
        if owner.get('battle_form') != 'spec1' and (passive := self.six_next_passive(owner, 'sivir')):
            captain = owner.get('leader_skill')
            if captain is None:
                avatar = self._config.get('avatar', {}).get(owner['aid'], {})
                slots = avatar.get('pl', [])
                definition = self._config.get('skill', {}).get(slots[11], {}) if len(slots) > 11 else {}
                actions = definition.get('skill', [])
            else:
                actions = captain.get('skills', [])
            ricochet = next((step for step in actions if step[0] == 'ricochet_bursts'), None)
            if ricochet:
                with self.context(owner, 'passive') as ctx:
                    ctx['six_next_leech'] = passive[4]
                    visited = [target]
                    radius = self._skill_area_radius(ricochet[3])
                    for ratio in ricochet[2][1:3]:
                        targets = self.six_next_radius(owner, target, radius, 1, visited)
                        if not targets:
                            targets = self.six_next_radius(owner, target, radius, 1, (target,))
                        if not targets:
                            break
                        target = targets[0]
                        visited.append(target)
                        self._native_damage(owner, target, ratio, ricochet[4])

    def six_next_stun(self, target):
        for ally in self.opponents(target):
            if (ally['line'] != target['line'] or self._buff(ally, 'camille_wild')
                    or not (passive := self.six_next_passive(ally, 'lux'))):
                continue
            state = self.state(ally)
            if state.get('next_lux_round') != self.round_index:
                state.update(next_lux_round=self.round_index, next_lux_count=0)
            if state['next_lux_count'] >= (2 if ally.get('battle_form') == 'spec2' else 3):
                continue
            state['next_lux_count'] += 1
            for friend in self.candidates(ally, self._team_number(ally), ally['line'],
                                          ally['pos'], self._LINE_POS, -1):
                self._add_buff(friend, 'shield', 2, self._get_damage(ally)*passive[4], source=ally)

    def six_next_interrupt(self, unit):
        state = self.state(unit)
        state.pop('next_requiem', None)
        state.pop('janna_channel', None)
        if state.pop('next_storm', None):
            state.pop('next_charge', None)

    def six_next_channel_turn(self, owner):
        state = self.state(owner)
        if self._buff(owner, 'stun') or self._buff(owner, 'silence') or self._buff(owner, 'camille_wild'):
            self.six_next_interrupt(owner)
            return False
        if state.get('janna_channel'):
            with self.context(owner, 'active'):
                self.janna_pulse(owner, state['janna_channel'])
            return True
        requiem = state.pop('next_requiem', None)
        storm = state.get('next_storm')
        if not requiem and not storm:
            return False
        with self.context(owner, 'active'):
            if requiem:
                for target in self.opponents(owner):
                    self._native_damage(owner, target, requiem, 2)
            else:
                for _ in range((3, 1, 6)[form_c(owner)]):
                    if state.get('next_storm'):
                        self.six_next_lightning(owner, storm)
        return bool(requiem)

    def six_next_last_cast(self, owner):
        state = self.state(owner)
        if owner.get('morde_ghost') or not self.six_next_passive(owner, 'karthus') or state.get('next_last_cast') or not owner.get('skill'):
            return
        allies = owner.get('_team', [])
        if not any(u is not owner and u['hp']>0 and self.hero(u) for u in allies):
            return
        state['next_last_cast'] = True
        self.six_next_interrupt(owner)
        owner['hp'] = 1
        try:
            for _ in range(3 if form_c(owner)==2 else 2):
                if owner['hp'] > 0:
                    self._apply_native_skill(owner, self.opponents(owner), 'skill')
        finally:
            owner['hp'] = 0

    def six_next_command_void(self, owner, target):
        for unit in owner.get('_team', []):
            if (unit['hp'] <= 0 or target['hp'] <= 0 or unit['line'] != owner['line']
                    or unit['aid'] != 'A_2904002_5' or not self._buff(unit, 'summon')
                    or self._buff(unit, 'stun') or self._buff(unit, 'silence')):
                continue
            with self.context(unit, 'active', unit.get('skill')):
                for step in (unit.get('skill') or {}).get('skills', []):
                    if step[0] == 'burn':
                        self._add_buff(target, 'burn', step[2], self._get_damage(unit)*step[1], source=unit)
                    elif step[0] == 'poison':
                        self._native_damage(unit, target, step[1], step[2])
                        if target['hp'] > 0:
                            self._add_buff(target, 'poison', step[4], self._get_damage(unit)*step[3], source=unit)

    def six_next_after_damage(self, source, target, kind, lost, taken, dot_kind, ctx):
        if taken <= 0 or kind in (0,4,5):
            return
        direct = 1 <= kind <= 3 and not dot_kind
        if source and self._team_number(source) != self._team_number(target):
            source_wild = self._buff(source, 'camille_wild') is not None
            if not source_wild:
                if demon := self.demon_state(source):
                    demon['dealt'] = True
                self.six_next_rage(source)
            if direct and not self._buff(target, 'camille_wild'):
                self.six_next_rage(target)
                self.demon_hurt(target)
                if self.six_next_passive(target, 'graves') and target['hp'] > 0:
                    state = self.state(target)
                    state['next_graves_hits'] = (state.get('next_graves_hits', 0)+1) % 3
                    if not state['next_graves_hits']:
                        self._tick_slot_cd(target, '_skill_cd')
            if ctx and not source_wild:
                leech = ctx.get('six_next_leech', 0)
                if (passive := self.six_next_passive(source, 'sivir')) and (
                        ctx['kind'] == 'basic' or ctx.get('skill') is source.get('leader_skill')):
                    leech = max(leech, passive[4])
                if direct and ctx['kind']=='active' and ctx.get('baron_captain'):
                    leech = max(leech, .7)
                self.six_next_heal(source, lost*leech)
                # Diana's basic attack is magic: guard re-entry instead of filtering by channel.
                if (direct and ctx['kind']=='basic' and not ctx.get('six_derived')
                        and not ctx.get('six_next_lunar')
                        and (passive := self.six_next_passive(source, 'diana'))):
                    if not ctx.get('lunar_cooldown'):
                        self._tick_slot_cd(source,'_skill_cd')
                        ctx['lunar_cooldown'] = True
                    ctx['six_next_lunar'] = True
                    try:
                        defenses = self._get_de_ph(source)+self._get_de_ma(source)
                        self.six_next_raw(source, target, defenses*passive[4], 2, defenses)
                    finally:
                        ctx['six_next_lunar'] = False
                if direct and ctx['kind'] in ('basic','active') and self.six_next_passive(source, 'malzahar'):
                    if ctx['kind']=='basic' and target['hp']>0:
                        self.control(source, target, 'silence', 1)
                    self.six_next_command_void(source, target)
        if lost and (kind==7 or dot_kind=='burn'):
            for dragon in self.opponents(target):
                if (not self._buff(dragon, 'camille_wild') and self.state(dragon).get('next_dragon')
                        and (passive := self.six_next_passive(dragon, 'shyvana'))):
                    self.six_next_stack_shield(dragon, 'next_dragon_shield', lost*passive[4])
