"""Acceptance checks for the six-star roster pass and new battle state."""

from unittest import TestCase
from unittest.mock import patch

from battle_engine import base_unit
from gateway import load_game_config
from manual_ability_sim import SkillCompleteBattle
from panel_balance_106 import PANELS, blend_panel
from prepared_config import SOURCE


class MasterHeroBalanceTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = load_game_config(SOURCE)['cfg']

    def battle(self, number, *, two_enemies=True):
        a = base_unit(self.cfg, f'A_{number}_6', 60, 10, team=1, leader=True)
        b = base_unit(self.cfg, 'A_1008_6', 60, 10, team=2, leader=True)
        c = base_unit(self.cfg, 'A_1001_6', 60, 10, team=2)
        a.update(pos=1750, hp=100_000, hp_max=100_000)
        b.update(pos=1500, hp=300_000, hp_max=300_000)
        c.update(pos=1420, hp=300_000, hp_max=300_000)
        return SkillCompleteBattle([a], [b, c] if two_enemies else [b], config=self.cfg)

    def test_panel_roster_has_131_non_abandoned_orange_heroes(self):
        applied = self.cfg['panel_balance_106']
        self.assertEqual(len(applied), 131)
        for aid, role in applied.items():
            with self.subTest(aid=aid):
                panel = self.cfg['avatar'][aid]['pl']
                self.assertTrue(aid.endswith('_6'))
                self.assertIn(role, PANELS)
                for i in (0, 2, 4, 6):
                    self.assertAlmostEqual(panel[i+1], panel[i]/24.5)
        for family in ('A_1224', 'A_1225', 'A_1997', 'A_1999', 'A_4001'):
            self.assertNotIn(family+'_6', applied)
        for aid, value in (('A_1005_6',350), ('A_1027_6',750), ('A_1105_6',650)):
            self.assertEqual(self.cfg['avatar'][aid]['pl'][9], value)

    def test_extreme_original_stat_cannot_dominate_role_budget(self):
        panel = blend_panel(PANELS['artillery'], (1, 900000, 1, 1))
        for actual, base in zip(panel, PANELS['artillery'], strict=True):
            self.assertLessEqual(abs(actual/base-1), .106)

    def test_kindred_wolf_respite_and_two_global_round_respawn(self):
        battle = self.battle(1142)
        owner, wolf = battle.a
        self.assertEqual(wolf['aid'], 'A_4001_3')
        self.assertEqual(wolf['hp_max'], 140000)
        enemy = battle.b[0]
        self.assertTrue(battle._apply_native_skill(owner, battle.b, 'leader_skill'))
        battle._injured(owner, 300000, 2, source=enemy)
        self.assertEqual(owner['hp'], 15000)
        battle._injured(wolf, 300000, 2, source=enemy)
        self.assertEqual(wolf['hp'], 21000)
        battle.turn_start(owner)
        battle.turn_start(owner)
        self.assertGreater(owner['hp'], 15000)
        battle._injured(wolf, 300000, 2, source=enemy)
        self.assertFalse(battle.master_pets(owner, 'wolf'))
        battle.round_index = 1
        battle.turn_start(owner)
        self.assertFalse(battle.master_pets(owner, 'wolf'))
        battle.round_index = 2
        battle.turn_start(owner)
        self.assertEqual(len(battle.master_pets(owner, 'wolf')), 1)

    def test_azir_summons_and_refreshes_two_real_sand_soldiers(self):
        battle = self.battle(1124)
        owner = battle.a[0]
        with patch.object(battle, '_roll_attack', return_value=1):
            for _ in range(2):
                self.assertTrue(battle._apply_native_skill(owner, battle.b))
            soldiers = battle.master_pets(owner, 'sand')
            self.assertEqual(len(soldiers), 2)
            self.assertTrue(all(u['ap'] == 0 and u['hp_max'] == 800000 for u in soldiers))
            soldiers[0]['hp'] = 1
            self.assertTrue(battle._apply_native_skill(owner, battle.b))
            self.assertEqual(soldiers[0]['hp'], soldiers[0]['hp_max'])
            self.assertEqual(len(battle.master_pets(owner, 'sand')), 2)
            target = battle.b[0]
            before = target['hp']
            battle._basic_attack(owner, target)
            self.assertLess(target['hp'], before)
            hitdown = battle.state(target)[('master_hitdown', battle.state(owner)['index'])]
            self.assertEqual(hitdown['amount'], 2000)

    def test_fizz_recovery_has_no_round_cap(self):
        battle = self.battle(1052)
        owner, source = battle.a[0], battle.b[0]
        owner.update(hp=50000, _skill_cd=3)
        for _ in range(3):
            battle._emit_mod_event(owner, 'dodge', source, owner)
        self.assertEqual(owner['hp'], 80000)
        self.assertEqual(owner['_skill_cd'], 0)

    def test_ashe_frost_takes_three_hits_and_can_reapply(self):
        battle = self.battle(1002)
        owner, target = battle.a[0], battle.b[0]
        with patch.object(battle, '_roll_attack', return_value=1):
            for _ in range(2):
                for _ in range(3):
                    battle._basic_attack(owner, target)
                self.assertIsNotNone(battle._buff(target, 'stun'))
                battle._remove_buff(target, 'stun')
