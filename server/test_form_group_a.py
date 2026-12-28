"""Combat checks for guardian and role-change forms, through the live skill dispatcher."""

import json
import math
import re
import unittest
from pathlib import Path

from battle_engine import base_unit
from battle_forms import form_snapshot
from gateway import load_game_config
from manual_ability_sim import SkillCompleteBattle


class GuardianFormTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        cls.cfg = load_game_config(root / 'config/reconstruction/full-config.json')['cfg']
        cards = json.loads(Path(__file__).with_name('roster_forms.json').read_text('utf-8'))
        cls.cards = [aid for aid, row in cards.items() if row[0] == 'a']

    def battle(self, aid, spec=1, level=10):
        def unit(side, lane=0):
            return base_unit(self.cfg, 'A_1002_6', 50, 10, lane, .5, False, side)

        if isinstance(aid, int):
            aid = f'A_{aid}_6'
        choice = f'spec{spec}' if spec else 'balanced'
        captain = base_unit(self.cfg, aid, 99, level, 0, .5, True, 1,
                            overrides={'battle_form': choice})
        battle = SkillCompleteBattle([captain, unit(1), unit(1), unit(1, 1)],
                                     [unit(2), unit(2), unit(2), unit(2, 1)], config=self.cfg)
        for index, enemy in enumerate(battle.b):
            enemy.update(pos=1000 - index * 30, hp=5000000, hp_max=5000000)
        for index, ally in enumerate(battle.a):
            ally.update(pos=1050 + index * 30, hp=51000 - index * 1000,
                        hp_max=150000, ap=1000 * (index + 1))
        self.assertEqual(battle.a[0]['battle_form'], choice)
        return battle, battle.a[0]

    def cast(self, battle, captain, leader=False):
        slot, cd = ('leader_skill', '_skill_cd_leader') if leader else ('skill', '_skill_cd')
        captain[cd] = -1
        self.assertTrue(battle._use_skill_slot(captain, battle.b, slot, cd))

    def test_personal_tooltip_values_at_both_rank_extremes(self):
        self.assertEqual(len(self.cards), 46)
        for aid in self.cards:
            balanced, first, second = self.cfg['avatar'][aid]['battleForms']
            self.assertFalse(balanced.get('skillOverrides'))
            for form in first, second:
                self.assertTrue(form['skillOverrides'])
                for sid, row in form['skillOverrides'].items():
                    self.assertIsNot(row, self.cfg['skill'][sid])
                    self.assertTrue(row['formInfo'])
                    for level in (1, 10):
                        with self.subTest(aid=aid, form=form['id'], sid=sid, level=level):
                            snapshot = form_snapshot(self.cfg, form, sid, level)
                            for act, path in re.findall(r'\{(?:flat|rank):(\d+):([\d.]+)\}', row['formInfo']):
                                value = snapshot['skills'][int(act)]
                                for key in path.split('.'):
                                    value = value[int(key)]
                                self.assertTrue(math.isfinite(value))

    def test_all_specializations_cast_with_auto_attacks_and_run_turns(self):
        for aid in self.cards:
            for spec in (1, 2):
                with self.subTest(aid=aid, spec=spec):
                    battle, captain = self.battle(aid, spec)
                    self.cast(battle, captain)
                    battle._basic_attack(captain, battle.b[0])
                    # Senna's captain action is gated by previous shots.
                    captain['_senna_shots'] = 99
                    self.cast(battle, captain, leader=True)
                    battle.max_rounds = 8
                    battle.run()

    def test_garen_protects_against_direct_damage_only_and_will_is_separate(self):
        battle, captain = self.battle(1201)
        ally = battle.garen_partner(captain)
        deficit = captain['hp_max'] - captain['hp']
        self.assertEqual(battle.garen_damage(ally, 1000, battle.b[0], direct=False), 1000)
        self.assertEqual(captain['hp_max'], 150000)
        self.assertEqual(battle.garen_damage(ally, 1000, battle.b[0], direct=True), 100)
        self.assertEqual(captain['hp_max'] - captain['hp'], deficit + 540)
        battle, captain = self.battle(1201, 2)
        self.cast(battle, captain)
        self.assertNotIn('shield', captain.get('_buffs', {}))
        self.assertEqual(battle.garen_partner(captain)['_buffs']['shield'].value, 15000)

    def test_kayle_support_and_fixed_range(self):
        battle, captain = self.battle(1120)
        self.cast(battle, captain)
        patient = battle.a[2]
        self.assertEqual(patient['hp'], 73300)
        self.assertEqual(patient['_buffs']['shield'].value, 52500)
        self.assertEqual(battle._purify_layers(patient), 1)
        self.cast(battle, captain, leader=True)
        remote = battle.a[3]
        battle._injured(remote, 1000, 3, source=battle.b[0])
        self.assertEqual(remote['hp'], 48000)
        battle.round_index += 1
        battle._injured(remote, 1000, 3, source=battle.b[0])
        self.assertEqual(remote['hp'], 47000)
        battle, captain = self.battle(1120, 2)
        for turn in (1, 10):
            battle.round_index = turn
            self.assertEqual(battle._get_range(captain), 1800)
            self.assertEqual(battle.six_batch_kayle_stage(captain), 2)
        for spec in (1, 2):
            battle, captain = self.battle(1120, spec)
            for turn in (12, 16):
                battle.round_index = turn
                self.assertEqual(battle.six_batch_kayle_stage(captain), turn // 4)

    def test_akali_first_form_still_reacts_to_dodges(self):
        battle, owner = self.battle(1015, 1)
        before = owner['hp'], battle.b[0]['hp']
        battle._emit_mod_event(owner, 'dodge', battle.b[0], owner)
        self.assertGreater(owner['hp'], before[0])
        self.assertLess(battle.b[0]['hp'], before[1])

    def test_global_protection_and_local_nurse_counter(self):
        for aid, spec, healing in [(1208, 2, 3000), (1221, 1, 37500)]:
            battle, captain = self.battle(aid, spec)
            if aid == 1221:
                battle._add_buff(captain, 'weak', 1, 1, source=battle.b[0])
            else:
                from unittest.mock import patch
                with patch.object(battle, '_hostile_effect_lands', return_value=True):
                    self.cast(battle, captain)
            for index, ally in enumerate(battle.a):
                self.assertEqual(ally['hp'], 51000 - index * 1000 + healing)
                shield = ally['_buffs']['shield']
                self.assertEqual((shield.value, shield.round), (37500, 2))
            for enemy in battle.b:
                expected = int(healing * .25 * battle._attack[21]) if aid == 1208 and enemy['line'] == captain['line'] else 0
                self.assertEqual(enemy['hp'], 5000000-expected)
                self.assertFalse(enemy.get('_buffs'))
                self.assertFalse(enemy.get('_manual_dots'))

    def test_passive_cooldown_extra_tick_requires_yasuo_critical(self):
        for hero, spec, ticks in [(1001, 2, 0), (1119, 1, 1), (1119, 2, 2)]:
            battle, owner = self.battle(hero, spec)
            owner['_skill_cd_b'] = 5
            for event in ('turn_end', 'hit', 'damage_taken'):
                battle._emit_mod_event(owner, event, owner, battle.b[0])
                self.assertEqual(owner['_skill_cd_b'], 5, (hero, event))
            battle._emit_mod_event(owner, 'crit', owner, battle.b[0])
            self.assertEqual(owner['_skill_cd_b'], 5 - ticks, hero)

    def test_annie_protection_includes_statuses_until_recipient_turn(self):
        battle, annie = self.battle(1221, 1)
        ally = battle.a[-1]
        battle._add_buff(annie, 'weak', 1, 1, source=battle.b[0])
        state = battle.state(ally)
        self.assertEqual(state['annie_until'], state['serial'] + 1)
        for key in ('ranged_polymorph', 'ranged_blind', 'skin_rework_blind', 'ranged_disarm'):
            self.assertFalse(battle.ranged_state(ally, key, 1, debuff=True), key)
            self.assertNotIn(key, state)
        self.assertTrue(battle.ranged_state(ally, 'ranged_eye', 1))
        state['serial'] += 1
        self.assertTrue(battle.ranged_state(ally, 'ranged_polymorph', 1, debuff=True))

    def test_defensive_forms_match_native_preflight_with_no_enemy_in_reach(self):
        import shutil
        import subprocess
        from test_stat_power_103 import methods
        cases = []
        for hero, can_cast in ((1085, 'ftbCanCast106'), (1108, 'ftcCanCast106'), (1086, 'sixNextCanCast105')):
            for spec in (0, 1, 2):
                for distance in (500, 2000, None):
                    battle, unit = self.battle(hero, spec)
                    unit.update(pos=500, _skill_cd=-1)
                    for enemy in battle.b:
                        enemy['pos'] = 500 + (distance or 100)
                        enemy['line'] = int(distance is None)
                    skill = unit['skill']
                    ok = bool(battle._use_skill_slot(unit, battle.b, 'skill', '_skill_cd'))
                    self.assertEqual(ok, distance == 500 or spec == 2, (hero, spec, distance))
                    if hero == 1086:
                        self.assertEqual('shield' in unit.get('_buffs', {}), ok)
                    if spec == 2 and hero == 1085:
                        self.assertEqual(unit['_buffs']['taunt'].round, 2)
                        self.assertEqual(unit['_buffs']['steel'].round, 2)
                    cases.append([can_cast, unit['battle_form'], skill['skills'][0][1],
                                  skill['pl'][2], distance, ok])
        code = methods('137_Avatar.as', dict(specializationIndex='', hasSpecialization='index',
                       ftbCanCast106='kind,distance', ftcCanCast106='kind,distance',
                       ftcPoppyGuard106='kind', sixNextCanCast105='kind,distance'))
        script = """
const {code,cases}=JSON.parse(require('fs').readFileSync(0,'utf8'));
for(const [method,id,kind,reach,distance,expected] of cases){
  const lane = limit => distance!==null && distance<=limit ? [{}] : [];
  const unit = {hp:1, abilityState:{}, battleForm:{id}, sixStarLane105:lane, ftcLane106:lane};
  for(const [name,[params,body]] of Object.entries(code))
    unit[name] = new Function(params,'with(this){'+body+'}');
  require('assert').strictEqual(unit[method](kind,reach),expected,[id,kind,distance].join(' '));
}
"""
        run = subprocess.run([shutil.which('node'), '-e', script], input=json.dumps(dict(code=code, cases=cases)),
                             text=True, capture_output=True, encoding='utf8')
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_ally_effects_do_not_reuse_the_enemy_group(self):
        for aid in (1022, 1078):
            battle, owner = self.battle(aid, 2)
            self.cast(battle, owner)
            for i, ally in enumerate(battle.a[1:3]):
                if aid == 1022:
                    self.assertGreater(ally['hp'], 50000 - 1000*i)
                else:
                    self.assertTrue(battle._buff(ally, 'shield') and battle._buff(ally, 'strong'))
            hero = self.cfg['avatar'][f'A_{aid}_6']
            base = hero['pl'][10]
            self.assertTrue(self.cfg['skill'][base]['actionTargetGroups'][0])
            # The native client intersects targets with the first action in a group.
            for sid, row in hero['battleForms'][2]['skillOverrides'].items():
                if row['skill'][1:2] and row['skill'][1][0] in ('heal_damage_sum', 'caster_ap_shield'):
                    with self.subTest(aid=aid, sid=sid):
                        self.assertFalse(any(row['actionTargetGroups'][:3]))

    def test_exposure_ends_when_the_caster_dies(self):
        from winter_skin_battle_106 import exposed, apple_incoming, apple_death
        battle, owner = self.battle(1204, 2)
        ally = battle.a[1]
        self.cast(battle, owner)
        target, = [u for u in battle.b if exposed(battle, u)]
        self.assertEqual(apple_incoming(battle, ally, target, 100), 150)
        owner['hp'] = 0
        self.assertIsNone(exposed(battle, target))
        self.assertEqual(apple_incoming(battle, ally, target, 100), 100)
        apple_incoming(battle, target, ally, 100)
        self.assertFalse(battle._buff(ally, 'shield'))
        before = [u['hp'] for u in battle.a]
        apple_death(battle, target)
        self.assertEqual([u['hp'] for u in battle.a], before)

    def test_annie_equipment_scales_both_burns_once(self):
        aid = 'A_1029_6'
        hero = self.cfg['avatar'][aid]
        form = hero['battleForms'][2]
        base = hero['pl'][10]
        variants = self.cfg['system_simple']['equipment_skill_variants_104'][aid][base]
        for level in (1, 10):
            plain = form_snapshot(self.cfg, form, base, level)['skills']
            self.assertEqual(plain[0][2], plain[1][2])
            for key, sid in variants.items():
                if 'E_1022_6' in key.split('|'):
                    buffs = form_snapshot(self.cfg, form, sid, level)['skills']
                    for index in (0, 1):
                        self.assertAlmostEqual(buffs[index][2], plain[index][2] * 1.24)

    def test_hook_equipment_scales_defense_not_damage(self):
        aid = 'A_1032_6'
        hero = self.cfg['avatar'][aid]
        skill = hero['pl'][10]
        form = hero['battleForms'][2]
        simple = self.cfg['system_simple']
        variants = simple['equipment_skill_variants_104'][aid][skill]
        item = next(e for e in simple['equipment_bonds_104'][aid] if e['slot'] == 'normal')
        for rank in (1, 10):
            base = form_snapshot(self.cfg, form, skill, rank)['skills'][0]
            equipped = form_snapshot(self.cfg, form, variants[item['equipment']], rank)['skills'][0]
            self.assertEqual(base[4], equipped[4])
            self.assertAlmostEqual(base[5] * (1 + item['strength']), equipped[5])

    def test_thresh_hook_purify_window_and_target(self):
        from unittest.mock import patch
        for enhanced in (False, True):
            battle, owner = self.battle(1032, 2)
            front, carry, _, remote = battle.b
            carry['ap'], remote['ap'] = 45000, 65000
            if enhanced:
                battle.add_purify_charges(carry, 2)
                battle._add_buff(carry, 'strong', 3, .5, source=remote)
            with patch.object(battle, '_roll_attack', return_value=1):
                self.cast(battle, owner)
            self.assertEqual(front['hp'], front['hp_max'])
            self.assertEqual(remote['hp'], remote['hp_max'])
            self.assertLess(carry['hp'], carry['hp_max'])
            self.assertEqual(battle._buff(carry, 'stun').round, 3 if enhanced else 1)
            self.assertIsNone(battle._buff(carry, 'strong'))
            if enhanced:
                for turn in range(3):
                    battle.round_index = turn
                    battle.add_purify_charges(carry, 4)
                    self.assertEqual(battle._purify_layers(carry), 0)
                    self.assertIsNotNone(battle._buff(carry, 'stun'))
                battle.round_index = 3
                battle.add_purify_charges(carry, 4)
                self.assertGreater(battle._purify_layers(carry), 0)

    def test_poppy_guard_needs_no_enemy_in_range(self):
        for spec in (1, 2):
            battle, poppy = self.battle(1108, spec)
            poppy['pos'] = 500
            for enemy in battle.b:
                enemy['pos'] = 2500
            ally = battle.a[2]
            poppy['_skill_cd'] = -1
            cast = battle._use_skill_slot(poppy, battle.b, 'skill', '_skill_cd')
            self.assertEqual(bool(cast), spec == 2)
            for unit in battle.a:
                shield = unit.get('_buffs', {}).get('shield')
                if spec == 2 and (unit is poppy or unit is ally):
                    self.assertEqual((shield.value, shield.round), (60000, 2))
                else:
                    self.assertIsNone(shield)
            self.assertEqual(poppy['pos'], 500)

    def test_single_target_stun_and_repel_lock(self):
        for aid, duration in [(1221, 1), (1013, 2)]:
            battle, captain = self.battle(aid, 2 if aid == 1221 else 1)
            self.cast(battle, captain)
            self.assertEqual(battle.b[0]['_buffs']['stun'].round, duration)
            for enemy in battle.b[1:]:
                self.assertNotIn('stun', enemy.get('_buffs', {}))
                self.assertEqual(enemy['hp'], 5000000)
            if aid == 1013:
                self.assertNotEqual(battle.b[0]['pos'], 1000)
                key = ('master_conductive', battle.state(captain)['index'])
                self.assertIn(key, battle.state(battle.b[0]))

    def test_lane_and_global_policies_and_polar_opening(self):
        for aid, spec in [(1002, 1), (1029, 2)]:
            battle, captain = self.battle(aid, spec)
            battle.b[2]['ap'] = 9000
            battle.b[3]['ap'] = 12000
            self.cast(battle, captain)
            if aid == 1002:
                self.assertEqual([u['hp'] < 5000000 for u in battle.b], [False, False, True, False])
            else:
                self.assertEqual([len(u.get('_manual_dots', [])) for u in battle.b], [0, 0, 0, 2])
        battle, captain = self.battle(1202)
        self.assertEqual(battle.state(captain)['polar_count'], 4)
        battle, captain = self.battle(1202, 2)
        self.cast(battle, captain)
        self.assertEqual([u['hp'] < 5000000 for u in battle.b], [True, False, False, False])

    def test_dj_aura_is_lane_only_and_trades_away_focus(self):
        from winter_skin_battle_106 import aura

        damage = []
        for spec, expected in [(1, 5000), (2, 7000)]:
            battle, captain = self.battle(1228, spec)
            captain['new_4attrs'] = dict(hit=10000, flee=0, crit=0, tough=0)
            self.assertEqual(aura(battle, battle.a[1], 'hit'), expected)
            self.assertEqual(aura(battle, battle.a[3], 'hit'), 0)
            self.assertEqual(aura(battle, captain, 'hit'), 0)
            battle._basic_attack(captain, battle.b[0])
            damage.append(5000000 - battle.b[0]['hp'])
        self.assertGreater(damage[0], damage[1])

    def test_rakan_partner_protection_expires_and_excludes_dots(self):
        from champion_rakan_battle import incoming_damage

        battle, captain = self.battle(1810, 2)
        self.cast(battle, captain)
        self.assertEqual([incoming_damage(battle, u, 1000, 1, None) for u in battle.a],
                         [300, 1000, 400, 1000])
        partner = battle.a[2]
        self.assertEqual(incoming_damage(battle, partner, 1000, 1, 'burn'), 1000)
        battle.state(partner)['serial'] += 1
        self.assertEqual(incoming_damage(battle, partner, 1000, 1, None), 1000)

    def test_summon_replacement_is_per_form(self):
        for spec, alive in [(1, [600000]), (2, [150000, 150000])]:
            battle, captain = self.battle(1212, spec)
            self.cast(battle, captain)
            self.cast(battle, captain)
            self.assertEqual([u['hp_max'] for u in battle.a[4:] if u['hp'] > 0], alive)


if __name__ == '__main__':
    unittest.main()
