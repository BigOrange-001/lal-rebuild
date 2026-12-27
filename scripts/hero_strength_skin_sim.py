"""Incremental study-engine support for current skin-revision abilities.

PORTED_FAMILIES records implementation progress, not validation clearance.
The study preflight continues to reject these until client parity is verified.
"""
from hero_strength_instrumentation import MeasuredBattle
from battle_engine import _to_int
from skill_effects import passive_effect, skill_effect


PORTED_FAMILIES = frozenset({1203, 1204, 1227, 1228})


class SkinStudyBattle(MeasuredBattle):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for unit in self.a + self.b:
            if self._skin_family(unit) == 1203:
                unit['_skin_initial_hp'] = unit['hp_max']
                unit['_skin_initial_ap'] = unit['ap']

    def _skin_family(self, unit):
        key = passive_effect(unit)
        return int(key.split('_')[1]) if key.startswith('skin2_') else 0

    def _skin_lane(self, owner, friendly=False, order='front'):
        side = self._team_number(owner)
        return self.candidates(owner, side if friendly else 3-side, owner['line'], owner['pos'],
                               self._LINE_POS, -1, order=order)

    def turn_start(self, owner):
        # Native owner serial advances before its turn-start event.
        if self._skin_family(owner) == 1203 and owner.get('_skin_growth', 0) < 10:
            serial = self.state(owner)['serial'] + 1
            for target in self._skin_lane(owner):
                mark = target.get('_skin_contract')
                if (self.hero(target) and self._buff(target, 'curse') and mark
                        and mark['owner'] is owner and serial <= mark['expires']):
                    owner['_skin_growth'] = owner.get('_skin_growth', 0) + 1
                    owner['ap'] += owner['_skin_initial_ap'] * .04
                    gain = int(owner['_skin_initial_hp'] * .05)
                    owner['hp_max'] += gain
                    owner['hp'] += gain
                    break
        return super().turn_start(owner)

    def _skin_live_mark(self, target, key):
        mark = target.get(key) if target else None
        return mark if (mark and mark['owner'].get('hp', 0) > 0
                        and self.state(mark['owner'])['serial'] <= mark['expires']) else None

    def _skin_mark(self, owner, target, key, duration):
        if target and self._buff(target, 'purify'):
            self._remove_buff(target, 'purify', consume=True)
        elif target and target.get('hp', 0) > 0:
            target[key] = dict(owner=owner, expires=self.state(owner)['serial']+duration)

    def _emit_mod_event(self, owner, event, source=None, target=None, amount=0, overheal=0, **options):
        if event == 'death' and owner:
            mark = self._skin_live_mark(owner, '_skin_exposed')
            if mark:
                owner.pop('_skin_exposed', None)
                actor = mark['owner']
                allies = self._skin_lane(actor, True, 'ratio')
                if allies:
                    self._skin_heal(actor, allies[0], self._skin_value(actor.get('skillB') or {}, 'heal'))
        return super()._emit_mod_event(owner, event, source, target, amount, overheal, **options)

    def _injured_base(self, target, amount, damage_type=0, source=None, dot_kind=None,
                      receipt=None, fixed_recovery=False, derived=False, **options):
        friendly = self.a if self._team_number(target) == 1 else self.b
        auras = [u for u in friendly if u.get('hp', 0) > 0 and u['line'] == target['line']
                 and self._skin_family(u) == 1228]
        if damage_type == 4 and auras and target['hp'] / max(1, target['hp_max']) < .6:
            amount = int(amount * 1.25)
        elif source and self._team_number(source) != self._team_number(target) and damage_type in (1, 2, 3):
            context = self._context(source)
            if context and context['kind'] == 'active':
                if self._skin_live_mark(target, '_skin_exposed'):
                    amount *= 1.15
                mark = self._skin_live_mark(source, '_skin_exposed')
                if mark:
                    source.pop('_skin_exposed', None)
                    robot = mark['owner']
                    coefficient = self._skin_value(robot.get('skillB') or {}, 'shield')
                    if robot.get('hp', 0) > 0 and target.get('hp', 0) > 0:
                        self._add_buff(target, 'shield', 1, _to_int(self._get_damage(robot)*coefficient), source=robot)
                for aura in auras:
                    if not any(u['hp'] / max(1, u['hp_max']) < .6 for u in self._skin_lane(aura, True)):
                        amount = int(amount * .85)
                        break
        return super()._injured_base(target, amount, damage_type, source, dot_kind,
                                     receipt=receipt, fixed_recovery=fixed_recovery, derived=derived, **options)

    def _skin_value(self, skill, key):
        row = self._config.get('skill', {}).get(skill.get('skid'), {})
        keys = row.get('skin_v2_keys', [])
        if key not in keys:
            return 0.0
        action = skill['skills'][0]
        return float(action[4 + keys.index(key)])

    def _skin_hit(self, owner, target, coefficient, damage_type=2):
        # The client cancels its common output multiplier for skin2Hit.
        rate = self.hero_output_rate_104(owner)
        return self.hit(owner, target, coefficient / max(.000001, rate), damage_type)

    def _skin_heal(self, owner, target, coefficient):
        if owner.get('hp', 0) > 0 and target and target.get('hp', 0) > 0:
            self._injured(target, _to_int(self._get_damage(owner) * coefficient), 4, source=owner)

    def _skin_shield(self, owner, target, coefficient):
        if owner.get('hp', 0) > 0 and target and target.get('hp', 0) > 0:
            self._add_buff(target, 'shield', 2, _to_int(self._get_damage(owner) * coefficient), source=owner)

    def execute(self, owner, kind, scale, skill):
        if kind.startswith('skin2_1204_'):
            slot = int(kind.rsplit('_', 1)[1])
            if slot == 2:
                return False
            targets = self._skin_lane(owner)
            if not targets:
                return False
            if slot == 0:
                target = max(targets, key=lambda u: (abs(u['pos']-owner['pos']), -self.state(u)['index']))
                # Native pull moves towards the caster, respecting collision spacing.
                self._check_move(target, True, self._LINE_POS, forced=True)
                if self._skin_hit(owner, target, self._skin_value(skill, 'hit'), 1):
                    self.control(owner, target, 'stun', 1)
                    self._skin_mark(owner, target, '_skin_exposed', 2)
            elif slot == 1:
                for ally in self._skin_lane(owner, True, 'ratio'):
                    self._add_buff(ally, 'purify', 1, source=owner)
                    self._skin_shield(owner, ally, self._skin_value(skill, 'shield'))
                for target in targets:
                    self._skin_hit(owner, target, self._skin_value(skill, 'hit'))
                    mark = self._skin_live_mark(target, '_skin_exposed')
                    if mark and mark['owner'] is owner:
                        self.control(owner, target, 'silence', 1)
            else:
                raise ValueError(f'Invalid skin slot: {kind}')
            return True
        if kind.startswith('skin2_1228_'):
            slot = int(kind.rsplit('_', 1)[1])
            if slot == 2:
                return False
            allies = self._skin_lane(owner, True, 'ratio')
            targets = self._skin_lane(owner)
            if slot == 0:
                if not allies:
                    return False
                if allies[0]['hp'] / max(1, allies[0]['hp_max']) < .6:
                    for ally in allies[:2]:
                        self._skin_heal(owner, ally, self._skin_value(skill, 'heal'))
                        from battle_engine import _DEBUFFS
                        for key in list(ally.get('_buffs', {})):
                            if key in _DEBUFFS:
                                self._remove_buff(ally, key)
                                break
                else:
                    for ally in allies:
                        self._skin_shield(owner, ally, self._skin_value(skill, 'shield'))
            elif slot == 1:
                if not targets:
                    return False
                for target in targets:
                    self.control(owner, target, 'stun', 1)
                    self._skin_hit(owner, target, self._skin_value(skill, 'hit'))
                for ally in allies:
                    self._add_buff(ally, 'purify', 2, source=owner)
                    self._add_buff(ally, 'strong', 2, .4, source=owner)
            else:
                raise ValueError(f'Invalid skin slot: {kind}')
            return True
        if kind.startswith('skin2_1203_'):
            row = self.six_star_row(skill)
            if row.get('sixStarNextBaronLane105') or row.get('sixStarNextBaronDrain105'):
                return super().execute(owner, kind, scale, skill)
            slot = int(kind.rsplit('_', 1)[1])
            if slot == 2:
                return False
            targets = self._skin_lane(owner)
            if not targets:
                return False
            serial = self.state(owner)['serial']
            if slot == 0:
                target = targets[0]
                mark = target.get('_skin_contract')
                cursed = (self._buff(target, 'curse') and mark and mark['owner'] is owner
                          and serial <= mark['expires'] and owner['hp'] > 0)
                self.control(owner, target, 'curse', 2)
                if self._buff(target, 'curse'):
                    if self._buff(target, 'purify'):
                        self._remove_buff(target, 'purify', consume=True)
                    else:
                        target['_skin_contract'] = dict(owner=owner, expires=serial+2)
                self._skin_hit(owner, target, self._skin_value(skill, 'hit'))
                if cursed:
                    self._skin_heal(owner, owner, self._skin_value(skill, 'heal'))
            elif slot == 1:
                for target in targets:
                    self._skin_hit(owner, target, self._skin_value(skill, 'hit'))
                    self.control(owner, target, 'curse', 2)
                    if self._buff(target, 'curse'):
                        if self._buff(target, 'purify'):
                            self._remove_buff(target, 'purify', consume=True)
                        else:
                            target['_skin_contract'] = dict(owner=owner, expires=serial+2)
                self._add_buff(owner, 'shield', 2, owner['hp_max'] * self._skin_value(skill, 'hpShield'), source=owner)
            else:
                raise ValueError(f'Invalid skin slot: {kind}')
            return True
        if kind.startswith('skin2_1227_'):
            slot = int(kind.rsplit('_', 1)[1])
            if slot != 1:
                return False
            team = self._team_number(owner)
            targets = self.candidates(owner, 3-team, owner['line'], owner['pos'], self._LINE_POS,
                                      -1, order='front')
            if not targets:
                return False
            allies = self.candidates(owner, team, owner['line'], owner['pos'], self._LINE_POS,
                                     -1, order='ratio')
            for target in targets:
                self._skin_hit(owner, target, self._skin_value(skill, 'hit'))
            for ally in allies:
                self._skin_heal(owner, ally, self._skin_value(skill, 'heal'))
            snake = next((unit for unit in (self.a if team == 1 else self.b)
                          if unit.get('hp', 0) > 0 and unit.get('summon_owner_token') == owner.get('_owner_token')
                          and (skill_effect(owner.get('skill')) != 'snake_summon' or unit.get('_effect_summon_family') == str((owner.get('skill') or {}).get('skid')) + ':0')), None)
            if snake:
                for target in targets:
                    if self._buff(target, 'curse'):
                        self._skin_hit(owner, target, self._skin_value(skill, 'snake'))
                for ally in allies:
                    self._skin_shield(owner, ally, self._skin_value(skill, 'shield'))
                self._skin_heal(owner, snake, snake['hp_max'] * .4 / max(1, self._get_damage(owner)))
            return True
        return super().execute(owner, kind, scale, skill)
