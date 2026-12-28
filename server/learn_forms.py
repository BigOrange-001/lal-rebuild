"""Temporary, owner-local casts for Kha'Zix, Twisted Fate and Zilean."""
from contextlib import contextmanager

from battle_forms import selected_form, form_snapshot, override_row


def learn_affinity(cfg, hero, captain, normal=None):
    """Retarget the original equipment slot to the renamed form ability."""
    for item in cfg['system_simple']['equipment_bonds_104'].get(hero['id'], ()):
        target = captain if item['slot'] == 'captain' else normal
        if target and item['kind'] == 'ordinary':
            name, benefit = target
            item.setdefault('reworks', {})[name] = dict(
                signature=['manual_ability'], index=0, path=[4],
                info=f'《{name}》{benefit}提高{item["strength"]:.2%}。')


class LearnedForms:
    _extra_depth = 0
    _extra_normal = 0
    _clock_owners = ()

    @staticmethod
    def learn_devourer(owner):
        actions = (owner.get('skillB') or {}).get('skills') or ()
        return bool(actions and actions[0][1:2] == ['six_ranged_khazix_p'])

    def learn_live(self, unit):
        return (unit['hp'] > 0 and self.hero(unit) and not self._buff(unit, 'camille_wild')
                and unit['line'] not in self._kaisa_closed_lanes)

    @contextmanager
    def _extra_slot(self, unit, slot, skill, form_id):
        # A borrowed spell uses the caster's panel and position. Never swap the
        # passive, the permanent slot, or the battle's leader flag.
        fields = (slot, 'battle_form', '_skill_cd' if slot == 'skill' else '_skill_cd_leader',
                  '_ability_cd_override', '_six_star_refresh_normal', '_ability_normal_cast')
        saved = {k: unit[k] for k in fields if k in unit}
        unit[slot] = skill
        unit['battle_form'] = form_id
        self._extra_depth += 1
        self._extra_normal += slot == 'skill'
        try:
            yield
        finally:
            self._extra_normal -= slot == 'skill'
            self._extra_depth -= 1
            for k in fields:
                if k not in saved:
                    unit.pop(k, None)
            unit.update(saved)

    def ranged_repeat(self, unit):
        # A drawn ultimate can include a small spell (e.g. Tahm or Zilean),
        # but a repeated small spell never starts another chain.
        if self._extra_normal or not self.learn_live(unit) or not unit.get('skill'):
            return False
        if not self.ranged_foes(unit):
            return False
        with self._extra_slot(unit, 'skill', unit['skill'], unit.get('battle_form')):
            return self._apply_native_skill(unit, self.opponents(unit))

    def learn_take(self, owner, victim):
        skill = victim.get('skill')
        if not skill or not skill.get('skills') or not self.hero(victim):
            return None
        # Bond/equipment variants of a single base spell share one slot.
        pl = (self._avatar_definition(victim) or {}).get('pl', ())
        key = pl[10] if len(pl) > 10 and pl[10] else skill['skid']
        learned = self.state(owner).setdefault('learned_skills', {})
        if key not in learned:
            learned[key] = (skill, victim.get('battle_form'))
            self._event('devour', owner, victim, skill=key)
        return learned[key]

    def _learn_cast(self, owner, entry):
        state = self.state(owner)
        if not entry or state.get('copying') or not self.learn_live(owner) or not self.ranged_foes(owner):
            return
        skill, form_id = entry
        state['copying'] = True
        try:
            with self._extra_slot(owner, 'skill', skill, form_id):
                self._event('borrowed_skill', owner, skill=skill['skid'])
                self._apply_native_skill(owner, self.opponents(owner))
        finally:
            state.pop('copying', None)

    def learn_khazix(self, owner, captain, values, foes):
        if captain:
            target = self.ranged_high(u for u in foes if self.hero(u))
            if target is None:
                return
            self.add_purify_charges(owner, 1)
            self._add_buff(owner, 'fleeup', 1, 6000)
            entry = self.learn_take(owner, target)
            self.rework_hit(owner, target, values[0], 1)
            self._learn_cast(owner, entry)
            if target['hp'] <= 0:
                self.ranged_cd(owner, '_skill_cd')
                self.ranged_cd(owner, '_skill_cd_leader')
                owner['_ability_cd_override'] = -1
            return
        if not self.dash(owner, foes[0]):
            return
        nearby = self.ranged_foes(owner, radius=450)
        target = next((u for u in nearby if self.rework_isolated(owner, u)), foes[0])
        isolated = self.rework_isolated(owner, target)
        self.rework_hit(owner, target, values[int(isolated)], 1, penetration=.45 if isolated else 0)
        for entry in list(self.state(owner).get('learned_skills', {}).values()):
            self._learn_cast(owner, entry)

    def _captain_spell(self, unit):
        from equipment_bonds_104 import skill_id
        hero = self._avatar_definition(unit)
        if not hero or len(hero['pl']) <= 11 or not hero['pl'][11]:
            return None
        form = selected_form(hero, unit.get('battle_form'))
        simple = self._config.get('system_simple', {})
        keys = '|'.join(sorted(unit.get('bonds_104') or []))
        variant = simple.get('bond_skill_variants_104', {}).get(unit['aid'], {}).get(keys, {})
        sid = skill_id(self._config, unit['aid'], variant.get('leader_skill') or hero['pl'][11],
                       [{'equipment': e} for e in unit.get('equipment_bonds_104') or []])
        spell = form_snapshot(self._config, form, sid)
        row = override_row(self._config, form, sid)
        if spell and row:
            self._form_rows[id(spell)] = (spell, row)
        return spell

    def learn_draw(self, owner, values):
        used = self.state(owner).setdefault('drawn_teammates', set())
        candidates = [u for u in self.ranged_roster(owner) if u is not owner and self.learn_live(u)
                      and len((self._avatar_definition(u) or {}).get('pl', ())) > 11
                      and self._avatar_definition(u)['pl'][11]]
        if candidates and not self._extra_depth:
            available = [u for u in candidates if self.state(u)['index'] not in used]
            if not available:
                available = candidates
                used.clear()
            while available:
                pool = [u for u in available if u['line'] == owner['line']] or available
                ally = pool[self.rng.get_random(len(pool))] if len(pool) > 1 else pool[0]
                available = [u for u in available if u is not ally]
                used.add(self.state(ally)['index'])
                skill = self._captain_spell(ally)
                if not skill:
                    continue
                try:
                    with self._extra_slot(ally, 'leader_skill', skill, ally.get('battle_form')):
                        if self._apply_native_skill(ally, self.opponents(ally), 'leader_skill'):
                            self._event('draw_captain', owner, ally)
                            break
                finally:
                    self._form_rows.pop(id(skill), None)
        for enemy in self.opponents(owner):
            for ratio in (values[0], values[1], values[1]):
                self.ranged_hit(owner, enemy, ratio)
        return True

    def learn_start107(self):
        self._clock_owners = [u for u in self.a + self.b if u['hp'] > 0 and u.get('battle_form') == 'spec2'
                              and self.ranged_kind(u) == 'zilean' and self.hero(u)]
        if self._clock_owners:
            for unit in self.a + self.b:
                if self.hero(unit):
                    self.state(unit)['clock_hp'] = unit['hp']

    def learn_record(self, unit, action):
        if not self._clock_owners or self._extra_depth or not self.learn_live(unit):
            return
        self.state(unit)['clock_last'] = action
        if action != 'skill':
            return
        for clock in self._clock_owners:
            if (clock['line'] == unit['line'] and self._team_number(clock) == self._team_number(unit)
                    and self.learn_live(clock)):
                ally = self.ranged_high(self.ranged_allies(clock, exclude=True)) or clock
                if ally is unit:
                    self.state(clock).setdefault('clock_repeat', unit)

    def learn_end_round107(self):
        for clock in self._clock_owners:
            unit = self.state(clock).pop('clock_repeat', None)
            if unit and self.learn_live(clock) and unit['line'] == clock['line']:
                self.ranged_repeat(unit)

    def learn_clock(self, owner, captain, values):
        if not captain:
            foes = self.ranged_foes(owner)
            if not foes:
                return False
            for enemy in self.ranged_foes(owner, foes[0], 300, 3):
                if self.ranged_hit(owner, enemy, values[0]):
                    self.ranged_status(owner, enemy, 'stun', 1)
            team = [u for u in self.ranged_allies(owner, exclude=True) if u.get('skill')]
            if team:
                self.ranged_cd(max(team, key=lambda u: u.get('_skill_cd', -1)), '_skill_cd')
            return True
        allies = [u for u in self.ranged_roster(owner) if u['hp'] > 0 and self.hero(u)]
        for unit in allies:
            lost = max(0, self.state(unit).get('clock_hp', 0) - unit['hp'])
            unit['hp'] = min(unit['hp_max'], unit['hp'] + int(lost * values[0]))
        for unit in allies:
            if not self.learn_live(unit):
                continue
            action = self.state(unit).get('clock_last')
            if action == 'skill':
                self.ranged_repeat(unit)
            elif action == 'basic':
                targets = self.six_star_lane(unit, self._get_range(unit), front=True)
                if targets:
                    self._extra_depth += 1
                    self._extra_normal += 1
                    try:
                        self._basic_attack(unit, targets[0])
                    finally:
                        self._extra_normal -= 1
                        self._extra_depth -= 1
        return True
