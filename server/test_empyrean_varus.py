from pathlib import Path
import unittest
from unittest.mock import patch

from battle_engine import base_unit
from empyrean_varus_battle import basic, mark
from gateway import load_game_config
from manual_ability_sim import SkillCompleteBattle


class EmpyreanVarusTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = load_game_config(Path(__file__).resolve().parents[1] / 'config/reconstruction/full-config.json')['cfg']

    def battle(self, lanes):
        def unit(aid, team, lane):
            return base_unit(self.cfg, aid, 50, 10, lane, .5, True, team)
        battle = SkillCompleteBattle([unit('A_1807_6', 1, 0), unit('A_1002_6', 1, 0)],
                                     [unit('A_1002_6', 2, lane) for lane in lanes], config=self.cfg)
        for i, foe in enumerate(battle.b):
            foe.update(pos=1000-i*40, hp=10000, hp_max=10000)
        battle.a[0]['pos'] = 1050
        return battle, battle.a[0]

    def test_channel_pierce_detonates_old_marks_after_physical(self):
        battle, owner = self.battle([0, 0, 1])
        first, second, other = battle.b
        owner['_skill_cd'] = -1
        armor, resist = battle._get_de_ph(owner), battle._get_de_ma(owner)
        self.assertTrue(battle._use_skill_slot(owner, battle.b, 'skill', '_skill_cd'))
        self.assertEqual((battle._get_de_ph(owner), battle._get_de_ma(owner)), (int(armor*1.5), int(resist*1.5)))
        self.assertEqual(battle._purify_layers(owner), 1)
        self.assertFalse(battle._check_move(owner, True, 50))
        for _ in range(3):
            mark(battle, owner, first)
        base_resist = battle._get_de_ma(second)
        self.assertEqual(battle._get_de_ma(first), base_resist-int(min(base_resist*.9, battle._get_damage(owner)*.48)))
        battle._remove_all_good(first)
        battle.add_purify_charges(first, 1)
        self.assertEqual(len(battle.state(first)['empyrean_marks']), 3)
        initial_cd = owner['_skill_cd']
        mark(battle, owner, first)
        self.assertEqual(owner['_skill_cd'], initial_cd-1)
        def physical(source, target, multiplier, kind):
            self.assertEqual(kind, 1)
            target['hp'] -= int(100*multiplier)
            battle._ability_last_hit = True
        with patch.object(battle, '_native_damage', side_effect=physical) as hit, patch.object(
                battle, '_injured', wraps=battle._injured) as damage:
            battle.turn_start(owner)
        self.assertEqual([(id(c.args[1]), c.args[2]) for c in hit.call_args_list],
                         [(id(first), 18), (id(second), 9)])
        self.assertEqual(damage.call_args.args[:3], (first, 648, 3))
        self.assertEqual([len(battle.state(u).get('empyrean_marks', [])) for u in battle.b], [0, 0, 0])
        self.assertEqual(owner['_skill_cd'], initial_cd-1)
        self.assertEqual(battle._get_de_ph(owner), armor)
        self.assertEqual(other['hp'], 10000)

    def test_won_lane_transfers_before_pierce(self):
        battle, owner = self.battle([0, 2, 1])
        last, far, near = battle.b
        self.assertTrue(battle._apply_native_skill(owner, battle.b, 'skill'))
        self.assertFalse(battle._reline(owner, 1))
        battle._injured(last, 100000, 3, source=battle.a[1])
        owner['_rooted'] = True
        with patch.object(battle, '_native_damage', wraps=battle._native_damage) as hit:
            battle.turn_start(owner)
        self.assertEqual((owner['line'], owner['pos']), (1, battle._LINE_POS))
        hit.assert_called_once_with(owner, near, 18, 1)
        self.assertNotIn('empyrean_channel', battle.state(owner))
        self.assertEqual(far['hp'], 10000)

    def test_pierce_level_one_and_mid_rank(self):
        for rank in (1, 5):
            battle, owner = self.battle([0, 0, 0])
            owner['skill'] = base_unit(self.cfg, 'A_1807_6', 50, rank, 0, .5, True, 1)['skill']
            self.assertTrue(battle._apply_native_skill(owner, battle.b))
            with patch.object(battle, '_native_damage', wraps=battle._native_damage) as hit:
                battle.turn_start(owner)
            power = 8 + rank
            self.assertEqual([c.args[2] for c in hit.call_args_list], [power, power/2, power/2])

    def test_new_mark_shortens_current_opening_preparation(self):
        battle, owner = self.battle([0])
        battle.max_rounds = 0
        battle.run()
        self.assertEqual(owner['_skill_cd'], 6)
        mark(battle, owner, battle.b[0])
        self.assertEqual(owner['_skill_cd'], 5)
        self.assertEqual(owner['skill']['pl'][:2], [6, 6])

    def test_purified_stun_preserves_channel_and_successful_stun_interrupts(self):
        battle, owner = self.battle([0])
        battle._apply_native_skill(owner, battle.b, 'skill')
        battle._add_buff(owner, 'stun', 1, source=battle.b[0])
        self.assertTrue(battle.state(owner).get('empyrean_channel'))
        battle._add_buff(owner, 'stun', 1, source=battle.b[0])
        self.assertFalse(battle.state(owner).get('empyrean_channel'))

    def test_assist_grants_double_shot_and_each_splash_applies_one_mark(self):
        battle, owner = self.battle([0, 0, 1])
        main, splash, killed = battle.b
        battle._injured(killed, 10, 3, source=owner)
        battle._injured(killed, 100000, 3, source=battle.a[1])
        self.assertEqual(battle.state(owner)['empyrean_awake'], battle.state(owner)['serial']+2)
        def hit(source, target, scale, kind, no_crit_raw=0):
            self.assertEqual(kind, 2)
            self.assertAlmostEqual(no_crit_raw, target['hp']*.2*scale)
            battle._ability_last_hit = True
        with patch.object(battle, '_native_damage', side_effect=hit) as calls:
            battle._basic_attack(owner, main)
            self.assertEqual([c.args[2] for c in calls.call_args_list], [1, .5, 1, .5])
            self.assertEqual([len(battle.state(u)['empyrean_marks']) for u in [main,splash]], [2, 2])
            basic(battle, owner, main, focus=True)
            self.assertEqual(calls.call_count, 5)
            self.assertEqual(len(battle.state(splash)['empyrean_marks']), 2)

    def test_chain_dispels_generic_buffs_and_preserves_hero_effects(self):
        battle, owner = self.battle([0])
        target = battle.b[0]
        battle._add_buff(target, 'strong', 3, .25)
        battle._add_buff(target, 'shield', 2, 1000000)
        battle.add_purify_charges(target, 3)
        battle.ranged_state(target, 'ranged_giant', 2, bonus=100)
        mark(battle, owner, target)
        with patch.object(battle, '_roll_attack', return_value=1):
            self.assertTrue(battle._apply_native_skill(owner, battle.b, 'leader_skill'))
        self.assertIsNone(battle._buff(target, 'strong'))
        self.assertGreater(battle._buff_value(target, 'shield'), 0)
        self.assertLess(battle._buff_value(target, 'shield'), 1000000)
        # Curse and stun each consume a layer after dispel.
        self.assertEqual(battle._purify_layers(target), 1)
        self.assertIsNone(battle._buff(target, 'curse'))
        self.assertIsNone(battle._buff(target, 'stun'))
        self.assertIn('ranged_giant', battle.state(target))
        self.assertEqual(len(battle.state(target)['empyrean_marks']), 2)

    def test_pierce_then_overlapping_chains_rearm_channel_in_same_turn(self):
        battle, owner = self.battle([0,0,0,1,1,1,2,2,2])
        def hit(*unused):
            battle._ability_last_hit = True
        with patch.object(battle, '_native_damage', side_effect=hit):
            # One older cast is ready to branch from two hosts. A newer one has one host.
            battle._apply_native_skill(owner, battle.b, 'leader_skill')
            battle.turn_start(owner)
            battle._apply_native_skill(owner, battle.b, 'leader_skill')
            owner['_skill_cd'] = -1
            battle._use_skill_slot(owner, battle.b, 'skill', '_skill_cd')
            self.assertEqual(owner['_skill_cd'], 6)
            owner['_skill_cd_leader'] = 2
            with patch.object(battle, '_native_damage', side_effect=hit) as hits:
                battle._run_unit_turn_base(owner, {1:battle.a, 2:battle.b}, 1)
            self.assertEqual([call.args[3] for call in hits.call_args_list], [1]*3 + [2]*6)
            self.assertEqual(owner['_skill_cd'], 6)
            self.assertEqual(battle.state(owner)['empyrean_channel'], 18)

    def test_awakened_arrows_and_focus_only_refresh_marks_on_individual_hits(self):
        battle, owner = self.battle([0, 0])
        main, splash = battle.b
        for _ in range(3):
            mark(battle, owner, main)
        battle.state(owner)['empyrean_awake'] = 2
        owner['_skill_cd'] = 6
        # First arrow misses the capped target and hits the splash. The second is reversed.
        with patch.object(battle, '_roll_attack', side_effect=[0, 1, 1, 0]) as rolls:
            battle._basic_attack(owner, main)
        self.assertEqual([id(c.args[1]) for c in rolls.call_args_list],
                         [id(main), id(splash), id(main), id(splash)])
        self.assertEqual(owner['_skill_cd'], 4)
        self.assertEqual([len(battle.state(u)['empyrean_marks']) for u in battle.b], [3, 1])
        with patch.object(battle, '_roll_attack', return_value=0):
            basic(battle, owner, splash, focus=True)
        self.assertEqual(len(battle.state(splash)['empyrean_marks']), 1)
        self.assertEqual(owner['_skill_cd'], 4)

    def test_chain_dodges_skip_mark_cooldown_control_and_next_wave(self):
        battle, owner = self.battle([0, 0, 0])
        first, dodged, landed = battle.b
        owner['_skill_cd'] = 6
        battle._add_buff(first, 'taunt', 3)
        with patch.object(battle, '_roll_attack', return_value=0):
            battle._apply_native_skill(owner, battle.b, 'leader_skill')
        self.assertTrue(battle._buff(first, 'taunt'))
        self.assertFalse(battle.state(owner).get('empyrean_chains'))
        self.assertEqual(owner['_skill_cd'], 6)
        with patch.object(battle, '_roll_attack', side_effect=[1, 0, 1]):
            battle._apply_native_skill(owner, battle.b, 'leader_skill')
            battle.turn_start(owner)
        self.assertEqual([len(battle.state(u).get('empyrean_marks', [])) for u in battle.b], [1, 0, 1])
        self.assertEqual(owner['_skill_cd'], 4)
        self.assertFalse(battle._buff(dodged, 'stun') or battle._buff(dodged, 'curse'))
        visited, wave = battle.state(owner)['empyrean_chains'][0]
        self.assertEqual(visited, {id(first), id(landed)})
        self.assertEqual(list(map(id, wave)), [id(landed)])

    def test_dodged_pierce_keeps_existing_marks(self):
        battle, owner = self.battle([0])
        target = battle.b[0]
        mark(battle, owner, target)
        battle._apply_native_skill(owner, battle.b, 'skill')
        before = (owner['_skill_cd'], target['hp'])
        with patch.object(battle, '_roll_attack', return_value=0):
            battle.turn_start(owner)
        self.assertEqual(len(battle.state(target)['empyrean_marks']), 1)
        self.assertEqual((owner['_skill_cd'], target['hp']), before)

    def test_lethal_basic_focus_and_chain_hits_shorten_preparation(self):
        battle, owner = self.battle([0, 0, 0, 1])
        owner['_skill_cd'] = 6
        for foe in battle.b:
            foe['hp'] = 1
        with patch.object(battle, '_roll_attack', return_value=1):
            battle._basic_attack(owner, battle.b[0])
            basic(battle, owner, battle.b[1], focus=True)
            battle._apply_native_skill(owner, battle.b, 'leader_skill')
            battle.turn_start(owner)
        self.assertEqual(owner['_skill_cd'], 2)
        for foe in battle.b:
            self.assertLessEqual(foe['hp'], 0)
            self.assertFalse(battle.state(foe).get('empyrean_marks'))

    def test_chain_frontiers_cross_lanes_and_casts_are_independent(self):
        battle, owner = self.battle([0,0,1,1,1,2,2,2])
        for foe in battle.b:
            battle._add_buff(foe, 'taunt', 5)
        def hit(*unused):
            battle._ability_last_hit = True
        with patch.object(battle, '_native_damage', side_effect=hit):
            battle._apply_native_skill(owner, battle.b, 'leader_skill')
            first = battle.b[0]
            self.assertFalse(battle._buff(first, 'taunt'))
            self.assertTrue(battle._buff(first, 'curse') and battle._buff(first, 'stun'))
            visited, wave = battle.state(owner)['empyrean_chains'][0]
            self.assertEqual(len(wave), 1)
            for expected in (2, 4, 1):
                battle.turn_start(owner)
                self.assertEqual(len(battle.state(owner)['empyrean_chains'][0][1]), expected)
            self.assertEqual(len(visited), 8)
            self.assertTrue(all(len(battle.state(u)['empyrean_marks'])==1 for u in battle.b))
            battle.turn_start(owner)
            self.assertFalse(battle.state(owner).get('empyrean_chains'))
            battle._apply_native_skill(owner, battle.b, 'leader_skill')
            battle._apply_native_skill(owner, battle.b, 'leader_skill')
            left, right = battle.state(owner)['empyrean_chains']
            self.assertIsNot(left[0], right[0])
            self.assertEqual(left[0], right[0])
            battle.turn_start(owner)
            self.assertEqual([len(cast[1]) for cast in battle.state(owner)['empyrean_chains']], [2, 2])

