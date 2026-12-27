import unittest
from unittest.mock import patch

from hero_strength_skin_sim import SkinStudyBattle
from test_manual_ability_sim import unit


class SkinStrengthTests(unittest.TestCase):
    def test_robot_exposure_consumes_on_attack_and_grants_one_turn_shield(self):
        cfg = {'avatar': {'A_1204_6': {'skin_revision_v2_104': 1204}}, 'system_simple': {},
               'skill': {'passive': {'skin_v2_keys': ['shield', 'heal']}}}
        b = SkinStudyBattle([unit('A_1204_6', 1, 1800), unit('A_1001_6', 1, 1900)],
                            [unit('A_1002_6', 2, 1600)], config=cfg)
        robot, ally = b.a
        enemy = b.b[0]
        robot['skillB'] = {'skid': 'passive', 'skills': [['manual_ability', 'skin2_1204_2', 1, 'FX', .2, 1.8]]}
        b._skin_mark(robot, enemy, '_skin_exposed', 2)
        with b.context(enemy, 'active'):
            b._injured(ally, 500, 1, source=enemy)
        self.assertNotIn('_skin_exposed', enemy)
        self.assertEqual(ally['hp'], 9700)
        self.assertEqual(b.statistics[(2, enemy['_owner_token'])]['damage'], 500)
        b._skin_mark(robot, enemy, '_skin_exposed', 2)
        with b.context(ally, 'active'):
            b._injured(enemy, 1000, 1, source=ally)
        self.assertEqual(enemy['hp'], 8850)
        b._remove_all_debuff(enemy)
        self.assertTrue(b._skin_live_mark(enemy, '_skin_exposed'))  # Independent mark.

    def test_sona_aura_amplifies_effective_healing_and_records_reduced_damage(self):
        cfg = {'avatar': {'A_1228_6': {'skin_revision_v2_104': 1228}}, 'system_simple': {}, 'skill': {}}
        b = SkinStudyBattle([unit('A_1228_6', 1, 1800), unit('A_1001_6', 1, 1900)],
                            [unit('A_1002_6', 2, 1600)], config=cfg)
        sona, ally = b.a
        enemy = b.b[0]
        sona['skillB'] = {'skills': [['manual_ability', 'skin2_1228_2']]}
        ally['hp'] = 4000
        b._skin_heal(sona, ally, 1)
        self.assertEqual(ally['hp'], 5250)
        self.assertEqual(b.statistics[(1, sona['_owner_token'])]['healing'], 1250)
        ally['hp'] = 10000
        with b.context(enemy, 'active'):
            b._injured(ally, 1000, 1, source=enemy)
        self.assertEqual(ally['hp'], 9150)
        self.assertEqual(b.statistics[(1, ally['_owner_token'])]['taken'], 850)
        b._injured(ally, 1000, 1, source=enemy)
        self.assertEqual(ally['hp'], 8150)

    def baron(self):
        cfg = {'avatar': {'A_1203_6': {'skin_revision_v2_104': 1203}},
               'system_simple': {}, 'skill': {'baron': {'skin_v2_keys': ['hit', 'heal']}}}
        baron = unit('A_1203_6', 1, 1800)
        baron['skillB'] = {'skills': [['manual_ability', 'skin2_1203_2']]}
        b = SkinStudyBattle([baron],
                            [unit('A_1001_6', 2, 1600)], config=cfg)
        skill = {'skid': 'baron', 'skills': [['manual_ability', 'skin2_1203_0', 1, 'FX', .1, 1.0]]}
        return b, skill

    def test_baron_growth_uses_entry_panel_and_caps_at_ten(self):
        b, skill = self.baron()
        owner, target = b.a[0], b.b[0]
        with patch.object(b, '_skin_hit'):
            for i in range(15):
                b.execute(owner, 'skin2_1203_0', 1, skill)
                b.turn_start(owner)
        self.assertEqual(owner['_skin_growth'], 10)
        self.assertEqual(owner['ap'], 1400)
        self.assertEqual(owner['hp_max'], 15000)
        b._remove_all_debuff(target)
        self.assertIn('_skin_contract', target)  # Independent mark.

    def test_baron_repeat_curse_heals_and_expired_contract_does_not_grow(self):
        b, skill = self.baron()
        owner = b.a[0]
        owner['hp'] = 5000
        with patch.object(b, '_skin_hit'):
            b.execute(owner, 'skin2_1203_0', 1, skill)
            self.assertEqual(owner['hp'], 5000)
            b.execute(owner, 'skin2_1203_0', 1, skill)
            self.assertEqual(owner['hp'], 6000)
        self.state_serial(b, owner, 3)
        b.turn_start(owner)
        self.assertEqual(owner.get('_skin_growth', 0), 0)

    @staticmethod
    def state_serial(battle, owner, value):
        battle.state(owner)['serial'] = value

    def test_white_lady_captain_uses_curse_and_owned_summon(self):
        cfg = {'avatar': {}, 'system_simple': {}, 'skill': {
            'white': {'skin_v2_keys': ['hit', 'heal', 'snake', 'shield']}}}
        battle = SkinStudyBattle([unit('A_1227_6', 1, 1800), unit('A_1001_6', 1, 1900)],
                                 [unit('A_1002_6', 2, 1600), unit('A_1003_6', 2, 1500)], config=cfg)
        owner, ally = battle.a
        snake = unit('A_3001_6', 1, 1700)
        owner['skill'] = {'skid': 'green_snake'}
        snake.update(summon_owner_token=owner['_owner_token'], _effect_summon_family='green_snake:0', hp=5000)
        battle.a.append(snake)
        battle._add_buff(battle.b[0], 'curse', 2)
        skill = {'skid': 'white', 'skills': [['manual_ability', 'skin2_1227_1', 1, 'FX', 4.2, 1.8, 2, 1.6]]}
        hits, heals, shields = [], [], []
        with patch.object(battle, '_skin_hit', side_effect=lambda o, t, c, *args: hits.append((t['aid'], c))), \
             patch.object(battle, '_skin_heal', side_effect=lambda o, t, c: heals.append((t['aid'], c))), \
             patch.object(battle, '_skin_shield', side_effect=lambda o, t, c: shields.append((t['aid'], c))):
            self.assertTrue(battle.execute(owner, 'skin2_1227_1', 1, skill))
        self.assertEqual(hits, [('A_1002_6', 4.2), ('A_1003_6', 4.2), ('A_1002_6', 2.0)])
        self.assertEqual(len(shields), 3)
        self.assertEqual(heals[-1], ('A_3001_6', 4.0))
        self.assertEqual({aid for aid, value in shields}, {owner['aid'], ally['aid'], snake['aid']})


if __name__ == '__main__':
    unittest.main()
