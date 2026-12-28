"""Interactions between devoured skills, drawn ultimates and clock replays."""
import unittest
from pathlib import Path
from unittest.mock import patch

from battle_engine import base_unit
from gateway import load_game_config
from manual_ability_sim import SkillCompleteBattle


class LearnedFormsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cfg = Path(__file__).resolve().parents[1] / 'config/reconstruction/full-config.json'
        cls.cfg = load_game_config(cfg)['cfg']

    def unit(self, number, team=1, form='spec2', attack=5000, lane=0, leader=False):
        return base_unit(self.cfg, f'A_{number}_6', 99, 10, lane, .47, leader, team,
                         overrides=dict(battle_form=form, hp_max=2_000_000, hp=1_900_000, ap=attack))

    def match(self, number, *allies, foes=None, form='spec2'):
        battle = SkillCompleteBattle([self.unit(number, leader=True, form=form), *allies],
                                      foes or [self.unit(1007, 2)], config=self.cfg, seed=104,
                                      max_rounds=3, trace_abilities=True)
        return battle, battle.a

    def test_assist_gets_one_slot_and_healing_but_not_old_evolution(self):
        b, (kha, ally) = self.match(1097, self.unit(1096))
        victim = b.b[0]
        kha['hp'] = 200_000
        b.ranged_event(kha, 'damage_dealt', kha, victim, 500)
        victim['hp'] = 0
        b.ranged_event(victim, 'death', ally, victim)
        self.assertEqual(kha['hp'], 700_000)
        b.learn_take(kha, victim)
        self.assertEqual(len(b.state(kha)['learned_skills']), 1)
        self.assertNotIn('ranged_evolution', b.state(kha))
        self.assertIsNone(b.learn_take(kha, dict(victim, aid='A_2001_6')))

    def test_stolen_form_casts_in_order_without_stealing_passives_or_recursing(self):
        foes = [self.unit(1096, 2, form='spec1'), self.unit(1097, 2), self.unit(1095, 2)]
        b, (kha,) = self.match(1097, foes=foes)
        normal, passive = kha['skill'], kha['skillB']
        for victim in b.b:
            b.learn_take(kha, victim)
        kha['_skill_cd'] = 7
        self.assertTrue(b.ranged_repeat(kha))
        self.assertEqual([e['skill'] for e in b.ability_events if e['kind'] == 'borrowed_skill'],
                         [u['skill']['skid'] for u in b.b])
        # Gambler's first card is red, not yellow.
        self.assertEqual(b.state(kha)['ranged_card'], 2)
        self.assertIs(kha['skill'], normal)
        self.assertIs(kha['skillB'], passive)
        self.assertEqual((kha['battle_form'], kha['_skill_cd'], b._extra_depth), ('spec2', 7, 0))

    def test_kha_captain_steals_highest_attack_before_a_kill(self):
        b, (kha,) = self.match(1097, foes=[self.unit(1095, 2), self.unit(1096, 2, attack=50000)])
        self.assertTrue(b._apply_native_skill(kha, b.b, 'leader_skill'))
        self.assertGreater(b.b[1]['hp'], 0)
        self.assertEqual([e['target'] for e in b.ability_events if e['kind'] == 'devour'], ['A_1096_6'])
        self.assertEqual(b.state(kha)['ranged_card'], 1)

    def test_real_lethal_cast_refreshes_both_slots_in_devour_form_only(self):
        for form in ('balanced', 'spec1', 'spec2'):
            b, (kha,) = self.match(1097, form=form, foes=[self.unit(1096, 2), self.unit(1095, 2)])
            kha.update(hp=100000, _skill_cd=8)
            b.b[0]['hp'] = 1
            self.assertTrue(b._use_skill_slot(kha, b.b, 'leader_skill', '_skill_cd_leader'))
            self.assertEqual(b.b[0]['hp'], 0)
            if form == 'spec2':
                self.assertEqual((kha['hp'], kha['_skill_cd'], kha['_skill_cd_leader']), (600000, -1, -1))
                self.assertEqual(len(b.state(kha)['learned_skills']), 1)
            else:
                self.assertNotIn('learned_skills', b.state(kha))
                self.assertEqual(kha['_skill_cd'], 8)

    def test_fate_draws_locally_then_across_lanes_and_resets_pool(self):
        b, (tf, other, local) = self.match(1096, self.unit(1095, lane=1), self.unit(1097))
        rows = set(b._form_rows)
        for _ in range(3):
            self.assertTrue(b._apply_native_skill(tf, b.b, 'leader_skill'))
        self.assertEqual([e['target'] for e in b.ability_events if e['kind'] == 'draw_captain'],
                         ['A_1097_6', 'A_1095_6', 'A_1097_6'])
        self.assertEqual(set(b._form_rows), rows)
        for ally in [other, local]:
            self.assertIsNone(ally['leader_skill'])
            self.assertFalse(ally['leader'])

    def test_unavailable_ultimate_does_not_block_another_teammate(self):
        # Yasuo has no airborne target.
        b, (tf, _, clock) = self.match(1096, self.unit(1219), self.unit(1095, lane=1))
        self.assertTrue(b._apply_native_skill(tf, b.b, 'leader_skill'))
        self.assertEqual([e['target'] for e in b.ability_events if e['kind'] == 'draw_captain'], [clock['aid']])

    def test_drawing_zilean_can_replay_a_skill_but_cannot_schedule_an_echo(self):
        b, (tf, clock) = self.match(1096, self.unit(1095))
        b._on_round_start()
        b.state(tf)['clock_last'] = 'skill'
        self.assertTrue(b._apply_native_skill(tf, b.b, 'leader_skill'))
        self.assertEqual(b.state(tf)['ranged_card'], 1)
        self.assertNotIn('clock_repeat', b.state(clock))
        self.assertIsNone(clock['leader_skill'])

    def test_drawn_ultimate_uses_the_teammates_own_equipment(self):
        ally = self.unit(1095)
        ally['equipment_bonds_104'] = ['E_5010_6']
        b, (tf, clock) = self.match(1096, ally)
        b._on_round_start()
        clock['hp'] -= 100000
        self.assertTrue(b._apply_native_skill(tf, b.b, 'leader_skill'))
        self.assertEqual(clock['hp'], 1929538)
        self.assertIsNone(clock['leader_skill'])

    def test_six_roll_repeats_highest_attack_locally_and_solo_without_cooldown(self):
        b, (tf, low, high, remote) = self.match(1096, self.unit(1096), self.unit(1096, attack=30000),
                                               self.unit(1096, lane=1, attack=50000))
        high['_skill_cd'] = 4
        b.ranged_dice(tf, kill=True)
        self.assertEqual(b.state(high)['ranged_card'], 1)
        self.assertEqual(high['_skill_cd'], 4)
        for ally in (low, remote, tf):
            self.assertNotIn('ranged_card', b.state(ally))
        low['hp'] = high['hp'] = 0
        b.ranged_dice(tf, kill=True)
        self.assertEqual(b.state(tf)['ranged_card'], 1)

    def test_clock_repeats_highest_once_and_ignores_extra_casts(self):
        b, (clock, low, high) = self.match(1095, self.unit(1096), self.unit(1096, attack=30000))
        b._on_round_start()
        self.assertTrue(b._apply_native_skill(low, b.b))
        self.assertTrue(b.ranged_repeat(high))
        self.assertNotIn('clock_repeat', b.state(clock))
        for _ in range(2):
            self.assertTrue(b._apply_native_skill(high, b.b))
        self.assertIs(b.state(clock)['clock_repeat'], high)
        with patch.object(b, 'ranged_repeat', wraps=b.ranged_repeat) as replay:
            b._on_round_end()
            b._on_round_end()
            replay.assert_called_once_with(high)
        self.assertNotIn('clock_repeat', b.state(clock))

    def test_clock_loses_dead_and_departed_targets(self):
        for change in (dict(hp=0), dict(line=1)):
            b, (clock, ally) = self.match(1095, self.unit(1096))
            b._on_round_start()
            self.assertTrue(b._apply_native_skill(ally, b.b))
            ally.update(change)
            b._on_round_end()
            self.assertEqual(b.state(ally)['ranged_card'], 1)
            self.assertNotIn('clock_repeat', b.state(clock))

    def test_clock_restores_only_missing_health_and_replays_latest_action(self):
        b, (clock, tf, dead, ranged) = self.match(1095, self.unit(1096), self.unit(1097), self.unit(1096))
        b._on_round_start()
        self.assertTrue(b._apply_native_skill(tf, b.b))
        b.learn_record(ranged, 'basic')
        dead['hp'], clock['hp'], tf['hp'] = 0, 2_000_000, 10_000
        tf['_skill_cd'] = 3
        with patch.object(b, '_basic_attack', wraps=b._basic_attack) as attack:
            self.assertTrue(b._apply_native_skill(clock, b.b, 'leader_skill'))
            attack.assert_called_once_with(ranged, b.b[0])
        self.assertEqual([u['hp'] for u in (clock, tf, dead)], [2_000_000, 1_900_000, 0])
        self.assertEqual((tf['_skill_cd'], b.state(tf)['ranged_card']), (3, 2))

    def test_clock_normal_resets_only_longest_other_small_cooldown(self):
        b, (clock, low, high) = self.match(1095, self.unit(1096), self.unit(1097))
        clock['_skill_cd'], low['_skill_cd'], high['_skill_cd'] = 9, 2, 4
        high['_skill_cd_leader'] = 6
        self.assertTrue(b._apply_native_skill(clock, b.b))
        self.assertEqual((clock['_skill_cd'], low['_skill_cd'], high['_skill_cd'], high['_skill_cd_leader']),
                         (9, 2, -1, 6))


if __name__ == '__main__':
    unittest.main()
