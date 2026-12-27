"""Battle simulation for six-star fighter/juggernaut reworks (Batch A)."""

from form_group_c import form_c
from battle_engine import _to_int
from new_skin_bonds_104 import mechanic_value
from six_star_followup_battle_105 import percent_debuff

FTA_ACTIONS = frozenset((
    'six_fta_trynd_n', 'six_fta_trynd_c',
    'six_fta_jayce_n', 'six_fta_jayce_c',
    'six_fta_renekton_n', 'six_fta_renekton_c',
    'six_fta_aatrox_n', 'six_fta_aatrox_c',
    'six_fta_illaoi_n', 'six_fta_illaoi_c',
))


class SixStarFtaBattle:
    """Battle state and combat hooks for the five Batch A heroes."""

    def six_fta_passive(self, unit, name):
        actions = (unit.get('skillB') or {}).get('skills') or []
        return actions[0] if actions and actions[0][:2] == ['manual_ability', f'six_fta_{name}_p'] else None

    def six_fta_init_unit(self, unit):
        st = self.state(unit)
        if self.six_fta_passive(unit, 'jayce'):
            st.setdefault('jayce_hammer', False)
        if self.six_fta_passive(unit, 'renekton'):
            st.setdefault('renek_rage', 50 if unit.get('battle_form')=='spec1' else 0)
        if self.six_fta_passive(unit, 'illaoi'):
            st.setdefault('illaoi_tentacles', {unit['line']: 1})
            st.setdefault('illaoi_temp_entries', {})

    def six_fta_heal(self, owner, amount):
        if owner.get('hp', 0) > 0 and amount > 0:
            self._injured(owner, int(amount), 4, source=owner, fixed_recovery=True)

    def six_fta_lane_allies(self, owner):
        roster = self.a if self._team_number(owner) == 1 else self.b
        return [u for u in roster if u.get('hp', 0) > 0 and u['line'] == owner['line']]

    def six_fta_group(self, owner, primary, radius, max_total=3):
        extra = self.six_next_radius(owner, primary, radius, max(0, max_total - 1), (primary,))
        return [primary, *extra][:max_total]

    def six_fta_renek_gain(self, owner, amount):
        if owner.get('hp', 0) <= 0 or amount <= 0:
            return 0
        st = self.state(owner)
        before = st.get('renek_rage', 0)
        st['renek_rage'] = min(100, before + int(amount))
        return st['renek_rage'] - before

    def six_fta_renek_enemy_sustain(self, enemy_unit):
        if enemy_unit is None or enemy_unit.get('hp', 0) <= 0:
            return
        for renek in self.opponents(enemy_unit):
            if (renek.get('battle_form')=='spec1' or renek.get('hp', 0) <= 0 or renek['line'] != enemy_unit['line']
                    or self._buff(renek, 'camille_wild')):
                continue
            passive = self.six_fta_passive(renek, 'renekton')
            if not passive:
                continue
            st = self.state(renek)
            if st.get('renek_feed_round') != self.round_index:
                st['renek_feed_round'] = self.round_index
                st['renek_feed_gained'] = 0
            cap = int(passive[6]) if len(passive) > 6 else 45
            step = int(passive[5]) if len(passive) > 5 else 15
            gain = min(step, max(0, cap - st['renek_feed_gained']))
            if gain > 0:
                st['renek_feed_gained'] += gain
                self.six_fta_renek_gain(renek, gain)

    def six_fta_aatrox_stack(self, owner):
        st = self.state(owner)
        if st.get('aatrox_blade_ready'):
            return
        stacks = st.get('aatrox_stacks', 0) + 1
        period = max(1, 3 - int(mechanic_value(self._config, owner, 'aatrox_blade_period_reduction', 0)))
        if stacks >= period:
            st['aatrox_stacks'] = 0
            st['aatrox_blade_ready'] = True
        else:
            st['aatrox_stacks'] = stacks

    def six_fta_illaoi_tentacles(self, owner):
        self.six_fta_init_unit(owner)
        st = self.state(owner)
        line = owner['line']
        entries = st.setdefault('illaoi_temp_entries', {})
        entries[line] = [(until, count) for until, count in entries.get(line, ()) if until >= st['serial']]
        return st.get('illaoi_tentacles', {}).get(line, 0) + sum(count for _, count in entries[line])

    def six_fta_illaoi_slam(self, owner, targets, ratio):
        if owner.get('hp', 0) <= 0 or not targets:
            return False
        hit_hero = False
        for foe in targets:
            if owner.get('hp', 0) <= 0:
                break
            if foe.get('hp', 0) <= 0:
                continue
            self._native_damage(owner, foe, ratio, 1)
            if self._ability_last_hit and self.hero(foe):
                hit_hero = True
        if hit_hero and owner.get('hp', 0) > 0:
            passive = self.six_fta_passive(owner, 'illaoi')
            heal_ratio = passive[4] if passive else .06
            st = self.state(owner)
            ctx = self._context(owner)
            procs = ctx.get('illaoi_heal_procs', 0) if ctx else 0
            if procs < 3:
                if ctx is not None:
                    ctx['illaoi_heal_procs'] = procs + 1
                self.six_fta_heal(owner, max(0, owner['hp_max'] - owner['hp']) * heal_ratio)
        return hit_hero

    def six_fta_execute(self, owner, kind, skill):
        a = skill['skills'][0]
        st = self.state(owner)
        ctx = self._context(owner)
        if kind == 'six_fta_trynd_n':
            foes = self.six_star_lane(owner, abs(skill['pl'][2]), front=True)
            if not foes:
                return False
            if owner.get('battle_form')!='spec1' and owner['hp'] > owner['hp_max'] * .5:
                owner['hp'] -= int(owner['hp'] * (.30 if owner.get("battle_form")=="spec2" else .15))
            if not self.dash(owner, foes[0]):
                return True
            targets = self.six_fta_group(owner, foes[0], 250, 3)
            if ctx is not None:
                ctx['fta_trynd_spinning'] = True
                ctx['fta_trynd_spin_crits'] = set()
                ctx['fta_trynd_heal'] = a[5]
            try:
                for foe in targets:
                    if owner['hp'] > 0 and foe['hp'] > 0:
                        self._native_damage(owner, foe, a[4], 1)
            finally:
                if ctx is not None:
                    ctx.pop('fta_trynd_spinning', None)
            crits = len(ctx.get('fta_trynd_spin_crits', ())) if ctx else 0
            base_cd = int((skill.get('pl') or [0, 3])[1])
            new_cd = base_cd if owner.get("battle_form")=="spec1" else max(0, base_cd - min(2, crits))
            owner['_ability_cd_override'] = new_cd
            owner['_skill_cd'] = new_cd
            return True

        if kind == 'six_fta_trynd_c':
            self._remove_all_debuff(owner)
            self._add_buff(owner, 'strong', 2, a[7], source=owner)
            self._add_buff(owner, 'critup', 2, a[8], source=owner)
            st['fta_trynd_undying'] = dict(
                left=2, stacks=0, base_ratio=a[4], stack_ratio=a[5],
                heal_ratio=a[6], effect=a[3],
            )
            return True

        if kind == 'six_fta_jayce_n':
            foes = self.six_star_lane(owner, abs(skill['pl'][2]), front=True)
            if not foes:
                return False
            primary = foes[0]
            passive = self.six_fta_passive(owner, 'jayce')
            if not st.get('jayce_hammer'):
                self.six_fta_jayce_cannon(owner, primary, a)
                if owner['hp'] > 0:
                    st['jayce_hammer'] = True
                    if not passive:
                        return True
                    mult = 1 + st.pop('jayce_shield_bonus', 0)
                    self._add_buff(owner, 'shield', 2, owner['hp_max'] * passive[4] * mult, source=owner)
                    self._add_buff(owner, 'steel', 2, passive[5], source=owner)
            else:
                if not self.dash(owner, primary):
                    return False
                self.six_fta_jayce_hammer(owner, primary, a)
                if owner['hp'] > 0:
                    st['jayce_hammer'] = False
                    if not passive:
                        return True
                    self._check_move(owner, False, 250)
                    mult = 1 + st.pop('jayce_gate_bonus', 0)
                    for ally in self.six_fta_lane_allies(owner):
                        self._add_buff(ally, 'strong', 2, passive[6] * mult, source=owner)
                        self._add_buff(ally, 'hitup', 2, int(round(passive[7] * mult)), source=owner)
            return True

        if kind == 'six_fta_jayce_c':
            foes = self.six_star_lane(owner, abs(skill['pl'][2]), front=True)
            if not foes:
                return False
            self.six_fta_jayce_cannon(owner, foes[0], a)
            if owner['hp'] > 0:
                front = next(iter(self.six_star_lane(owner, abs(skill['pl'][2]), front=True)), None)
                rooted = self._rooted(owner) or st.get('root')
                if front and (abs(owner['pos'] - front['pos']) <= 350 if rooted else self.dash(owner, front)):
                    self.six_fta_jayce_hammer(owner, front, a)
                if self._skill_motion_interrupted(owner):
                    return True
                if owner['hp'] > 0:
                    st['jayce_shield_bonus'] = a[8]
                    st['jayce_gate_bonus'] = a[8]
            return True

        if kind == 'six_fta_renekton_n':
            foes = self.six_star_lane(owner, abs(skill['pl'][2]), front=True)
            if not foes or not self.dash(owner, foes[0]):
                return False
            primary = foes[0]
            targets = self.six_fta_group(owner, primary, 250, 3)
            rage = st.get('renek_rage', 0)
            empowered = rage >= 50
            if empowered:
                st['renek_rage'] = rage - 50
            ratio = a[5] if empowered else a[4]
            stacks = st.pop('renek_fury_stacks', 0)
            if stacks:
                ratio *= 1 + stacks * self.six_fta_passive(owner, 'renekton')[7]
            for foe in targets:
                if owner['hp'] <= 0 or foe['hp'] <= 0:
                    continue
                if empowered and owner.get('battle_form')!='spec2':
                    self.six_fta_break_shield(owner, foe)
                self._native_damage(owner, foe, ratio, 1)
                if self._ability_last_hit and foe['hp'] > 0:
                    if empowered:
                        for _ in range(0 if owner.get('battle_form')=='spec2' else 2):
                            self.control(owner, foe, 'curse', 1)
                        self.control(owner, foe, 'sunder', 2, percent_debuff(a[7]))
                    if owner.get('battle_form')!='spec1' and foe is primary:
                        self.control(owner, foe, 'stun', 1)
            if empowered and owner.get('battle_form')=='spec2':
                self.six_fta_heal(owner,owner['hp_max']*.25)
                self._add_buff(owner,'shield',2,int(.35*owner['hp_max']),source=owner)
            else:
                self.six_fta_heal(owner,owner['hp_max']*a[6])
            return True

        if kind == 'six_fta_renekton_c':
            self.six_fta_renek_gain(owner, 50)
            old_dom = st.pop('renek_dominus', None)
            if old_dom:
                owner['hp_max'] = max(1, owner['hp_max'] - old_dom['bonus_hp'])
                owner['hp'] = min(owner['hp'], owner['hp_max'])
            bonus_hp = _to_int(owner['hp_max'] * a[4])
            owner['hp_max'] += bonus_hp
            owner['hp'] = min(owner['hp_max'], owner['hp'] + bonus_hp)
            st['renek_dominus'] = dict(
                end_serial=st['serial'] + 3, bonus_hp=bonus_hp,
                burn_ratio=a[5], curse_amp=a[6], effect=a[3],
            )
            return True

        if kind == 'six_fta_aatrox_n':
            foes = self.six_star_lane(owner, abs(skill['pl'][2]), front=True)
            if not foes or not self.dash(owner, foes[0]):
                return False
            primary = foes[0]
            before_hp = ctx.get('hp_damage', 0) if ctx else 0
            for wave in range(2 if owner.get('battle_form')=='spec2' else 3):
                if owner['hp'] <= 0:
                    break
                wave_targets = self.six_star_lane(owner, 300, forward=True)[:3]
                ratio = a[4] if wave < 2 else a[5]
                for foe in wave_targets:
                    if owner['hp'] <= 0 or foe['hp'] <= 0:
                        continue
                    self._native_damage(owner, foe, ratio, 1)
                    if self._ability_last_hit and foe['hp'] > 0:
                        if wave < 2:
                            self._check_move(foe, True, 200 if owner.get("battle_form")=="spec1" else 100, forced=True)
                        elif owner.get("battle_form")!="spec1" and foe is primary:
                            self.control(owner, primary, 'stun', 1)
            dealt = max(0, (ctx.get('hp_damage', 0) if ctx else 0) - before_hp)
            if dealt > 0 and owner['hp'] > 0:
                self.six_fta_heal(owner, dealt * a[6])
            return True

        if kind == 'six_fta_aatrox_c':
            effect = ctx['effect_factor'] if ctx else 1
            st['aatrox_world_ender'] = dict(
                attack=a[4] * effect, defense=a[5] * effect,
                end_serial=st['serial'] + 2, heal_amp=a[6],
                reset_heal=a[7], extensions=0,
            )
            return True

        if kind == 'six_fta_illaoi_n':
            self.six_fta_init_unit(owner)
            foes = self.six_star_lane(owner, abs(skill['pl'][2]), front=True)
            if not foes:
                return False
            primary = foes[0]
            self.mark(owner, primary, 'fta_illaoi_soul', 4 if form_c(owner)==1 else 2)
            if a[5]: self.control(owner, primary, 'sunder', 4 if form_c(owner)==1 else 2, percent_debuff(a[5]))
            self.six_fta_illaoi_slam(owner, self.six_fta_group(owner, primary, 250, 3), a[4])
            return True

        if kind == 'six_fta_illaoi_c':
            self.six_fta_init_unit(owner)
            foes = self.six_star_lane(owner, abs(skill['pl'][2]), front=True)
            if not foes or not self.dash(owner, foes[0]):
                return False
            heroes_hit = 0
            for foe in self.six_star_lane(owner, 300, forward=True)[:3]:
                if owner['hp'] <= 0 or foe['hp'] <= 0:
                    continue
                self._native_damage(owner, foe, a[4], 1)
                if self._ability_last_hit and self.hero(foe):
                    heroes_hit += 1
            if heroes_hit:
                temporary = st.setdefault('illaoi_temp_entries', {})
                temporary.setdefault(owner['line'], []).append((st['serial'] + 2, heroes_hit))
            total = self.six_fta_illaoi_tentacles(owner)
            for idx in range(total):
                if owner['hp'] <= 0:
                    break
                slam_targets = self.six_star_lane(owner, 300, forward=True)[:3]
                if not slam_targets:
                    break
                slam_ratio = a[5] if idx == 0 else a[5] * a[6]
                self.six_fta_illaoi_slam(owner, slam_targets, slam_ratio)
            return True

        return False

    def six_fta_jayce_cannon(self, owner, primary, action):
        for foe in self.six_fta_group(owner, primary, 280):
            if owner['hp'] <= 0:
                break
            self._native_damage(owner, foe, action[4], 1)
            if self._ability_last_hit and action[5] > 0:
                self.control(owner, foe, 'sunder', 2, percent_debuff(action[5]))

    def six_fta_jayce_hammer(self, owner, primary, action):
        for foe in self.six_fta_group(owner, primary, 250):
            if owner['hp'] <= 0:
                break
            self._native_damage(owner, foe, action[6], 1, no_crit_raw=owner['hp_max'] * action[7])
            if self._ability_last_hit and foe['hp'] > 0:
                self._check_move(foe, False, 250, forced=True)

    def six_fta_break_shield(self, owner, target):
        if self._buff_value(target, 'shield') > 0:
            self._remove_buff(target, 'shield')
            self._emit_mod_event(target, 'shield_break', owner, target)

    def six_fta_attack_bonus(self, unit, value):
        passive = self.six_fta_passive(unit, 'trynd')
        if passive is None or not unit.get('hp_max'):
            return value
        missing_pct = max(0.0, 1.0 - max(0, unit.get('hp', 0)) / unit['hp_max']) * 100.0
        bonus = min(passive[5], missing_pct * passive[4])
        return _to_int(value * (1.0 + bonus))

    def six_fta_crit_bonus(self, unit):
        passive = self.six_fta_passive(unit, 'trynd')
        if passive is None or not unit.get('hp_max'):
            return 0
        missing_pct = max(0.0, 1.0 - max(0, unit.get('hp', 0)) / unit['hp_max']) * 100.0
        return _to_int(min(passive[7], missing_pct * passive[6]))

    def six_fta_range(self, unit):
        if self.six_fta_passive(unit, 'jayce'):
            return 350 if self.state(unit).get('jayce_hammer') else 900 if unit.get('battle_form')=='spec1' else 600
        return None

    def six_fta_lethal(self, target):
        st = self.state(target)
        undying = st.get('fta_trynd_undying')
        if undying and undying['left'] > 0:
            target['hp'] = 1
            undying['stacks'] = min(4, undying['stacks'] + 1)
            return True
        return False

    def six_fta_incoming(self, target, amount, damage_type, source, dot_kind=None):
        if damage_type == 4:
            if not self._buff(target, 'camille_wild'):
                passive = self.six_fta_passive(target, 'aatrox')
                we = self._aatrox_world_ender(target)
                amp = (passive[4] if passive else 0.0) + we.get('heal_amp', 0.0)
                if amp > 0:
                    amount = _to_int(amount * (1.0 + amp))
            return amount
        if (source is not None and self._team_number(source) != self._team_number(target)
                and 1 <= damage_type <= 3 and not dot_kind and not self._buff(source, 'camille_wild')):
            src_st = self.state(source)
            dom = src_st.get('renek_dominus')
            if dom and dom['end_serial'] >= src_st['serial'] and self._buff(target, 'curse'):
                amount = _to_int(amount * (1.0 + dom['curse_amp']))
        return amount

    def six_fta_turn(self, owner, *, allow_actions=True):
        st = self.state(owner)
        undying = st.get('fta_trynd_undying')
        if undying:
            undying['left'] -= 1
            if undying['left'] <= 0:
                st.pop('fta_trynd_undying', None)
                stacks = undying['stacks']
                if allow_actions and owner.get('hp', 0) > 0:
                    ratio = undying['base_ratio'] + undying['stack_ratio'] * stacks
                    with self.context(owner, 'active'):
                        for foe in self.six_star_lane(owner, 380, forward=True):
                            if owner['hp'] > 0 and foe['hp'] > 0:
                                self._native_damage(owner, foe, ratio, 1)
                    self.six_fta_heal(owner, owner['hp_max'] * undying['heal_ratio'])

        dom = st.get('renek_dominus')
        if dom:
            if st['serial'] > dom['end_serial']:
                st.pop('renek_dominus', None)
                owner['hp_max'] = max(1, owner['hp_max'] - dom['bonus_hp'])
                owner['hp'] = min(owner['hp'], owner['hp_max'])
            elif allow_actions and owner.get('hp', 0) > 0:
                with self.context(owner, 'active'):
                    for foe in self.six_star_lane(owner, 300):
                        if owner['hp'] > 0 and foe['hp'] > 0:
                            self._native_damage(owner, foe, dom['burn_ratio'], 2)
                self.six_fta_renek_gain(owner, 15)

        we = st.get('aatrox_world_ender')
        if we and st['serial'] > we['end_serial']:
            st.pop('aatrox_world_ender', None)

        if self.six_fta_passive(owner, 'illaoi') and owner.get('hp', 0) > 0:
            self.six_fta_init_unit(owner)
            if st['serial'] % 2 == 0:
                lane = owner['line']
                tentacles = st['illaoi_tentacles']
                tentacles[lane] = min(1 if form_c(owner)==2 else 3, tentacles.get(lane, 0) + 1)

    def six_fta_skill_finished(self, owner, slot, skill, ctx, cast):
        if cast and owner.get('hp', 0) > 0 and slot in ('skill', 'leader_skill'):
            if self.six_fta_passive(owner, 'aatrox'):
                st = self.state(owner)
                st['aatrox_blade_ready'] = True
                st['aatrox_stacks'] = 0

    def six_fta_after_damage(self, source, target, kind, taken, dot_kind):
        if taken <= 0 or kind in (0, 4, 5):
            return
        if (1 <= kind <= 3 and not dot_kind and source is not None
                and self._team_number(source) != self._team_number(target)
                and target.get('hp', 0) > 0 and not self._buff(target, 'camille_wild')):
            passive = self.six_fta_passive(target, 'renekton')
            if passive:
                self.six_fta_renek_gain(target, passive[4])

    def six_fta_notify_death(self, unit):
        st = self.state(unit)
        if st.get('fta_death_notified') or unit.get('hp', 0) > 0:
            return
        st['fta_death_notified'] = True
        st.pop('aatrox_world_ender', None)
        if not self.hero(unit):
            return
        roster = self.b if self._team_number(unit) == 1 else self.a
        for observer in list(roster):
            if (observer.get('hp', 0) <= 0 or observer['line'] != unit['line']
                    or self._buff(observer, 'camille_wild')):
                continue
            we = self._aatrox_world_ender(observer)
            if we:
                if we['extensions'] < 2:
                    we['extensions'] += 1
                    we['end_serial'] += 1
                self.six_fta_heal(observer, observer['hp_max'] * we['reset_heal'])

    def six_fta_event(self, owner, event, source, target, amount=0, overheal=0):
        if owner is None:
            return
        if owner.get('hp', 0) <= 0:
            return
        if event == 'healed':
            if amount > 0:
                self.six_fta_renek_enemy_sustain(owner)
            return
        ctx = self._context(owner)
        if event == 'crit' and ctx and not ctx.get('six_derived'):
            if ctx.get('fta_trynd_spinning') and target is not None:
                crits = ctx['fta_trynd_spin_crits']
                if id(target) not in crits:
                    crits.add(id(target))
                    if owner.get('battle_form')!='spec2': self.six_fta_heal(owner, .12*owner['hp_max'] if owner.get('battle_form')=='spec1' else self._get_damage(owner) * ctx['fta_trynd_heal'])
            elif ctx.get('kind') == 'basic' and (passive := self.six_fta_passive(owner, 'trynd')):
                if owner.get('battle_form')!='spec1': self._tick_slot_cd(owner, '_skill_cd')
                if owner.get('battle_form')!='spec2': self.six_fta_heal(owner, .12*owner['hp_max'] if owner.get('battle_form')=='spec1' else max(0, owner['hp_max'] - owner['hp']) * passive[8])
            return
        if event == 'hit' and target is not None and ctx and ctx.get('kind') == 'basic' and not ctx.get('six_derived') and not ctx.get('fta_basic_proc'):
            st = self.state(owner)
            if st.get('aatrox_blade_ready') and (passive := self.six_fta_passive(owner, 'aatrox')):
                st['aatrox_blade_ready'] = False
                st['aatrox_consumed_this_basic'] = True
                ctx['fta_basic_proc'] = True
                try:
                    if target.get('hp', 0) > 0:
                        before_hp = target['hp']
                        with self.context(owner, 'passive'):
                            self._native_damage(owner, target, 1, 1, raw_override=target['hp_max'] * passive[5],
                                                no_crit=True, guaranteed=True)
                        dealt = max(0, before_hp - max(0, target['hp']))
                        if dealt > 0 and owner['hp'] > 0:
                            self.six_fta_heal(owner, dealt)
                    self._tick_slot_cd(owner, '_skill_cd')
                finally:
                    ctx.pop('fta_basic_proc', None)
            if (owner['line'] == target['line'] and self.six_fta_passive(owner, 'illaoi')
                    and self.marked(owner, target, 'fta_illaoi_soul')):
                ctx['fta_basic_proc'] = True
                try:
                    n_actions = (owner.get('skill') or {}).get('skills') or []
                    slam_ratio = n_actions[0][4] if n_actions and n_actions[0][:2] == ['manual_ability', 'six_fta_illaoi_n'] else 1.8
                    extra = self.six_next_radius(owner, target, 250, 2 if target.get('hp', 0) > 0 else 3, (target,))
                    group = ([target] if target.get('hp', 0) > 0 else []) + extra
                    self.six_fta_illaoi_slam(owner, group[:3], 5 if form_c(owner)==1 else slam_ratio)
                finally:
                    ctx.pop('fta_basic_proc', None)
            return
        if event == 'basic_attack' and target is not None:
            if passive := self.six_fta_passive(owner, 'renekton'):
                self.six_fta_renek_gain(owner, passive[4])
            if self.six_fta_passive(owner, 'aatrox'):
                st = self.state(owner)
                if not st.pop('aatrox_consumed_this_basic', False):
                    self.six_fta_aatrox_stack(owner)

    # ---- Overrides for standalone / MRO composition with SkillCompleteBattle ----

    def six_star_execute(self, owner, kind, skill):
        if kind in FTA_ACTIONS or kind.startswith('six_fta_'):
            return self.six_fta_execute(owner, kind, skill)
        return super().six_star_execute(owner, kind, skill)

    def six_star_finished(self, owner, slot, skill, ctx, cast):
        super().six_star_finished(owner, slot, skill, ctx, cast)
        self.six_fta_skill_finished(owner, slot, skill, ctx, cast)

    def six_star_owner_turn(self, owner):
        super().six_star_owner_turn(owner)
        self.six_fta_turn(owner, allow_actions=True)

    def six_fta_pre_control(self, owner):
        if owner['hp'] > 0 and self._buff(owner, 'stun') and not self._buff(owner, 'camille_wild'):
            passive = self.six_fta_passive(owner, 'renekton')
            if passive:
                self._remove_all_debuff(owner)
                state = self.state(owner)
                state['renek_fury_stacks'] = min(int(passive[8]), state.get('renek_fury_stacks', 0) + 1)

    def turn_start(self, owner):
        wild = self._buff(owner, 'camille_wild') is not None
        ended = super().turn_start(owner)
        if wild:
            self.six_fta_turn(owner, allow_actions=False)
        return ended or owner.get('hp', 0) <= 0

    def _get_damage(self, unit):
        return self.six_fta_attack_bonus(unit, super()._get_damage(unit))

    def _get_crit(self, unit):
        return super()._get_crit(unit) + self.six_fta_crit_bonus(unit)

    def _get_raw_attack_range(self, unit):
        reach = self.six_fta_range(unit)
        return reach if reach is not None else super()._get_raw_attack_range(unit)

    def _is_ranged_skill_caster(self, unit):
        actions = (unit.get('skill') or {}).get('skills') or []
        if actions and actions[0][:2] == ['manual_ability', 'six_fta_jayce_n']:
            return not self.state(unit).get('jayce_hammer')
        return super()._is_ranged_skill_caster(unit)

    def _resolve_lethal(self, target):
        if int(target.get('hp', 0)) <= 0 and self.six_fta_lethal(target):
            return
        super()._resolve_lethal(target)

    def _injured(self, target, amount, damage_type=0, source=None, dot_kind=None,
                 receipt=None, fixed_recovery=False, derived=False, is_crit=False, ignore_toughness=False):
        from abyss_equip_passives import DERIVED_ORIGINS
        if getattr(self,'_equip_origin',None) not in DERIVED_ORIGINS:
            amount = self.six_fta_incoming(target, amount, damage_type, source, dot_kind)
        before = target.get('hp', 0)
        shield_before = self._buff_value(target, 'shield')
        result = super()._injured(target, amount, damage_type=damage_type, source=source,
                                  dot_kind=dot_kind, receipt=receipt,
                                  fixed_recovery=fixed_recovery, derived=derived, is_crit=is_crit,
                                  ignore_toughness=ignore_toughness)
        if damage_type not in (0, 4, 5):
            lost = max(0, before - max(0, target.get('hp', 0)))
            taken = lost + max(0, shield_before - self._buff_value(target, 'shield'))
            self.six_fta_after_damage(source, target, damage_type, taken, dot_kind)
        return result

    def _add_buff(self, unit, kind, rounds, value=0, source=None, poison_hp_rate_104=1):
        from champion_rakan_battle import SHIELD as RAKAN_SHIELD
        old_shield = self._buff(unit, 'shield') if kind == 'shield' else None
        old_val = self._buff_value(unit, 'shield') if kind == 'shield' else 0
        result = super()._add_buff(unit, kind, rounds, value, source=source,
                                   poison_hp_rate_104=poison_hp_rate_104)
        if kind == 'shield':
            now_shield = self._buff(unit, 'shield')
            now_val = self._buff_value(unit, 'shield')
            if now_shield is not None and now_val > 0 and (now_shield is not old_shield or now_val > old_val):
                self.six_fta_renek_enemy_sustain(unit)
        elif kind == RAKAN_SHIELD and result is not None and self._buff_value(unit, result) > 0:
            self.six_fta_renek_enemy_sustain(unit)
        return result

    def _emit_mod_event(self, owner, event, source=None, target=None, amount=0, overheal=0, *, shield_hit=False):
        if owner is not None:
            if event == 'death':
                self.six_fta_notify_death(owner)
            elif not self._buff(owner, 'camille_wild'):
                self.six_fta_event(owner, event, source, target, amount, overheal)
        return super()._emit_mod_event(owner,event,source,target,amount,overheal,shield_hit=shield_hit)

    def death(self, unit):
        self.six_fta_notify_death(unit)
        super().death(unit)
