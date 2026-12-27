"""Battle and equipment regressions for the five general-purpose tank reworks."""

from unittest import TestCase
from unittest.mock import patch

from equipment_bonds_104 import skill_id
from native_skill_snapshot import _native_skill_snapshot
from six_star_ftb_106 import SIX_STAR_REDESIGNS_FTB
import test_six_star_balance_105 as fixtures


class FighterTankBatchBTests(TestCase):
    @classmethod
    def setUpClass(cls):
        fixtures.SixStarBalanceTests.setUpClass()
        cls.fixture = fixtures.SixStarBalanceTests()

    def arena(self, number, enemies=None, allies=()):
        battle, owner, foes = self.fixture.arena(
            number, enemies or [(0, 1500, 100000), (0, 1400, 100000), (0, 1325, 100000),
                                (1, 1500, 100000)], allies)
        battle._roll_attack = lambda *args, **kwargs: 1
        return battle, owner, foes

    def test_rank_endpoints_and_equipment_paths(self):
        expected = {
            1049: ((0, 2, (1.6, .06, 2, .16)), (1, 3, (2.6, .14, 3.5)), (.65,)),
            1074: ((0, 3, (1.8, .25, .05)), (2, 4, (3.2, .10)), (.25,)),
            1077: ((0, 2, (1.5, 1.2, .25, 3000)), (1, 3, (3.0, 1.2, .30)), (.22, .80, .35)),
            1085: ((0, 2, (1.6, .08, .60)), (1, 4, (.65, .40, .08)), (.07, .60)),
            1106: ((0, 2, (2, .30)), (1, 3, (3.5, .30, 3000)), (.10, .25, .08)),
        }
        for number, (normal, captain, passive) in expected.items():
            for slot, values in zip((10, 11, 13), (normal, captain, (0, 0, passive))):
                with self.subTest(hero=number, slot=slot):
                    snapshot = self.fixture.snapshot(number, slot)
                    self.assertEqual(tuple(snapshot['pl'][:2]), values[:2])
                    self.assertEqual(tuple(snapshot['skills'][0][4:]), values[2])
        cfg = self.fixture.cfg
        slots = {'normal': 10, 'captain': 11, 'passive': 13}
        for aid, eid, slot, _, index, expected_kind, (position,), _ in SIX_STAR_REDESIGNS_FTB:
            with self.subTest(hero=aid, equipment=eid):
                binding = next(row for row in cfg['system_simple']['equipment_bonds_104'][aid]
                               if row['equipment'] == eid)
                sid = cfg['avatar'][aid]['pl'][slots[slot]]
                fitted_sid = skill_id(cfg, aid, sid, [binding])
                level = 10 if slot == 'normal' else 1
                raw = _native_skill_snapshot(cfg, sid, level)['skills'][index]
                fitted = _native_skill_snapshot(cfg, fitted_sid, level)['skills'][index]
                self.assertEqual(raw[1], expected_kind)
                self.assertNotEqual(fitted_sid, sid)
                self.assertAlmostEqual(fitted[position], raw[position] * (1 + binding['strength']))

    def test_sejuani_ice_armor_frost_lockout_and_shatter(self):
        battle, owner, foes = self.arena(1049, allies=[(0, 1800, 100000), (1, 1800, 100000)])
        ally, other_lane = battle.a[1:]
        foe = foes[0]
        self.assertEqual(battle._buff(owner, 'steel').value, .65)
        battle._add_buff(owner, 'weak', 2, .5, source=foe)
        self.assertIsNone(battle._buff(owner, 'weak'))
        with patch.object(battle, '_roll_attack', wraps=battle._roll_attack) as rolls:
            self.assertTrue(self.fixture.cast(battle, owner))
            self.assertEqual(rolls.call_count, 3)
        battle._basic_attack(other_lane, foe)
        battle._basic_attack(ally, foe)
        self.assertIsNone(battle._buff(foe, 'stun'))
        battle._basic_attack(ally, foe)
        self.assertIsNotNone(battle._buff(foe, 'stun'))
        with patch.object(battle, '_native_damage', wraps=battle._native_damage) as hits:
            self.assertTrue(self.fixture.cast(battle, owner, 'leader_skill'))
            self.assertEqual([call.kwargs['no_crit_raw'] for call in hits.call_args_list], [3500, 0, 0])
        battle._remove_all_debuff(foe)
        for round_index, stun in ((2, False), (3, True)):
            battle.round_index = round_index
            for _ in range(4):
                battle._basic_attack(ally, foe)
            self.assertEqual(battle._buff(foe, 'stun') is not None, stun)
        for _ in range(3):
            battle.turn_start(owner)
            battle._tick_buffs(owner)
        battle._add_buff(owner, 'weak', 2, .5, source=foe)
        self.assertIsNotNone(battle._buff(owner, 'weak'))
        battle.turn_start(owner)
        self.assertIsNone(battle._buff(owner, 'weak'))
        battle._add_buff(owner, 'weak', 2, .5, source=foe)
        self.assertIsNone(battle._buff(owner, 'weak'))
        battle._tick_buffs(owner)
        for _ in range(2):
            battle.turn_start(owner)
            battle._tick_buffs(owner)
        self.assertIsNone(battle._buff(owner, 'steel'))
        battle._add_buff(owner, 'weak', 2, .5, source=foe)
        self.assertIsNotNone(battle._buff(owner, 'weak'))

    def test_amumu_despair_applies_after_hit_and_direct_attacks_tick_cd(self):
        battle, owner, foes = self.arena(1074, [(0, 1500, 100000), (0, 1050, 100000),
                                                (1, 1430, 100000)])
        foe, back, other_lane = foes
        owner['hp'] = 55000
        with patch.object(battle, 'six_ftb_heal', wraps=battle.six_ftb_heal) as heal:
            self.assertTrue(self.fixture.cast(battle, owner))
            self.assertEqual(heal.call_args.args[2], 5000)
        self.assertIsNotNone(battle._buff(foe, 'weak'))
        self.assertIsNone(battle._buff(back, 'weak'))
        self.assertIsNone(battle.six_ftb_status(other_lane, 'ftb_despair'))
        self.assertEqual(battle.six_ftb_incoming(foe, 1000, 2), 1250)
        self.assertEqual(battle.six_ftb_incoming(foe, 1000, 1), 1000)
        with patch.object(battle, '_native_damage', wraps=battle._native_damage) as hits:
            self.assertTrue(self.fixture.cast(battle, owner, 'leader_skill'))
            self.assertEqual([call.kwargs['no_crit_raw'] for call in hits.call_args_list], [10000, 0])
        self.assertEqual(battle._buff(foe, 'curse').value, 2)
        self.assertIsNotNone(battle._buff(back, 'stun'))
        self.assertIsNone(battle._buff(other_lane, 'stun'))
        owner['_skill_cd'] = 5
        for _ in range(3):
            battle._injured(owner, 100, 1, source=foe)
        battle._injured(owner, 100, 2, source=foe, dot_kind='burn')
        battle._injured(owner, 100, 2, source=foe, derived=True)
        self.assertEqual(owner['_skill_cd'], 3)
        battle.round_index += 1
        battle._injured(owner, 100, 2, source=foe)
        self.assertEqual(owner['_skill_cd'], 2)
        battle._remove_all_debuff(foe)
        self.assertEqual(battle.six_ftb_incoming(foe, 1000, 2), 1250)
        battle.state(foe)['serial'] += 3
        self.assertEqual(battle.six_ftb_incoming(foe, 1000, 2), 1000)

    def test_malphite_any_shield_and_stat_theft(self):
        battle, owner, foes = self.arena(1077)
        foe = foes[0]
        foe['new_4attrs']['flee'] = 4200
        owner['de_ph'] = 1000
        self.assertGreater(battle._buff_value(owner, 'shield'), 0)
        self.assertEqual(battle._get_de_ph(owner), 1800)
        shielded_critical = battle._final_direct_damage(10000, owner, 2)
        battle._remove_buff(owner, 'shield')
        self.assertEqual(battle._get_de_ph(owner), 1000)
        self.assertAlmostEqual(shielded_critical, battle._final_direct_damage(10000, owner, 2) * .65, delta=1)
        battle._add_buff(owner, 'shield', 2, 5000)
        before_attack = battle._get_damage(owner)
        before_hit = battle._get_hit(owner)
        before_flee = battle._get_flee(foe)
        self.assertTrue(self.fixture.cast(battle, owner))
        self.assertEqual(battle._get_flee(foe), before_flee - 3000)
        self.assertEqual(battle._get_hit(owner), before_hit + 3000)
        self.assertEqual(battle._get_damage(owner), before_attack * 1.25)
        with patch.object(battle, '_native_damage', wraps=battle._native_damage) as hits:
            self.assertTrue(self.fixture.cast(battle, owner, 'leader_skill'))
            desired = battle._get_damage(owner) * 3 + battle._buff_value(owner, 'shield') * 1.2
            self.assertEqual([call.kwargs['raw_override'] for call in hits.call_args_list], [desired] * 3)
        self.assertEqual(battle._buff(foe, 'stun').round, 2)
        self.assertIsNone(battle._buff(foes[-1], 'stun'))

    def test_alistar_roar_can_cleanse_before_control_and_respects_round_cap(self):
        battle, owner, foes = self.arena(1085, allies=[(0, 1800, 50000), (1, 1800, 50000)])
        ally, other_lane = battle.a[1:]
        foe = foes[0]
        self.assertEqual(battle._get_range(owner), 350)
        battle._add_buff(owner, 'stun', 2, source=foe)
        battle._add_buff(owner, 'silence', 2, source=foe)
        self.assertTrue(battle._use_turn_start_passive(owner, foes))
        self.assertIsNone(battle._buff(owner, 'stun'))
        self.assertIsNone(battle._buff(owner, 'silence'))
        self.assertGreater(ally['hp'], 50000)
        self.assertEqual(other_lane['hp'], 50000)
        for _ in range(6):
            battle._injured(owner, 100, 1, source=foe)
        self.assertEqual(battle.state(owner)['ftb_roar_count'], 2)
        battle._add_buff(owner, 'stun', 1, source=foe)
        self.assertFalse(battle._use_turn_start_passive(owner, foes))
        battle._remove_buff(owner, 'stun')
        self.assertTrue(self.fixture.cast(battle, owner, 'leader_skill'))
        self.assertEqual(battle._purify_layers(owner), 2)
        self.assertEqual(battle.six_ftb_incoming(owner, 1000, 1, source=foe), 350)
        self.assertEqual(battle.six_ftb_incoming(owner, 1000, 2, source=foe, dot_kind='burn'), 1000)
        nearby_before = foes[1]['hp']
        other_before = foes[2]['hp']
        battle._basic_attack(owner, foe)
        self.assertLess(foes[1]['hp'], nearby_before)
        self.assertEqual(foes[2]['hp'], other_before)

    def test_gragas_collision_stuns_only_a_moved_primary(self):
        for front, rear, stun in ((1500, 1250, True), (1500, 1100, False), (100, None, True)):
            with self.subTest(front=front, rear=rear):
                enemies = [(0, front, 100000)] + ([(0, rear, 100000)] if rear else [])
                battle, owner, foes = self.arena(1106, enemies)
                owner['pos'] = front + 200
                self.assertTrue(self.fixture.cast(battle, owner))
                self.assertEqual(bool(battle._buff(foes[0], 'stun')), stun)
                if rear:
                    self.assertIsNone(battle._buff(foes[1], 'stun'))
        battle, owner, foes = self.arena(1106)
        with patch.object(battle, '_check_move', return_value=0):
            self.assertTrue(self.fixture.cast(battle, owner))
        self.assertIsNone(battle._buff(foes[0], 'stun'))

    def test_gragas_cask_refunds_once_for_multiple_hits(self):
        for results, expected in (((True, False, False), 2), ((True, True, True), 1)):
            battle, owner, foes = self.arena(1106)
            owner['_skill_cd'] = 2
            with patch.object(battle, 'six_ftb_magic_hit', side_effect=results):
                self.assertTrue(self.fixture.cast(battle, owner, 'leader_skill'))
            self.assertEqual(owner['_skill_cd'], expected)

    def test_gragas_blasts_enemy_backline_forward_and_brew_is_one_hit(self):
        enemies = [(0, 1500, 100000), (0, 1300, 100000), (0, 950, 100000),
                   (0, 800, 100000), (1, 800, 100000)]
        battle, owner, foes = self.arena(1106, enemies, [(0, 1850, 100000)])
        for foe in foes:
            foe['new_4attrs']['hit'] = 6000
        owner['hp'] = 50000
        self.assertTrue(self.fixture.cast(battle, owner, 'leader_skill'))
        self.assertEqual([foe['pos'] for foe in foes], [1500, 1300, 1300, 1150, 800])
        self.assertEqual([battle._get_hit(foe) for foe in foes], [3000, 3000, 3000, 3000, 6000])
        self.assertTrue(all(battle._buff(foe, 'sunder') for foe in foes[:-1]))
        self.assertIsNone(battle._buff(battle.a[1], 'fleeup'))
        self.assertGreater(owner['hp'], 50000)
        self.assertEqual(battle.six_ftb_incoming(owner, 1000, 2, source=foes[0]), 750)
        victim = foes[0]
        pre_hit = victim['hp']
        settled = []
        original = battle.six_ftb_basic_bonus

        def record_bonus(*args):
            amount = original(*args)
            settled.append(amount)
            return amount

        with patch.object(battle, 'six_ftb_basic_bonus', record_bonus):
            with patch.object(battle, '_roll_attack', return_value=2) as roll:
                battle._basic_attack(owner, victim)
                self.assertEqual(roll.call_count, 1)
            battle._basic_attack(owner, victim)
        self.assertEqual(settled, [pre_hit*.08, 0])
