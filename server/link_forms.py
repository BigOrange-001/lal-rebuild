"""Three link specializations, mirrored by client/src/link_forms_107.aspart."""
from battle_forms import form_skill
from six_star_balance_105 import compound


def install_carrier(cfg, hero, form):
    # Retain Tahm's grey health passive and the existing item coefficients.
    for slot, key, name, prep, cd, values, text in (
        (10, 'n', '大快朵颐', 0, 0, [1.25],
         '吞下本路攻击最高的其他友方英雄2回合。其间该英雄不能被敌方选中，从塔姆所在位置作战，受伤由塔姆承担。已有队友在腹中或无队友时，改为撕咬本路前排，造成{rank:0:4}魔法伤害并沉默2回合，回复自身10%最大生命。'),
        (11, 'c', '深海巨口', 1, 3, [1.5],
         '解除自身负面状态，获得40%最大生命的护盾、{rank:0:4}双防和嘲讽2回合。腹中队友获得40%力量与5000暴击，持续至吞噬结束，并立即施放一次小技能。'),
    ):
        row = form_skill(cfg, hero, form, slot)
        for key_name in ('sixStarTahmRange105', 'sixStarTahmPull105', 'rankGrowth104', 'skillUpPaths'):
            row.pop(key_name, None)
        effect = 'FX_S9002_SILENCE' if slot == 10 else 'FX60_PURIFY'
        compound(row, 'ranged_carrier_'+key, prep, cd, 3001, effect, values, text)
        row.update(name=name, formInfo=text, sixStarRanged106=True, skillUp=[[0, 4, 2.5/18]] if slot == 10 else [])
        for affinity in cfg['system_simple']['equipment_bonds_104'].get(hero['id'], ()):
            if affinity['slot'] == ('normal' if slot == 10 else 'captain') and affinity['kind'] == 'ordinary':
                affinity.setdefault('reworks', {})[name] = dict(
                    signature=['manual_ability'], index=0, path=[4],
                    expected_action=['manual_ability', 'six_ranged_carrier_'+key],
                    info=('撕咬伤害' if slot == 10 else '双防增益') + f"提高{affinity['strength']:.2%}。")
    row = form_skill(cfg, hero, form, 13)
    row['formInfo'] = '损失的生命记为灰血，下次自身回合开始时恢复灰血的50%，深海鲸宴激活时改为65%。吞下队友期间，额外获得该队友30%的物防和法防。'


def redistribute(units):
    """Conserve HP exactly, excluding corpses and never killing a living participant."""
    living = [u for u in units if u['hp'] > 0]
    if len(living) < 2:
        return
    health = sum(u['hp'] for u in living)
    capacity = sum(u['hp_max'] for u in living)
    # Carry rounding through a stable formation order. Reserve at least one HP
    # per remaining hero, even for greatly unequal capacities at very low HP.
    for i, unit in enumerate(living):
        hp = max(1, min(unit['hp_max'], health - (len(living)-i-1),
                        health * unit['hp_max'] // capacity))
        unit['hp'] = hp
        health -= hp
        capacity -= unit['hp_max']


PANEL = ('ap', 'de_ph', 'de_ma', 'hit', 'flee', 'crit', 'tough')


def _panel(unit, key):
    return unit if key in PANEL[:3] else unit.setdefault('new_4attrs', {})


def _unlink(battle, member):
    other = battle.state(member).get('twin')
    if not other:
        return
    for hero in (member, other):
        state = battle.state(hero)
        for key, gain in state.pop('twin_gain', {}).items():
            data = _panel(hero, key)
            data[key] = max(0, data[key] - gain)
        for key in ('twin', 'twin_turns'):
            state.pop(key, None)
        if battle.ranged_kind(hero) == 'taric':
            state.pop('ranged_link', None)


def _release(battle, carrier):
    state = battle.state(carrier)
    guest = state.pop('passenger', None)
    if not guest:
        return
    battle.state(guest).pop('carrier', None)
    state.pop('carry_turns', None)
    for key, gain in state.pop('carry_gain').items():
        carrier[key] = max(0, carrier[key]-gain)
    for key, buff in state.pop('carry_buffs', {}).items():
        if buff is not None and battle._buff(guest, key) is buff:
            battle._remove_buff(guest, key)


class LinkForms:
    def _living_opponents(self, attacker):
        # Base skill policies and chained actions can bypass manual candidates().
        return [u for u in super()._living_opponents(attacker) if not u.get('_ability', {}).get('carrier')]

    def link_end_round107(self):
        for unit in self.a + self.b:
            if unit['hp'] <= 0:
                continue
            state = self.state(unit)
            if state.get('carry_turns'):
                state['carry_turns'] -= 1
                if not state['carry_turns']:
                    _release(self, unit)
            if state.get('twin_turns'):
                state['twin_turns'] -= 1
            if unit.get('battle_form') == 'spec2' and self.ranged_kind(unit) == 'vladimir':
                redistribute(self.ranged_allies(unit))

    def link_exit107(self, unit):
        state = self.state(unit)
        if state.get('carrier'):
            _release(self, state['carrier'])
        if state.get('passenger'):
            _release(self, unit)
        _unlink(self, unit)

    def twin_link107(self, owner):
        state = self.state(owner)
        mate = state.get('twin')
        if mate:
            if mate['hp'] > 0 and mate['line'] == owner['line']:
                return mate
            _unlink(self, owner)
        mate = self.ranged_high([ally for ally in self.ranged_allies(owner, exclude=True)
                                 if not self.state(ally).get('twin')])
        if not mate or owner['hp'] <= 0:
            return owner
        state['ranged_link'] = mate
        for unit, other in ((owner, mate), (mate, owner)):
            self.state(unit).update(twin=other, twin_gain={})
        # Start with unmodified permanent panels. Apply only the positive
        # difference, and remove exactly that difference when the link breaks.
        for key in PANEL:
            a, b = _panel(owner, key), _panel(mate, key)
            diff = a.get(key, 0)-b.get(key, 0)
            if diff:
                unit, data = (mate, b) if diff > 0 else (owner, a)
                data[key] = data.get(key, 0)+abs(diff)
                self.state(unit)['twin_gain'][key] = abs(diff)
        return mate

    def twin_cast107(self, owner, captain, values):
        partner = self.twin_link107(owner) if self.ranged_kind(owner) == 'taric' else owner
        pair = [owner] if partner is owner else [owner, partner]
        if captain:
            for unit in pair:
                self._remove_all_debuff(unit)
                self.ranged_shield(owner, unit, owner['hp_max']*values[0])
                self.state(unit)['twin_turns'] = 2
            return True
        defense = self._get_de_ph(owner)+self._get_de_ma(owner)
        previous = None
        for unit in pair:
            if unit['hp'] <= 0 or owner['hp'] <= 0:
                continue
            target = next(iter(self.ranged_foes(unit)), None)
            if target and self.ranged_hit(owner, target, 0, raw=defense*values[0], defense=defense):
                self.ranged_status(owner, target, 'stun', 1)
                if previous is target:
                    self.ranged_status(owner, target, 'sunder', 2, .35)
                previous = target
        for unit in pair:
            if owner['hp'] > 0:
                self.ranged_heal(owner, unit, owner['hp_max']*values[1])
        return True

    def twin_attack107(self, unit, target):
        state = self.state(unit)
        if not state.get('twin_turns') or not target or target['hp'] <= 0:
            return
        partner = state.get('twin')
        if (not partner or partner['hp'] <= 0 or partner['line'] != target['line']
                or state.get('twin_busy') or self.state(partner).get('twin_busy')
                or self._buff(partner, 'stun') or self._buff(partner, 'camille_wild')):
            return
        state['twin_busy'] = self.state(partner)['twin_busy'] = True
        try:
            self._basic_attack(partner, target, focus=True)
        finally:
            state.pop('twin_busy', None)
            self.state(partner).pop('twin_busy', None)

    def _ranged_carrier(self, owner, captain, values):
        state = self.state(owner)
        guest = state.get('passenger')
        if captain:
            self._remove_all_debuff(owner)
            self.ranged_shield(owner, owner, owner['hp_max']*.40)
            self._add_buff(owner, 'armor', 2, values[0], source=owner)
            self._add_buff(owner, 'taunt', 2, source=owner)
            if guest and guest['hp'] > 0:
                buffs = state['carry_buffs'] = {}
                for key, value in (('strong', .4), ('critup', 5000)):
                    previous = self._buff(guest, key)
                    self._add_buff(guest, key, 2, value, source=owner)
                    new = self._buff(guest, key)
                    if new is not previous:
                        buffs[key] = new
                self.ranged_repeat(guest)
            return True
        if not guest and not state.get('carrier'):
            guest = self.ranged_high([ally for ally in self.ranged_allies(owner, exclude=True)
                                      if not self.state(ally).get('carrier') and not self.state(ally).get('passenger')])
            if guest:
                self.state(guest)['carrier'] = owner
                state.update(passenger=guest, carry_turns=2, carry_gain={})
                for key in ('de_ph', 'de_ma'):
                    gain = int(.30*guest[key])
                    state['carry_gain'][key] = gain
                    owner[key] += gain
                guest['pos'] = owner['pos']
                return True
        target = next(iter(self.ranged_foes(owner)), None)
        if not target:
            return False
        if self.ranged_hit(owner, target, values[0]):
            self.ranged_status(owner, target, 'silence', 2)
        self.ranged_heal(owner, owner, .10*owner['hp_max'])
        return True

    def contract_cast107(self, owner, captain, values):
        foes = self.ranged_foes(owner)
        if not foes:
            return False
        if captain:
            total = 0
            for target in foes:
                if owner['hp'] <= 0:
                    break
                before = target['hp']
                extra = min(values[1]*before, 5*self._get_damage(owner))
                self.ranged_hit(owner, target, values[0], bonus=extra)
                total += max(0, before - max(0, target['hp']))
            if owner['hp'] > 0:
                self.ranged_heal(owner, owner, total*.5)
                redistribute([u for u in self.ranged_roster(owner) if self.hero(u)])
        else:
            target = max((u for u in foes if self.hero(u)), default=foes[0],
                         key=lambda u: u['hp']/u['hp_max'])
            if self.ranged_hit(owner, target, values[0]):
                recipient = owner if owner['hp'] < owner['hp_max'] else self.ranged_low(self.ranged_allies(owner))
                if recipient:
                    self.ranged_heal(owner, recipient, self._get_damage(owner)*values[1]
                                     +(recipient['hp_max']-recipient['hp'])*values[2])
        return True
