"""End-to-end snapshot and skill checks for damage-role battle forms."""
import json
from pathlib import Path
import re
import unittest
from unittest.mock import patch

from battle_engine import base_unit
from battle_forms import form_snapshot
from gateway import load_game_config
from manual_ability_sim import SkillCompleteBattle

ROOT = Path(__file__).resolve().parents[1]
ROSTER = json.loads(Path(__file__).with_name('roster_forms.json').read_text('utf-8'))
CARDS = [aid for aid, spec in ROSTER.items() if spec[0] == 'b']


class DamageFormsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = load_game_config(ROOT / 'config/reconstruction/full-config.json')['cfg']

    def arena(self, number, spec, *, leader=True):
        unit = base_unit(self.cfg, f'A_{number}_6', 60, 10, 0, .5, leader, 1,
                         overrides={'battle_form': f'spec{spec}'})
        unit.update(pos=1700, ap=1000, hp=55000, hp_max=100000)

        def dummy(side, index, line, pos, hp):
            return dict(aid='A_1008_6', isme=side==1, tpl=[1, 1, 1, 0, 500], line=line, pos=pos,
                        lv=60, ap=500+index, hp=hp, hp_max=100000, de_ph=0, de_ma=0, new_4attrs={})

        targets = [(0, 1500, 100000), (0, 1330, 65000), (0, 1200, 45000), (1, 1500, 100000)]
        battle = SkillCompleteBattle(
            [unit, dummy(1, 0, 0, 1950, 42000), dummy(1, 1, 0, 2250, 96000)],
            [dummy(2, i, *row) for i, row in enumerate(targets)],
            config=self.cfg, trace_abilities=True,
        )
        battle.rng.get_random = lambda *args: 99
        battle._roll_attack = lambda *args, **kwargs: 1
        return battle, battle.a[0], battle.b

    def cast(self, battle, unit, slot='skill'):
        self.assertTrue(battle._apply_native_skill(unit, battle.opponents(unit), slot))

    def test_all_skills_have_valid_graded_text_and_private_actions(self):
        self.assertEqual(len(CARDS), 49)
        for aid in CARDS:
            hero = self.cfg['avatar'][aid]
            balanced, first, second = hero['battleForms']
            self.assertFalse(balanced.get('skillOverrides'))
            for form in (first, second):
                with self.subTest(aid=aid, form=form['id']):
                    self.assertTrue(form['skillOverrides'])
                    for sid, row in form['skillOverrides'].items():
                        self.assertIsNot(row['skill'], self.cfg['skill'][sid]['skill'])
                        self.assertNotIn('\n', row['formInfo'])
                        for rank in (1, 5, 10):
                            steps = form_snapshot(self.cfg, form, sid, rank)['skills']
                            for action, col in re.findall(r'\{(?:rank|flat):(\d+):(\d+)\}', row['formInfo']):
                                self.assertIsInstance(steps[int(action)][int(col)], (float, int))
                            for a, column, step in row.get('skillUp') or []:
                                self.assertAlmostEqual(steps[a][column],
                                                       row['skill'][a][column]+(rank-1)*step)

    def test_all_specializations_can_cast_as_members_and_captains(self):
        for aid in CARDS:
            for spec in (1, 2):
                for leader in (False, True):
                    with self.subTest(aid=aid, spec=spec, leader=leader):
                        b, unit, targets = self.arena(aid.split('_')[1], spec, leader=leader)
                        self.assertEqual(unit['battle_form'], f'spec{spec}')
                        self.assertEqual(bool(unit.get('leader_skill')), leader)
                        self.cast(b, unit)
                        b._basic_attack(unit, targets[0])
                        if leader:
                            b._apply_native_skill(unit, b.opponents(unit), 'leader_skill')

    def test_lee_burst_scales_and_guard_has_two_charges(self):
        b, unit, enemies = self.arena(1026, 1)
        self.assertEqual(unit['skill']['pl'][0], 0)
        sid = unit['skill']['skid']
        first = self.cfg['avatar'][unit['aid']]['battleForms'][1]
        for level, first_ratio, chase in ((1, 1.75, 4.5), (10, 3.5, 9)):
            actions = form_snapshot(self.cfg, first, sid, level)['skills']
            self.assertAlmostEqual(actions[0][1], first_ratio)
            self.assertAlmostEqual(actions[2][1]+actions[2][4], chase)
        self.cast(b, unit)
        self.assertEqual((unit['hp'], b._buff_value(unit, 'shield')), (55000, 0))
        b, unit, enemies = self.arena(1026, 2)
        self.cast(b, unit)
        initial = unit['hp']
        for expected in (1, 2, 2):
            b._basic_attack(unit, enemies[0])
            self.assertEqual(unit['hp'], initial+expected*15000)
        self.assertEqual(enemies[1]['hp'], 65000)
        self.assertFalse(b._buff(enemies[0], 'weak'))
        self.cast(b, unit)
        self.assertEqual(b.state(unit)['six_lee_armed'], 2)
        initial = unit['hp']
        b.six_followup_punch_b(unit, enemies[0], False)
        self.assertEqual(unit['hp'], initial)
        self.assertEqual(b.state(unit)['six_lee_armed'], 1)

    def test_plasma_and_shared_hunter_form(self):
        b, unit, enemies = self.arena(1801, 1)
        for _ in range(2):
            self.cast(b, unit)
        self.assertEqual([r['missiles'] for r in b.ability_events if r['kind']=='kaisa_volley'], [6, 6])
        b, unit, enemies = self.arena(1801, 2)
        b._basic_attack(unit, enemies[0])
        b._basic_attack(unit, enemies[0])
        self.assertEqual([r['raw'] for r in b.ability_events if r['kind']=='kaisa_plasma_burst'], [30000])
        b, unit, _ = self.arena(1223, 2)
        self.cast(b, unit, 'leader_skill')
        self.assertEqual(b.a[-1]['battle_form'], 'spec2')
        self.assertIsNone(b.a[-1]['leader_skill'])

    def test_heart_arrows_and_basic_share_the_limit(self):
        for spec in (1, 2):
            b, unit, enemies = self.arena(1206, spec)
            self.cast(b, unit)
            mark = b.state(enemies[2])['batch_vayne_rings', b.state(unit)['index']]
            self.assertEqual(mark['count'], 2)
            b._basic_attack(unit, enemies[2])
            self.assertEqual(mark['triggers'], spec)
            self.assertEqual(unit['hp'], 55000 if spec==1 else 58600)
            self.cast(b, unit)
            self.assertLessEqual(mark['triggers'], 2)

    def test_night_shield_only_changes_normal_wave(self):
        b, unit, enemies = self.arena(1802, 2)
        b._roll_attack = lambda *args, **kwargs: 2
        self.cast(b, unit)
        self.assertEqual(b._buff_value(unit, 'shield'), 31500)
        self.assertFalse(any(e['kind']=='yasuo_crit_true' for e in b.ability_events))
        self.cast(b, unit, 'leader_skill')
        self.assertEqual(sum(e['kind']=='yasuo_crit_true' for e in b.ability_events), 3)

    def test_first_impact_and_shield_order(self):
        b, unit, enemies = self.arena(1007, 1)
        self.cast(b, unit)
        self.assertEqual([b._buff_value(u, 'shield') for u in b.a], [25000]*3)
        self.assertFalse(any(b._buff(u, 'stun') for u in enemies))
        b, unit, enemies = self.arena(1009, 1)
        self.cast(b, unit)
        self.assertTrue(b._buff(enemies[0], 'stun'))
        self.assertEqual(b._buff_value(unit, 'shield'), 12000)
        b, unit, enemies = self.arena(1017, 1)
        self.cast(b, unit)
        self.assertEqual([b._buff_value(u, 'shield') for u in b.a], [90000, 45000, 0])

    def test_charged_jax_still_counterattacks_on_dodge(self):
        battle, owner, foes = self.arena(1008, 2, leader=False)
        self.cast(battle, owner)
        before = owner['hp'], foes[0]['hp']
        battle._emit_mod_event(owner, 'dodge', foes[0], owner)
        self.assertGreater(owner['hp'], before[0])
        self.assertLess(foes[0]['hp'], before[1])

    def test_jax_checks_the_original_shield_on_his_next_action(self):
        for broken in (False, True):
            b, unit, enemies = self.arena(1008, 2, leader=False)
            self.cast(b, unit)
            self.assertEqual(enemies[1]['hp'], 65000)
            if broken:
                b._remove_buff(unit, 'shield')
                b._add_buff(unit, 'shield', 2, 50000, source=unit)
            unit['_skill_cd'] = 5
            b._run_unit_turn(unit, {1:b.a, 2:b.b}, 1)
            self.assertEqual(enemies[1]['hp'] < 65000, not broken)
            self.assertNotIn('_jax_followup_b', unit)

    def test_dragon_rage_gate_and_stat_exchange(self):
        for spec, initial, gate, new_hp in ((1, 60, 100, 145000), (2, 0, 150, 200000)):
            b, unit, _ = self.arena(1054, spec)
            defense = unit['de_ph']
            for _ in range((gate-initial)//5-1):
                b.six_next_rage(unit)
            self.assertFalse(b.state(unit).get('next_dragon'))
            b.six_next_rage(unit)
            self.assertEqual(unit['hp_max'], new_hp)
            self.assertEqual(unit['de_ph'], defense if spec==1 else int(defense*1.5))

    def test_skill_attachments_are_not_proc_chains(self):
        b, unit, enemies = self.arena(1115, 1)
        with patch.object(b, '_native_damage', wraps=b._native_damage) as hit:
            self.cast(b, unit)
            self.assertEqual(len(hit.call_args_list), 3)
            self.assertTrue(all(c.args[1] is enemies[0] for c in hit.call_args_list))
        b, unit, enemies = self.arena(1053, 1)
        with patch.object(b, '_native_damage', wraps=b._native_damage) as hit:
            b._basic_attack(unit, enemies[0])
            self.assertEqual(len(hit.call_args_list), 1)
            self.assertEqual(hit.call_args.args[2], 7)

    def test_mystic_shot_has_one_target_and_moonsilver_has_600_reach(self):
        for spec in (1, 2):
            b, unit, enemies = self.arena(1021, spec)
            self.cast(b, unit)
            self.assertLess(enemies[0]['hp'], 100000)
            self.assertEqual([u['hp'] for u in enemies[1:]], [65000, 45000, 100000])

            b, unit, enemies = self.arena(1086, spec)
            self.assertEqual(b._get_range(unit), 600 if spec == 2 else 350)
            enemies[1]['pos'] = unit['pos'] - 580
            enemies[2]['pos'] = unit['pos'] - 650
            b._basic_attack(unit, enemies[0])
            self.assertEqual(enemies[1]['hp'] < 65000, spec == 2)
            self.assertEqual(enemies[2]['hp'], 45000)
