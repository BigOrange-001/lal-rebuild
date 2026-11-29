"""Stateful battle regressions for the six-star fighter/tank specialists."""
from unittest import TestCase
from unittest.mock import patch

import test_fighter_tank_integration_106 as fixtures
from battle_engine import _Buff


class FighterTankBatchCTests(TestCase):
    @classmethod
    def setUpClass(cls):
        fixtures.FighterTankIntegrationTests.setUpClass()
        cls.fixture = fixtures.FighterTankIntegrationTests()

    def arena(self, hero, team=1):
        battle, owner = self.fixture.battle(hero, team)
        battle._roll_attack = lambda *args, **kwargs: 1
        foes = battle.b if team == 1 else battle.a
        return battle, owner, foes

    @staticmethod
    def cast(battle, owner, slot='skill'):
        return battle._apply_native_skill(owner, battle.opponents(owner), slot)

    def test_zac_pull_hits_distinct_ends_and_collects_mucus(self):
        battle, zac, (front, middle, far) = self.arena(1112)
        far['pos'] = 900
        self.assertTrue(self.cast(battle, zac))
        self.assertEqual(far['pos'], 1200)
        self.assertEqual(zac['hp'], 95000)
        self.assertEqual(middle['hp'], middle['hp_max'])
        self.assertIsNotNone(battle._buff(front, 'stun'))
        self.assertIsNotNone(battle._buff(far, 'stun'))
        self.assertEqual(battle.state(zac)['ftc_zac_mucus'], 2)
        middle['hp'] = far['hp'] = 0
        self.assertTrue(self.cast(battle, zac))
        self.assertEqual(battle.state(zac)['ftc_zac_mucus'], 3)

    def test_zac_bounces_make_three_clumps_even_without_hero_contact(self):
        battle, zac, foes = self.arena(1112)
        for unit in foes:
            unit['summon_owner'] = 'summoner'
        self.assertTrue(self.cast(battle, zac, 'leader_skill'))
        self.assertEqual(battle.state(zac)['ftc_zac_mucus'], 3)
        self.assertGreater(battle._buff_value(zac, 'shield'), 0)
        zac['hp'] = 50000
        battle.turn_start(zac)
        self.assertFalse(battle.six_ftc_owner_turn(zac))
        self.assertEqual(zac['hp'], 71000)

    def test_zac_clump_stays_targetable_and_reforms_through_actual_owner_turn(self):
        battle, zac, (front, *_) = self.arena(1112)
        battle._add_buff(zac, 'stun', 2, source=front)
        lost = 1_000_000
        battle._injured(zac, lost, 1, source=front)
        self.assertIn(zac, battle.opponents(front))
        self.assertEqual(zac['hp'], 35000)
        self.assertTrue(battle.state(zac)['ftc_zac_clump'])
        self.assertFalse(battle.state(zac).get('death_handled', False))
        self.assertEqual(battle.six_ftc_incoming(zac, 800, 7), 400)
        self.assertEqual(battle.six_ftc_incoming(zac, 800, 4), 800)
        with patch.object(battle, '_use_skill_slot', wraps=battle._use_skill_slot) as cast:
            battle._run_unit_turn(zac, {1: battle.a, 2: battle.b}, 1)
            cast.assert_not_called()
        self.assertEqual(zac['hp'], 55000)
        self.assertNotIn('ftc_zac_clump', battle.state(zac))
        self.assertIsNone(battle._buff(zac, 'stun'))
        self.assertEqual(front['pos'], 1300)
        battle._injured(zac, lost, 1, source=front)
        self.assertEqual(zac['hp'], 0)

    def test_nunu_consumes_every_shield_pool_and_summon_dies_only_once(self):
        battle, nunu, (summon, *_) = self.arena(1073)
        summon.update(summon_owner='A_1008_6', hp=10)
        summon['_buffs']['shield'] = _Buff('shield', 2, 800, summon)
        summon['_buffs']['equip_shield'] = _Buff('shield', 2, 200, summon)
        nunu['hp'] = 40000
        with patch.object(battle, '_fixed_true_damage', wraps=battle._fixed_true_damage) as true_hit:
            self.assertTrue(self.cast(battle, nunu))
            true_hit.assert_called_once_with(nunu, summon, 800)
        self.assertEqual(battle._buff_value(summon, 'shield'), 0)
        self.assertGreater(battle._buff_value(nunu, 'shield'), 0)
        self.assertEqual(summon['hp'], 0)
        self.assertEqual(battle.state(nunu)['ftc_nunu_sated'], 2)
        self.assertEqual(nunu['hp'], 66000)
        battle.death(summon)
        self.assertEqual(battle.state(nunu)['ftc_nunu_sated'], 2)

    def test_nunu_bites_unshielded_summon_for_true_and_counts_only_own_enemy_lane(self):
        battle, nunu, (summon, other_lane, expiry) = self.arena(1073)
        self.assertEqual(battle._get_range(nunu), 350)
        summon['summon_owner'] = expiry['summon_owner'] = 'test_summoner'
        other_lane.update(line=1, hp=0, summon_owner='test_summoner')
        battle.death(other_lane)
        self.assertFalse(battle.state(nunu).get('ftc_nunu_sated'))
        with patch.object(battle, '_native_damage', wraps=battle._native_damage) as strike:
            self.assertTrue(self.cast(battle, nunu))
            self.assertEqual(strike.call_args.args[:2], (nunu, summon))
            self.assertEqual(strike.call_args.args[3], 3)
            self.assertAlmostEqual(strike.call_args.args[2], battle._true_skill_coefficient(4.2))
        expiry['_buffs']['summon'] = _Buff('summon', 0, 0, expiry)
        battle._run_unit_turn(expiry, {1: battle.a, 2: battle.b}, 2)
        self.assertEqual(expiry['hp'], 0)
        self.assertEqual(battle.state(nunu)['ftc_nunu_sated'], 1)

    def test_nunu_delayed_blast_leaves_normal_action_available(self):
        battle, nunu, (front, other_lane, far) = self.arena(1073)
        other_lane['line'] = 1
        far['pos'] = 300
        defense = [battle._get_de_ph(nunu), battle._get_de_ma(nunu)]
        for _ in range(6):
            battle.six_ftc_event(front, 'shield_break')
        self.assertEqual(battle.state(nunu)['ftc_nunu_sated'], 4)
        self.assertEqual([battle._get_de_ph(nunu), battle._get_de_ma(nunu)],
                         [int(value * 1.8) for value in defense])
        original_hp = front['hp']
        self.assertTrue(self.cast(battle, nunu, 'leader_skill'))
        self.assertEqual(front['hp'], original_hp)
        self.assertIsNotNone(battle._buff(front, 'weak'))
        nunu.update(_skill_cd=0, _skill_cd_leader=8)
        battle._run_unit_turn(nunu, {1: battle.a, 2: battle.b}, 1)
        self.assertLess(front['hp'], original_hp)
        self.assertIsNotNone(battle._buff(front, 'stun'))
        self.assertEqual(nunu['_skill_cd'], 2)
        self.assertEqual(other_lane['hp'], other_lane['hp_max'])
        self.assertEqual(far['hp'], far['hp_max'])
        self.assertNotIn('ftc_nunu_pending', battle.state(nunu))

    def test_rammus_converts_final_armor_and_taunts_at_most_two(self):
        battle, rammus, (front, second, third) = self.arena(1090)
        self.assertEqual(battle._get_de_ph(rammus), int(rammus['de_ph'] * 1.35))
        self.assertEqual(battle._get_damage(rammus), rammus['ap'] + int(battle._get_de_ph(rammus) * .25))
        self.assertTrue(self.cast(battle, rammus))
        self.assertGreater(battle._get_de_ph(rammus), int(rammus['de_ph'] * 1.35))
        self.assertIs(battle.six_ftc_taunt_target(front), rammus)
        self.assertIs(battle.six_ftc_taunt_target(second), rammus)
        self.assertIsNone(battle.six_ftc_taunt_target(third))
        front['line'] = 1
        self.assertIsNone(battle.six_ftc_taunt_target(front))

    def test_rammus_critical_reflect_has_no_second_hit_roll(self):
        battle, rammus, (source, *_) = self.arena(1090)
        defense = battle._get_de_ph(rammus)
        for crit, context, damage_type, reflected in ((2, 'basic', 2, 1.70), (1, 'active', 1, .85),
                                                       (1, 'active', 2, 0), (1, 'response', 1, 0)):
            with self.subTest(critical=crit, context=context, damage_type=damage_type):
                source['hp'] = source['hp_max']
                with patch.object(battle, '_roll_attack', return_value=crit) as roll:
                    with patch.object(battle, '_native_damage', wraps=battle._native_damage) as strikes:
                        with battle.context(source, context):
                            battle._native_damage(source, rammus, 1, damage_type)
                        self.assertEqual(strikes.call_count, 2 if reflected else 1)
                        roll.assert_called_once()
                if reflected:
                    self.assertAlmostEqual(strikes.call_args.kwargs['raw_override'], defense * reflected)
                    self.assertLess(source['hp'], source['hp_max'])

    def test_rammus_earthquake_triggers_once_per_enemy_basic_even_on_miss(self):
        battle, rammus, (source, other_lane, foe) = self.arena(1090)
        other_lane['line'] = 1
        self.assertTrue(self.cast(battle, rammus, 'leader_skill'))
        self.assertEqual(battle._get_flee(source), -3000)
        self.assertEqual(battle._get_flee(other_lane), 0)
        quake = battle.state(rammus)['ftc_rammus_quake']
        with patch.object(battle, '_roll_attack', return_value=0):
            battle._basic_attack(other_lane, rammus)
            self.assertEqual(quake['charges'], 4)
            for _ in range(6):
                battle._basic_attack(source, rammus)
            self.assertEqual(quake['charges'], 0)

    def test_poppy_only_intercepts_hero_skill_movement_and_resets_on_hammer(self):
        battle, poppy, (mover, recruit, third) = self.arena(1108)
        mover['pos'] = recruit['pos'] = third['pos'] = 950
        with battle.context(mover, 'active'):
            battle._check_move(mover, True)
            self.assertIsNone(battle._buff(mover, 'stun'))
            battle._check_move(mover, True, 50, forced=True)
            self.assertIsNone(battle._buff(mover, 'stun'))
            prior = mover['pos']
            self.assertEqual(battle._check_move(mover, True, 50), 0)
        self.assertEqual(mover['pos'], prior)
        self.assertIsNotNone(battle._buff(mover, 'stun'))
        self.assertIsNotNone(battle._buff(mover, 'weak'))
        recruit['line'] = 1
        with battle.context(recruit, 'active'):
            self.assertFalse(battle._reline(recruit, 0, recruit['pos']))
        self.assertEqual(recruit['line'], 0)
        self.assertIsNotNone(battle._buff(recruit, 'stun'))
        with battle.context(third, 'active'):
            self.assertGreater(battle._check_move(third, True, 50), 0)
        self.assertTrue(self.cast(battle, poppy, 'leader_skill'))
        self.assertEqual(battle.state(poppy)['ftc_poppy_intercepts'], (battle.round_index, 0))
        third['line'] = 1
        self.assertTrue(battle._reline(third, 0, third['pos']))
        self.assertIsNone(battle._buff(third, 'stun'))

    def test_poppy_wall_pin_and_hammer_hits_at_landing_in_both_directions(self):
        for team in (1, 2):
            with self.subTest(team=team):
                battle, poppy, (first, rear, far) = self.arena(1108, team)
                def location(value):
                    return value if team == 1 else battle._LINE_POS - value
                poppy['pos'], first['pos'], rear['pos'], far['pos'] = map(location, (1700, 1400, 1100, 300))
                self.assertTrue(self.cast(battle, poppy))
                self.assertEqual(first['pos'], location(1150))
                self.assertIsNotNone(battle._buff(first, 'stun'))
                self.assertTrue(self.cast(battle, poppy, 'leader_skill'))
                self.assertEqual(first['pos'], location(350))
                self.assertEqual(rear['pos'], location(300))
                self.assertLess(far['hp'], far['hp_max'])
                self.assertEqual(poppy['hp'], poppy['hp_max'])

    def test_rammus_immunity_preserves_purify_and_rejects_both_debuffs(self):
        battle, rammus, (protected, control, _) = self.arena(1090)
        battle._add_buff(protected, 'purify', 0, 1)
        with patch.object(battle, '_status_immune', side_effect=lambda target: target is protected):
            self.assertTrue(self.cast(battle, rammus))
            self.assertTrue(self.cast(battle, rammus, 'leader_skill'))
        self.assertIsNone(battle.six_ftc_taunt_target(protected))
        self.assertNotIn('ftc_rammus_flee', battle.state(protected))
        self.assertEqual(battle._purify_layers(protected), 1)
        self.assertIs(battle.six_ftc_taunt_target(control), rammus)
        self.assertIn('ftc_rammus_flee', battle.state(control))
