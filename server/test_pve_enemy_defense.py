"""Dungeon defense progression, power conservation and actual fight snapshots."""
import copy
import random
import unittest
from unittest.mock import patch

from campaign_expansion_106 import HP_LIMIT
from campaign_workbook_overlay import _power
from combat_math import defense_damage, miss_chance
from gameplay_combat import GameplayCombat, campaign_hit_bp
from gateway import build_static_config
from prepared_config import SOURCE
from pve_enemy_defense import (ACTIVITIES, SCHEMA, apply_pve_enemy_defense,
                               enemy_role, rebalance_enemy_rows)
from tower_rewards_103 import roll_tower_encounter


def encounters(cfg):
    for table in ('combat_main', 'combat_ploy'):
        for cid, stage in cfg[table].items():
            for index, wave in enumerate(stage.get('waves', [stage])):
                for diff, rows in wave['enemy_unit_stats_by_diff'].items():
                    yield (cid, index, diff), (wave, rows)


class DungeonDefenseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        def capture(cfg):
            cls.before = copy.deepcopy(dict(encounters(cfg)))
            apply_pve_enemy_defense(cfg)

        with patch('pve_enemy_defense.apply_pve_enemy_defense', side_effect=capture):
            cls.cfg = build_static_config(SOURCE)['cfg']

    def test_all_modes_conserve_real_power_and_only_trade_defense_for_hp(self):
        changed = set()
        for key, (wave, rows) in encounters(self.cfg):
            old, original = self.before[key]
            cid, _, diff = key
            team = wave.get('team2_by_diff', {}).get(diff, wave['team2'])
            self.assertEqual(old['recommended_power_by_diff'], wave['recommended_power_by_diff'])
            self.assertEqual(_power(self.cfg, team, original), _power(self.cfg, team, rows), key)
            if cid.startswith('M_') and diff == '0' and int(cid.split('_')[1]) <= 5:
                self.assertEqual(original, rows, key)
            if original != rows:
                changed.add(wave.get('activity_kind', 'main'))
            for a, b in zip(original, rows, strict=True):
                self.assertEqual(a, dict(b, hp=a['hp'], de_ph=a['de_ph'], de_ma=a['de_ma']))
                self.assertLessEqual(b['hp'], HP_LIMIT)
                for stat in ('de_ph', 'de_ma'):
                    self.assertTrue(0 < b[stat] <= a[stat])
                saved = a['de_ph'] + a['de_ma'] - b['de_ph'] - b['de_ma']
                self.assertEqual(29 * (b['hp'] - a['hp']), 180 * saved, key)
        self.assertEqual(changed, ACTIVITIES | {'main'})

    def test_carry_at_one_hundred_times_power_gains_even_after_extra_hp(self):
        rules = self.cfg['combat_rules']
        roles = set()
        for key, (wave, rows) in encounters(self.cfg):
            if not 9_500_000_000 <= wave['recommended_power_by_diff'][key[2]] <= 10_500_000_000:
                continue
            for old, new in zip(self.before[key][1], rows, strict=True):
                roles.add(enemy_role(new['aid']))
                for stat in ('de_ph', 'de_ma'):
                    for attack in (100_000, 110_000, 120_000):
                        before = defense_damage(attack, old[stat], attack, rules=rules)
                        after = defense_damage(attack, new[stat], attack, rules=rules)
                        self.assertTrue(.30 <= 1 - after / attack <= .60, (key, stat, attack))
                        self.assertGreater(after / new['hp'], before / old['hp'])
                    boosted = defense_damage(120_000, new[stat], 200_000, rules=rules)
                    ordinary = defense_damage(120_000, new[stat], 120_000, rules=rules)
                    self.assertGreater(boosted, ordinary)
        self.assertTrue({'mobile', 'support', 'skirmisher', 'tank', 'armor_tank'} <= roles)

    def test_slower_growth_preserves_role_and_individual_differences(self):
        def fitted(aid, multiplier, defense=1_800_000):
            value = round(defense * multiplier ** (2 / 3))
            row = dict(aid=aid, hp=1_000_000, de_ph=value, de_ma=value)
            rebalance_enemy_rows([row], round(10_000_000_000 * multiplier))
            return row

        for aid in ('A_1002_4', 'A_1008_6', 'A_1013_6', 'A_3004_3'):
            low, mid, high = [fitted(aid, scale)['de_ph'] for scale in (.1, 1, 10)]
            self.assertTrue(low < mid < high)
            self.assertLess(high / mid, 10 ** (2 / 3))
            self.assertGreater(fitted(aid, 1, 2_500_000)['de_ph'], mid)
        self.assertLess(fitted('A_1002_4', 1)['de_ph'], fitted('A_1013_6', 1)['de_ph'])
        tank = fitted('A_1077_6', 1)
        self.assertGreater(tank['de_ph'], tank['de_ma'])

    def test_multi_wave_snapshot_is_converted_once_and_reaches_battle(self):
        self.assertEqual(self.cfg['pve_enemy_defense'], SCHEMA)
        stage = self.cfg['combat_main']['M_058_5']
        before = copy.deepcopy(stage)
        apply_pve_enemy_defense(self.cfg)
        self.assertEqual(stage, before)
        self.assertEqual(stage['enemy_unit_stats_by_diff'], stage['waves'][-1]['enemy_unit_stats_by_diff'])
        for index, wave in enumerate(stage['waves']):
            for diff, rows in wave['enemy_unit_stats_by_diff'].items():
                expected = copy.deepcopy(self.before[stage['id'], index, diff][1])
                rebalance_enemy_rows(expected, wave['recommended_power_by_diff'][diff])
                self.assertEqual(rows, expected)
                self.check_battle(wave, stage['id'], diff, rows)

    def test_campaign_accuracy_is_per_chapter_and_only_on_map_enemies(self):
        rates = [campaign_hit_bp(chapter) for chapter in range(1, 61)]
        self.assertEqual(rates[:5], [0] * 5)
        self.assertTrue(all(a < b for a, b in zip(rates[4:], rates[5:])))
        self.assertEqual((rates[29], rates[59]), (300, 1200))
        combat = GameplayCombat(None, self.cfg)
        for (cid, index, diff), (wave, rows) in encounters(self.cfg):
            activity = cid.startswith('P_')
            expected = 0 if activity else rates[int(cid.split('_')[1]) - 1]
            own = [dict(line=i, hp=1) for i in range(wave['line'][0])]
            _, allies, enemies = combat._battle_wave(wave, cid, int(diff), activity, own)
            self.assertFalse(any('campaign_hit_bp' in unit for unit in allies))
            for unit, row in zip(enemies, rows, strict=True):
                self.assertEqual(unit.get('campaign_hit_bp', 0), expected, (cid, index, diff))
                self.assertEqual(unit['new_4attrs'], {k: row[k] for k in ('hit', 'flee', 'crit', 'tough')})

    def test_finale_preserves_evasion_investment_without_a_hard_cap(self):
        def chance(flee):
            return miss_chance(0, flee, None, self.cfg['combat_rules'], campaign_hit_bp=campaign_hit_bp(60))

        self.assertEqual(chance(0), 0)
        self.assertAlmostEqual(chance(100_000), 70.4)
        # Elite 60-5, wave two, in the archived low-power lineup.
        for flee in (530497, 588820, 594174, 591309, 576090):
            self.assertTrue(80 < chance(flee) < 81)
        self.assertGreater(chance(700_000), chance(594174))

    def test_rerolled_tower_uses_fresh_rows_without_rewriting_preview(self):
        stage = self.cfg['combat_ploy']['P_200_180']
        original = copy.deepcopy(stage)
        unadjusted = self.cfg.copy()
        del unadjusted['pve_enemy_defense']
        for seed in (40, 90):
            roll = roll_tower_encounter(self.cfg, stage, random.Random(seed))
            raw = roll_tower_encounter(unadjusted, stage, random.Random(seed))
            expected = raw['enemy_unit_stats_by_diff']['0']
            self.assertNotEqual(expected, roll['enemy_unit_stats_by_diff']['0'])
            rebalance_enemy_rows(expected, raw['recommended_power'])
            self.assertEqual(raw, roll)
            self.check_battle(roll, stage['id'], '0', expected)
        self.assertEqual(stage, original)

    def check_battle(self, wave, cid, diff, rows):
        own = [dict(line=index, hp=1) for index in range(wave['line'][0])]
        _, _, enemies = GameplayCombat(None, self.cfg)._battle_wave(
            wave, cid, int(diff), cid.startswith('P_'), own)
        for live, expected in zip(enemies, rows, strict=True):
            self.assertEqual(live['hp_max'], expected['hp'])
            for key in ('ap', 'de_ph', 'de_ma', 'hp'):
                self.assertEqual(live[key], expected[key])


if __name__ == '__main__':
    unittest.main()
