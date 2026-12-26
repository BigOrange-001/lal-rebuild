import unittest
from pathlib import Path
from unittest.mock import patch

from battle_engine import base_unit
from gateway import load_game_config
from laughing_batman import BAT, EXPLOSION, FAMILY, HERO
from laughing_batman_battle import before_action, execute, shield_at_turn_start
from manual_ability_sim import SkillCompleteBattle


class LaughingBatmanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        cls.cfg = load_game_config(root / 'config/reconstruction/full-config.json')['cfg']

    def battle(self, lines=3, rank=10, star=6):
        owner = base_unit(self.cfg, f'{FAMILY}_{star}', 60, rank, lines - 1, .80, True, 1)
        enemies = [base_unit(self.cfg, 'A_1001_5', 60, 1, lane, pos, False, 2)
                   for lane in range(lines) for pos in (.15, .50)]
        owner.update(hp=10000, hp_max=10000)
        for enemy in enemies:
            enemy.update(hp=20000, hp_max=20000)
        return SkillCompleteBattle([owner], enemies, config=self.cfg)

    def test_catalog_and_rank_coefficients(self):
        cfg = self.cfg
        self.assertNotIn(FAMILY, cfg['system_simple']['abandoned_hero_families_105'])
        self.assertIn(HERO, cfg['system_simple']['skin_hero_ids'])
        self.assertNotIn(FAMILY, cfg['system_simple']['roguelite_abyss']['excluded_families'])
        for name in ('advanced', 'vip'):
            cards = cfg['summon_calibration']['pools'][name]['qualities']['orange']['cards']
            self.assertEqual([row['name'] for row in cards if row['id'] == HERO], ['狂笑蝙蝠侠'])
            self.assertFalse(any(row['id'] == BAT for row in cards))
        self.assertEqual((cfg['avatar'][BAT]['name'], cfg['avatar'][BAT]['res']), ('自爆蝙蝠', 'A_2023_6'))
        self.assertIn('420范围', cfg['skill'][EXPLOSION]['info'])
        for rank, expected in ((1, [.5, .8, .2, .35]), (10, [1, .8, .4, .7])):
            owner = self.battle(rank=rank).a[0]
            self.assertEqual(owner['skill']['skills'][0][4:8], expected)

    def test_grenade_tracks_each_lane_rear_and_heal_cut_ignores_cleanse(self):
        battle = self.battle()
        owner = battle.a[0]
        with patch.object(battle, 'hit', return_value=True) as hit:
            self.assertTrue(execute(battle, owner, 'grenade', owner['skill']['skills'][0]))
            self.assertEqual([call.args[1] for call in hit.call_args_list], battle.b[::2])
        target = battle.b[0]
        self.assertEqual(battle._buff_value(target, 'sunder'), .4)
        self.assertEqual(next(iter(target['_manual_dots'].values()))['round'], 4)
        battle._remove_all_debuff(target)
        target['hp'] = 10000
        self.assertEqual(battle._injured(target, 100, 4, fixed_recovery=True), -20)
        target['_mod_owner_turn'] = 2
        self.assertEqual(battle._injured(target, 100, 4, fixed_recovery=True), -100)

    def test_armor_shield_damage_cap_and_battle_wide_damage_ranking(self):
        battle = self.battle()
        owner = battle.a[0]
        owner['new_4attrs'].update(hit=100, flee=200, crit=300, tough=400)
        battle._add_buff(owner, 'critup', 1, 500)
        self.assertEqual([getter(owner) for getter in
                          (battle._get_hit, battle._get_flee, battle._get_crit, battle._get_tough)],
                         [200, 400, 1600, 800])
        self.assertEqual(battle._buff_value(owner, 'shield'), 2500)
        shield_at_turn_start(battle, owner)
        self.assertEqual(battle._buff_value(owner, 'shield'), 2500)
        rear, front, off_lane = battle.b[:3]
        battle._injured(owner, 6600, 3, source=front, derived=True)
        self.assertEqual(owner['_laughing_batman_damage_taken'], 6000)
        rear['_laughing_batman_damage_dealt'] = 7100
        off_lane['_laughing_batman_damage_dealt'] = 7000
        battle.b[-1].update(summon_owner=front['aid'], _laughing_batman_damage_dealt=9999)
        hp = [unit['hp'] for unit in battle.b]
        before_action(battle, owner)
        self.assertNotIn('_laughing_batman_damage_taken', owner)
        self.assertEqual([old - unit['hp'] for old, unit in zip(hp, battle.b)], [3600, 0, 3600, 0, 0, 0])
        for foe in (rear, off_lane):
            self.assertEqual(len(battle._buff(foe, 'curse').curse_layers), 2)
            self.assertEqual(sorted((d['kind'], d['apTick'], d['round']) for d in foe['_manual_dots'].values()),
                             [('burn', 900, 3), ('poison', 900, 3)])
        owner['_laughing_batman_damage_taken'] = 1000
        before_action(battle, owner)
        self.assertEqual(len(rear['_manual_dots']), 4)

    def test_defense_threshold_is_strict_and_reversible(self):
        battle = self.battle()
        owner = battle.a[0]
        owner.update(de_ph=1000, de_ma=800)
        for hp, expected in ((10000, (1500, 1200)), (5000, (1500, 1200)),
                             (4999, (2000, 1600)), (6000, (1500, 1200))):
            owner['hp'] = hp
            self.assertEqual((battle._get_de_ph(owner), battle._get_de_ma(owner)), expected)
        battle._add_buff(owner, 'camille_wild', 1)
        self.assertEqual((battle._get_de_ph(owner), battle._get_de_ma(owner)), (1000, 800))
        purple = self.battle(star=5)
        self.assertEqual(purple._buff_value(purple.a[0], 'shield'), 0)

    def test_charm_delays_retaliation_and_preserves_the_record(self):
        battle = self.battle(lines=1)
        owner = battle.a[0]
        battle._injured(owner, 5000, 3, source=battle.b[0], derived=True)
        battle._add_buff(owner, 'charm', 2, source=battle.b[0])
        battle.max_rounds = 1
        battle.run()
        self.assertGreaterEqual(owner.get('_laughing_batman_damage_taken', 0), 5000)
        for enemy in battle.b:
            self.assertFalse(battle._buff(enemy, 'curse'))
            self.assertFalse(enemy.get('_manual_dots'))

    def test_armor_scales_stat_gains_without_scaling_reductions(self):
        battle = self.battle()
        owner = battle.a[0]
        owner['new_4attrs'].update(hit=5000, flee=4000)
        state = battle.state(owner)
        state[('master_hitdown', 0)] = {'amount': 3000}
        state[('ranged_ground', 0)] = {'removed': 3000}
        self.assertEqual((battle._get_hit(owner), battle._get_flee(owner)), (7000, 5000))

    def test_both_qualities_cast_from_their_cleared_origin_lane(self):
        for star in (5, 6):
            with self.subTest(star=star):
                battle = self.battle(lines=2, star=star)
                owner = battle.a[0]
                for foe in battle.b[-2:]:
                    foe['hp'] = 0
                with patch.object(battle, 'hit', wraps=battle.hit) as hit:
                    battle._run_unit_turn(owner, {1: battle.a, 2: battle.b}, 1)
                    self.assertEqual([call.args[1:4] for call in hit.call_args_list], [(battle.b[0], 1, 3)])
                self.assertEqual(owner['line'], 1)
                self.assertEqual([unit['line'] for unit in battle.a[1:]], [0, 0, 0])

    def test_car_fills_missing_lanes_and_bat_explodes_after_warmup(self):
        for lines, expected in ((1, [0, 0, 0]), (2, [0, 1, 1]), (3, [0, 1, 2])):
            with self.subTest(lines=lines):
                battle = self.battle(lines)
                owner = battle.a[0]
                owner['_team'] = battle.a
                owner['new_4attrs'].update(hit=100, flee=200, crit=300, tough=400)
                battle._add_buff(owner, 'hitup', 1, 50)
                captain = owner['leader_skill']['skills'][0]
                with patch.object(battle, 'hit', return_value=True) as hit:
                    self.assertTrue(execute(battle, owner, 'car', captain))
                    self.assertEqual([call.args[1] for call in hit.call_args_list], battle.b[-2:])
                bats = battle.a[1:]
                self.assertEqual([unit['line'] for unit in bats], expected)
                self.assertTrue(all(unit['hp'] == 5000 and battle._buff(unit, 'summon').round == 3 for unit in bats))
                for bat in bats:
                    self.assertEqual(bat['new_4attrs'], dict(hit=150, flee=200, crit=300, tough=400))
                bat = bats[-1]
                owner_front, owner_rear = battle.b[-1], battle.b[-2]
                owner_rear['pos'] = owner_front['pos'] - 400
                health_before = [enemy['hp'] for enemy in (owner_front, owner_rear)]
                sides = {1: battle.a, 2: battle.b}
                with (
                    patch.object(battle, '_roll_attack', return_value=1),
                    patch.object(battle, 'hit', wraps=battle.hit) as hit,
                ):
                    battle._run_unit_turn(bat, sides, 1)
                    hit.assert_not_called()
                    battle._run_unit_turn(bat, sides, 1)
                    self.assertEqual([call.args[1:4] for call in hit.call_args_list],
                                     [(owner_front, 4.44, 2), (owner_rear, 4.44, 2)])
                for enemy, health in zip((owner_front, owner_rear), health_before):
                    self.assertLess(enemy['hp'], health)
                self.assertEqual(bat['hp'], 0)
                self.assertTrue(battle.state(bat).get('death_handled'))
                self.assertTrue(battle.state(bat).get('batch_death_notified'))
                self.assertEqual(battle._buff_value(owner, 'critup'), 4000)
                self.assertEqual(battle._buff_value(owner, 'hitup'), 4000)

    def test_bat_expiry_uses_the_same_death_handler(self):
        battle = self.battle(lines=1)
        owner = battle.a[0]
        owner['_team'] = battle.a
        self.assertTrue(execute(battle, owner, 'car', owner['leader_skill']['skills'][0]))
        bat = battle.a[-1]
        battle._add_buff(bat, 'silence', 4)
        for _ in range(3):
            battle._run_unit_turn(bat, {1: battle.a, 2: battle.b}, 1)
            self.assertGreater(bat['hp'], 0)
        battle._run_unit_turn(bat, {1: battle.a, 2: battle.b}, 1)
        self.assertEqual(bat['hp'], 0)
        self.assertTrue(battle.state(bat).get('death_handled'))
