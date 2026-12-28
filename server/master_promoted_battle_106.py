"""Active skill riders and equipped passive responses routed through battle events."""

from form_group_c import form_c
from skill_effects import passive_effect, skill_effect
from master_skin_battle_106 import MasterSkinKits


class MasterPromotedKits(MasterSkinKits):
    def promoted_clone_end(self, clone):
        master = self.state(clone).pop('master_monkey_owner', None)
        if master and master['hp'] > 0:
            for enemy in [] if form_c(master)==1 else self.ranged_foes(master, clone, 400 if form_c(master)==2 else 300):
                self.promoted_hero_hit(master, enemy, 3.5 if form_c(master)==2 else 1.4, 1)
            self.ranged_heal(master, master, .10*master['hp_max'])
            self.ranged_cd(master, '_skill_cd', 1)

    def _settle_turn_buffs(self, unit):
        ended = super()._settle_turn_buffs(unit)
        if unit['hp'] <= 0:
            self.promoted_clone_end(unit)
        return ended

    def captain_magnitude(self, skill):
        return self.six_star_row(skill).get('captainMagnitude106', 1)

    def promoted_slot(self, owner):
        ctx = self._context(owner)
        return ctx.get('six_slot') if ctx and ctx['kind'] == 'active' else None

    def promoted_hero_hit(self, owner, target, coefficient, kind=2, **options):
        with self.context(owner, 'response'):
            return self.ranged_hit(owner, target, coefficient, kind, **options)

    def promoted_hit(self, owner, target, effect, slot, ctx):
        if target is None:
            return
        state = self.state(owner)
        victim = self.state(target)
        active = ctx and ctx['kind'] == 'active'
        basic = ctx and ctx['kind'] == 'basic'
        if target['hp'] > 0 and (active or basic):
            if (basic and skill_effect(owner.get('skill')) == 'ashe_frost' or slot == 'skill' and effect == 'ashe_frost'):
                key = ('master_frost', state['index'])
                victim[key] = victim.get(key, 0)+(2 if slot == 'skill' and owner.get('battle_form') == 'spec2' else 1)
                if victim[key] >= 3:
                    victim[key] -= 3
                    self.ranged_status(owner, target, 'stun', 1)
            elif effect in ('ryze_flux', 'ryze_overload'):
                if slot == 'skillB' and effect == 'ryze_flux':
                    self.ranged_state(target, ('master_flux', state['index']), 2, debuff=True)
                elif slot == 'skill' and effect == 'ryze_overload' and form_c(owner)!=2 and victim.get(('master_flux', state['index'])) and not ctx.get('master_flux_hit'):
                    ctx['master_flux_hit'] = True
                    damage = owner['skill']['skills'][0][1]
                    for enemy in [u for u in self.ranged_foes(owner, target, 500 if form_c(owner)==1 else 300) if u is not target][:4 if form_c(owner)==1 else 2]:
                        if self.promoted_hero_hit(owner, enemy, damage):
                            self.ranged_status(owner, enemy, 'stun', 1)
            elif effect == 'xin_duel' and slot == 'skill':
                self.ranged_state(target, ('master_duel', state['index']), 2, debuff=True)
            elif effect == 'katarina_wound' and owner.get('battle_form') != 'spec1' and slot == 'skill':
                self.ranged_state(target, ('ranged_wound', owner['_owner_token']), 2, debuff=True, reduction=.75 if owner.get('battle_form') == 'spec2' else .40)
            elif effect == 'ezreal_recharge' and slot == 'skill' and self.hero(target) and not ctx.get('master_ez_cd'):
                ctx['master_ez_cd'] = True
                self.ranged_cd(owner, '_skill_cd_leader', 1)
        if active and effect == 'garen_verdict' and slot == 'leader_skill' and not ctx.get('master_garen_execute'):
            ctx['master_garen_execute'] = True
            silenced = bool(self._buff(target, 'silence'))
            if target['hp'] <= 0 or silenced:
                self.ranged_shield(owner, owner, .16*self.captain_magnitude(ctx.get('skill'))*owner['hp_max'])
        if self.six_star_row((ctx or {}).get('skill')).get('sixStarMasterErlang106'):
            if not ctx.get('master_erlang'):
                dog = next((u for u in self.ranged_roster(owner) if u['hp'] > 0 and u['aid'] == 'A_2024_6'
                            and u.get('summon_owner_token') == owner.get('_owner_token')), None)
                if dog:
                    ctx['master_erlang'] = True
                    if self.promoted_hero_hit(dog, target, 1.40, 1):
                        self.ranged_status(dog, target, 'sunder', 1, .25)
        if ctx and ctx['kind'] == 'response' or target['hp'] <= 0 or owner['line'] != target['line']:
            return
        for label in ('master_conductive', 'master_sunlight'):
            for key, entry in tuple(victim.items()):
                if not isinstance(key, tuple) or key[0] != label:
                    continue
                caster = entry['owner']
                if (caster['hp'] > 0 and self._team_number(caster) == self._team_number(owner)
                        and (label != 'master_sunlight' or self._buff(target, 'stun'))):
                    self.promoted_hero_hit(caster, target, 0, raw=(caster['skill']['skills'][0][6] if label == 'master_conductive' and caster.get('battle_form') == 'spec2' else .06)*caster['hp_max'], sure=True)

    def promoted_finished(self, owner, slot, skill, ctx):
        if slot not in ('skill', 'leader_skill') or owner['hp'] <= 0:
            return
        effect = skill_effect(skill)
        passive = passive_effect(owner)
        state = self.state(owner)
        first = next((entry[0] for entry in ctx['targets'].values() if entry[0]['hp'] > 0), None)
        if passive == 'sona_chord':
            state['master_staccato'] = True
        if effect == 'jarvan_rally' and slot == 'leader_skill':
            target = first or next(iter(self.six_star_lane(owner, front=True)), None)
            for ally in self.ranged_allies(owner):
                if target is None or target['hp'] <= 0:
                    break
                self._basic_attack(ally, target)
        elif effect == 'jax_counter' and slot == 'skill' and owner.get('battle_form') in ('spec1','spec2'):
            if owner['battle_form'] == 'spec1': self._add_buff(owner,'fleeup',2,25000)
        elif effect in ('jax_counter', 'akali_dodge') and slot == 'skill':
            if effect == 'akali_dodge' and owner.get('battle_form') == 'spec2':
                for ally in self.rework_allies(owner):
                    self._add_buff(ally, 'fleeup', 1, 20000, source=owner)
            else:
                self._add_buff(owner, 'fleeup', 1, 5000)
        elif effect == 'xin_guard' and slot == 'leader_skill':
            self.ranged_state(owner, 'master_duel_guard', 2, reduction=.55*self.captain_magnitude(skill))
        elif effect == 'blitz_conductive' and slot == 'skill':
            target = ctx.get('master_blitz_target') or first
            if target is not None:
                self.ranged_state(target, ('master_conductive', state['index']), 2, debuff=True, owner=owner)
        elif effect == 'turret_volley' and first:
            for turret in self.ranged_roster(owner):
                if (turret['hp'] > 0 and turret.get('_six_star_turret') and turret['line'] == owner['line']
                        and turret.get('summon_owner_token') == owner.get('_owner_token')):
                    self.promoted_hero_hit(turret, first, (.75, 1.4, 1.8)[form_c(owner)]*self.captain_magnitude(skill))
        if passive == 'six_shen_p':
            for ally in self.ranged_allies(owner):
                extended = owner.get('battle_form') == 'spec2'
                if abs(ally['pos']-owner['pos']) <= (650 if extended else 350):
                    self._add_buff(ally, 'fleeup', 2 if extended else 1, 25000 if extended else 9000)
                    if owner.get('battle_form') != 'spec1':
                        self.ranged_state(ally, ('master_shen_zone', state['index']), 2 if extended else 1, owner=owner)

    def promoted_basic(self, owner, target, landed):
        passive = passive_effect(owner)
        state = self.state(owner)
        if passive == 'yi_double':
            self.ranged_cd(owner, '_skill_cd', 1)
            state['master_yi_half'] = not state.get('master_yi_half')
            if not state['master_yi_half'] and target['hp'] > 0:
                with self.context(owner, 'basic'):
                    if self.ranged_hit(owner, target, 5.5 if owner.get('battle_form')=='spec2' else .65, 1):
                        self.ranged_cd(owner, '_skill_cd', 1)
        elif passive == 'sona_chord' and state.pop('master_staccato', False) and landed:
            if self.promoted_hero_hit(owner, target, 1.20):
                self.ranged_state(target, 'master_staccato_mute', 1, debuff=True)
        if landed:
            for ball_owner in self.ranged_allies(owner, exclude=True):
                if passive_effect(ball_owner) == 'skin2_1213_2' and self.state(ball_owner).get('master_football_host') is owner:
                    self.master_ball_return(ball_owner, target, .5)

    def promoted_event(self, owner, event, source, target, amount, overheal):
        self.master_skin_event(owner,event,target)
        passive = passive_effect(owner)
        ctx = self._context(owner)
        effect = skill_effect(ctx and ctx.get('skill'))
        state = self.state(owner)
        if event == 'hit':
            self.promoted_hit(owner, target, effect, self.promoted_slot(owner), ctx)
        elif event == 'crit' and effect == 'gangplank_n' and self.promoted_slot(owner) == 'skill' and target:
            self._add_buff(owner, 'critup', 2, 3000)
            ratio = owner['skill'].get('nativeSettings104', {}).get('manualFixedScale104',1)
            for enemy in [] if form_c(owner)==2 else self.ranged_foes(owner, target, 450 if form_c(owner)==1 else 280):
                if enemy is not target:
                    self.promoted_hero_hit(owner, enemy, 1.9*ratio, 1)
        elif event == 'dodge':
            hit = self._context(source) if source else None
            if hit and hit['kind'] == 'basic':
                for key, entry in tuple(state.items()):
                    if isinstance(key, tuple) and key[0] == 'master_shen_zone' and entry['owner']['hp'] > 0:
                        shen = entry['owner']
                        # A bond can replace the barrier with a different action set.
                        action = next((a for a in shen['skill']['skills'] if a[:2] == ['manual_ability', 'six_shen_n']), None)
                        if action is None:
                            continue
                        charges = self.state(shen).setdefault('six_shen', dict(charges=0, ratio=action[4]))
                        charges['charges'] += 1
        elif event == 'heal_done' and passive == 'soraka_overheal' and target and self.promoted_slot(owner):
            if overheal:
                self.ranged_shield(owner, target, .60*overheal)
            if self.promoted_slot(owner) == 'leader_skill' and target['hp']-amount < .45*target['hp_max']:
                self.ranged_state(target, ('ranged_monsoon', owner['_owner_token']), 1, reduction=.30)
        elif event == 'damage_dealt' and target and (passive == 'santa_kill' or
                passive == 'six_katarina_p' and self.hero(target)):
            self.state(target).setdefault('master_assists', {})[state['index']] = owner
        elif event == 'death':
            assists = state.pop('master_assists', {})
            for contributor in assists.values():
                if contributor is source or contributor['hp'] <= 0:
                    continue
                if passive_effect(contributor) == 'six_katarina_p':
                    self.ranged_cd(contributor, '_skill_cd_leader', 1)
                    self.six_star_event(contributor, 'kill', owner)
                elif source and self._team_number(source)!=self._team_number(owner):
                    self.queue_santa_kill(contributor, owner)
            self.promoted_clone_end(owner)
        elif event == 'kill' and passive == 'six_katarina_p' and target and self.hero(target):
            self.ranged_cd(owner, '_skill_cd_leader', 1)

    def promoted_direct(self, owner, target, multiplier, kind, ctx, hp_bonus):
        slot = self.promoted_slot(owner)
        effect = skill_effect(ctx and ctx.get('skill'))
        if effect == 'garen_verdict' and slot == 'leader_skill' and kind == 3:
            hp_bonus += .18*self.captain_magnitude(ctx.get('skill'))*(target['hp_max']-target['hp'])
        elif effect == 'jarvan_rally' and slot == 'leader_skill':
            multiplier *= 1+.15*sum(bool(self._buff(ally, 'strong')) for ally in self.ranged_allies(owner))
        return multiplier, hp_bonus

    def promoted_incoming(self, target, amount, kind, source, dot_kind):
        if source is None or self._team_number(target) == self._team_number(source) or kind not in (1, 2, 3, 6, 7, 8):
            return amount
        if self.state(source).get('master_staccato_mute'):
            amount *= .70
        if not dot_kind and kind <= 3 and self.state(target).get('master_duel_guard') and abs(target['pos']-source['pos']) > 450:
            ctx = self._context(source)
            if ctx and ctx['kind'] == 'basic' and self._get_raw_attack_range(source) > 350:
                return 0
            if ctx and ctx['kind'] == 'active':
                amount *= 1-self.state(target)['master_duel_guard']['reduction']
        return amount
