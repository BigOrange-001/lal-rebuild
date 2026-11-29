from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from battle_engine import base_unit
from gateway import load_game_config
from manual_ability_sim import SkillCompleteBattle


CONFIG = Path(__file__).resolve().parents[1] / 'config/reconstruction/full-config.json'


class FighterTankATests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = load_game_config(CONFIG)['cfg']

    def arena(self, hero, *, enemy='A_1008_6'):
        owner = base_unit(self.cfg, f'A_{hero}_6', 60, 10, leader=True, team=1)
        owner.update(pos=1700, hp=50_000, hp_max=100_000, ap=1000, de_ph=0, de_ma=0)
        ally = base_unit(self.cfg, 'A_1008_6', 60, 10, team=1)
        ally.update(pos=1990, hp=100_000, hp_max=100_000)
        enemies = [
            dict(base_unit(self.cfg, enemy, 60, 10, team=2),
                 pos=1510 - 45 * i, hp=100_000, hp_max=100_000, de_ph=0, de_ma=0)
            for i in range(3)
        ]
        battle = SkillCompleteBattle([owner, ally], enemies, config=self.cfg)
        battle.rng.get_random = lambda *_: 9999
        return battle, battle.a[0], battle.b

    @staticmethod
    def cast(battle, owner, slot='skill'):
        cd = '_skill_cd' if slot == 'skill' else '_skill_cd_leader'
        owner[cd] = -1
        return battle._use_skill_slot(owner, battle.opponents(owner), slot, cd)

    def test_tryndamere_crit_cooldown_cleanse_and_lethal_floor(self):
        battle, owner, enemies = self.arena(1028)
        state = battle.state(owner)
        with patch.object(battle, '_roll_attack', return_value=2):
            self.assertTrue(self.cast(battle, owner))
            self.assertEqual(owner['_skill_cd'], 1)
            self.assertGreater(owner['hp'], 50_000)
        battle._add_buff(owner, 'weak', 3, .2)
        battle._add_buff(owner, 'root', 3)
        self.assertTrue(self.cast(battle, owner, 'leader_skill'))
        self.assertFalse(battle._buff(owner, 'weak'))
        self.assertFalse(battle._rooted(owner))
        for _ in range(5):
            battle._injured(owner, 1_000_000, 1, source=enemies[0])
            self.assertEqual(owner['hp'], 1)
        self.assertEqual(state['fta_trynd_undying']['stacks'], 4)
        before = enemies[0]['hp']
        battle.turn_start(owner)
        self.assertEqual(enemies[0]['hp'], before)
        battle.turn_start(owner)
        self.assertNotIn('fta_trynd_undying', state)
        self.assertLess(enemies[0]['hp'], before)
        self.assertEqual(owner['hp'], 25_001)

    def test_jayce_changes_reach_and_captain_amplifies_both_passive_modes(self):
        battle, owner, enemies = self.arena(1041)
        state = battle.state(owner)
        self.assertEqual(battle._get_range(owner), 600)
        self.assertTrue(battle._is_ranged_skill_caster(owner))
        self.assertTrue(self.cast(battle, owner, 'leader_skill'))
        self.assertFalse(state['jayce_hammer'])
        self.assertTrue(self.cast(battle, owner))
        self.assertEqual(battle._get_range(owner), 350)
        self.assertFalse(battle._is_ranged_skill_caster(owner))
        self.assertEqual(battle._buff_value(owner, 'steel'), .5)
        self.assertAlmostEqual(battle._buff_value(owner, 'shield') /
                               battle._precision_recovery(owner), 24_000, delta=1)
        self.assertFalse(state.get('jayce_shield_bonus'))
        self.assertTrue(self.cast(battle, owner))
        self.assertEqual(battle._get_range(owner), 600)
        self.assertAlmostEqual(battle._buff_value(battle.a[1], 'strong'), .375)
        self.assertEqual(battle._buff_value(battle.a[1], 'hitup'), 4500)
        self.assertFalse(state.get('jayce_gate_bonus'))

    def test_renekton_feeds_on_effective_sustain_and_removes_shields_on_red_rage(self):
        battle, owner, enemies = self.arena(1101)
        state = battle.state(owner)
        self.assertTrue(self.cast(battle, owner))
        self.assertEqual(state['renek_rage'], 0)
        enemies[0]['hp'] = enemies[0]['hp_max']
        battle._injured(enemies[0], 1000, 4, source=enemies[0])
        self.assertEqual(state['renek_rage'], 0)
        for target in enemies:
            battle._add_buff(target, 'shield', 2, 2000, source=target)
            battle._injured(target, 1000, 4, source=target)
        self.assertEqual(state['renek_rage'], 45)
        battle.round_index += 1
        battle._add_buff(enemies[0], 'shield', 2, 3000, source=enemies[0])
        self.assertEqual(state['renek_rage'], 60)
        self.assertTrue(self.cast(battle, owner))
        self.assertEqual(state['renek_rage'], 10)
        for target in enemies:
            self.assertEqual(battle._buff_value(target, 'shield'), 0)
            self.assertEqual(battle._buff_value(target, 'curse'), 4)
        self.assertTrue(self.cast(battle, owner, 'leader_skill'))
        self.assertEqual(owner['hp_max'], 130_000)
        for expected in (75, 90, 100):
            battle.turn_start(owner)
            self.assertEqual(state['renek_rage'], expected)
        battle.turn_start(owner)
        self.assertEqual(owner['hp_max'], 100_000)

    def test_aatrox_skill_arms_blade_and_death_extends_once(self):
        battle, owner, enemies = self.arena(1113)
        state = battle.state(owner)
        self.assertTrue(self.cast(battle, owner, 'leader_skill'))
        self.assertTrue(state['aatrox_blade_ready'])
        owner['_skill_cd'] = 2
        before = owner['hp']
        battle._basic_attack(owner, enemies[0])
        self.assertFalse(state['aatrox_blade_ready'])
        self.assertEqual(owner['_skill_cd'], 1)
        self.assertGreater(owner['hp'], before)
        world = state['aatrox_world_ender']
        for target in enemies:
            battle._injured(target, 1_000_000, 1, source=owner)
            battle.death(target)
        self.assertEqual(world['extensions'], 2)
        self.assertEqual(world['end_serial'], 4)
        self.assertEqual(battle._buff(owner, 'steel').round, 4)

    def test_illaoi_tracks_permanent_and_temporary_tentacles_in_the_cast_lane(self):
        battle, owner, _ = self.arena(1143)
        self.assertEqual(battle.six_fta_illaoi_tentacles(owner), 1)
        for _ in range(4):
            battle.turn_start(owner)
        self.assertEqual(battle.six_fta_illaoi_tentacles(owner), 3)
        with patch.object(battle, 'six_fta_illaoi_slam', wraps=battle.six_fta_illaoi_slam) as slams:
            self.assertTrue(self.cast(battle, owner, 'leader_skill'))
            self.assertEqual(slams.call_count, 6)
            self.assertEqual([call.args[2] for call in slams.call_args_list], [1.8, .9, .9, .9, .9, .9])
        self.assertEqual(battle.six_fta_illaoi_tentacles(owner), 6)
        owner['line'] = 1
        self.assertEqual(battle.six_fta_illaoi_tentacles(owner), 0)
        owner['line'] = 0
        for expected in (6, 6, 3):
            battle.turn_start(owner)
            self.assertEqual(battle.six_fta_illaoi_tentacles(owner), expected)
