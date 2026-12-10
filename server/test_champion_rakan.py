import unittest
from pathlib import Path
from unittest.mock import patch

from abyss_equip_passives import origin
from battle_engine import base_unit
from champion_kaisa import AID as KAISA
from champion_kaisa_battle import apply_beacon
from champion_rakan import AID, CAPTAIN, NORMAL, PASSIVE
from champion_rakan_battle import DODGE, SHIELD, SHIELD_PREFIX, charmed, dodge_points, incoming_damage
from combat_math import level_stats
from gateway import load_game_config
from manual_ability_sim import SkillCompleteBattle
from roguelite_abyss import unlocked_pool
from rune_wars_volibear import AID as VOLIBEAR


class ChampionRakanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        cls.cfg = load_game_config(root / 'config/reconstruction/full-config.json')['cfg']

    def unit(self, aid, team, lane, pos, *, hp=None, reach=None, rank=1):
        unit = base_unit(self.cfg, aid, 60, rank, lane, .5, aid in (AID, VOLIBEAR), team)
        unit['pos'] = pos
        if hp is not None:
            unit['hp'] = hp
        if reach is not None:
            unit['manual_attack_range'] = reach
        return unit

    def battle(self, ally_specs=(), foe_specs=(), *, side=1):
        other = 3 - side
        owner = self.unit(AID, side, 0, 2400 if side == 1 else 600)
        allies = [owner, *(self.unit(aid, side, lane, pos) for aid, lane, pos in ally_specs)]
        foes = [self.unit(aid, other, lane, pos, reach=reach) for aid, lane, pos, reach in foe_specs]
        return SkillCompleteBattle(*(allies, foes) if side == 1 else (foes, allies), config=self.cfg)

    @staticmethod
    def rakan_shields(unit):
        return [buff for key, buff in unit['_buffs'].items() if key.startswith(SHIELD_PREFIX)]

    def test_recruitment_matches_other_six_star_skins(self):
        cfg = self.cfg
        simple = cfg['system_simple']
        pools = cfg['summon_calibration']['pools']
        self.assertEqual(cfg['avatar'][AID]['hero_category_104'], 'skin')
        self.assertEqual(simple['skin_hero_ids'].count(AID), 1)
        self.assertFalse(any(card['id'] == AID for row in pools['normal']['qualities'].values()
                             for card in row['cards']))
        for pool in ('advanced', 'vip'):
            with self.subTest(pool=pool):
                cards = pools[pool]['qualities']['orange']['cards']
                peer_weight = next(card['weight'] for card in cards if card['id'] == VOLIBEAR)
                self.assertGreater(peer_weight, 0)
                self.assertEqual([card['weight'] for card in cards if card['id'] == AID], [peer_weight])
        activity = cfg['ploy_system_simple']['extract_avatar']['activity_pool']
        self.assertEqual([row for row in activity if row['aid'] == AID],
                         [{**next(row for row in activity if row['aid'] == VOLIBEAR), 'aid': AID}])
        self.assertIn(AID, simple['vip_daily_pack_pools_105']['skin_orange'])
        self.assertIn(AID, simple['roguelite_abyss']['enemy_skin_orange'])
        self.assertNotIn(AID, unlocked_pool({}, cfg)[2])
        iid = AID + '|1'
        self.assertIn(AID, unlocked_pool({'avatars': {iid: {'aid': iid}}}, cfg)[2])

    def test_derived_relic_damage_can_trigger_aid(self):
        for source_tag in ('relic_reflect', 'relic_burst'):
            with self.subTest(source_tag=source_tag):
                battle = self.battle([('A_1001_5', 0, 2500)], [('A_1001_5', 0, 1200, 350)])
                ally = battle.a[1]
                ally.update(hp=600, hp_max=1000)
                with origin(battle, source_tag):
                    battle._injured(ally, 100, 3, source=battle.b[0], derived=True)
                self.assertEqual(ally['hp'], 500)
                self.assertEqual(len(self.rakan_shields(ally)), 1)

    def test_panel_timing_and_exact_normal_growth(self):
        row = self.cfg['avatar'][AID]
        self.assertEqual(list(level_stats(row, 60).values()), [69865, 6646, 3749, 3919])
        self.assertEqual([self.cfg['skill'][s]['pl'][:2] for s in (NORMAL, CAPTAIN, PASSIVE)],
                         [[0, 2], [1, 3], [0, 0]])
        first, last = (self.unit(AID, 1, 0, 1500, rank=rank)['skill']['skills'][0] for rank in (1, 10))
        for i in (4, 9, 10, 11, 12):
            self.assertEqual(last[i], first[i] * 2)

    def test_entrance_range_ranged_priority_and_formation_on_both_sides(self):
        for side in (1, 2):
            with self.subTest(side=side):
                position = (lambda p: p) if side == 1 else (lambda p: 3000 - p)
                battle = self.battle([('A_1001_5', 0, position(2300)), ('A_1002_5', 0, position(2900))], [
                    ('A_1001_5', 0, position(1200), 350),
                    ('A_1001_5', 0, position(1025), 350),
                    ('A_1001_5', 0, position(650), 550),
                    ('A_1001_5', 0, position(100), 350),
                ], side=side)
                allies, foes = (battle.a, battle.b) if side == 1 else (battle.b, battle.a)
                owner, aid, outside = allies
                front, mid, ranged, far = foes
                owner['hp'] -= 12000
                aid['hp'] = aid['hp_max'] // 3
                outside['hp'] = outside['hp_max'] * 3 // 4
                with patch.object(battle, '_roll_attack', return_value=1):
                    self.assertTrue(battle._apply_native_skill(owner, foes))
                self.assertEqual(owner['pos'], aid['pos'])
                self.assertEqual(mid['pos'], front['pos'])
                self.assertEqual(ranged['pos'], position(1250))  # Native minimum spacing clamps the pull.
                self.assertEqual(far['pos'], position(100))
                self.assertIsNone(battle._buff(far, 'stun'))
                self.assertEqual(battle._buff(ranged, 'stun').round, 1)
                self.assertAlmostEqual(1 / (1 + battle._buff_value(ranged, 'weak')), .65)
                self.assertIsNotNone(battle._buff(ranged, 'curse'))
                self.assertGreater(aid['hp'], aid['hp_max'] // 3)
                self.assertGreater(battle._buff_value(aid, 'shield'), 0)
                self.assertEqual(outside['hp'], outside['hp_max'] * 3 // 4)
                self.assertEqual(len(self.rakan_shields(owner)), 4)

    def test_quickness_locks_weighted_power_buries_backline_and_invokes_kaisa(self):
        battle = self.battle([(KAISA, 0, 2500), ('A_1001_5', 1, 2650)], [
            ('A_1001_5', 0, 1100, 350), ('A_1001_5', 1, 1450, 350),
            ('A_1001_5', 1, 1000, 350), ('A_1001_5', 1, 200, 500),
            ('A_1001_5', 1, 150, 350),
        ])
        owner, kaisa, friend = battle.a
        local, front, core, ranged, far = battle.b
        local['ap'] = 20000            # Highest attack lives on the original lane.
        core.update(hp=200000, hp_max=200000)
        friend['hp'] //= 2
        apply_beacon(battle, kaisa, core)
        with patch.object(battle, '_roll_attack', return_value=1):
            self.assertTrue(battle._apply_native_skill(owner, battle.b, 'leader_skill'))
        self.assertEqual((owner['line'], owner['pos']), (1, friend['pos']))
        self.assertEqual((core['pos'], ranged['pos'], far['pos']), (1500, 1500, 850))
        self.assertFalse(core['_champ_kaisa_beacons'])
        self.assertEqual(kaisa['_champ_kaisa']['escort_count'], 1)
        self.assertEqual(battle._buff_value(friend, DODGE), 15)
        self.assertEqual(dodge_points(battle, owner), 40)
        self.assertIsNone(battle._buff(local, 'charm'))
        self.assertEqual(battle._buff(ranged, 'silence').round, 2)
        self.assertEqual(battle._buff(front, 'charm').round, 2)
        self.assertEqual(incoming_damage(battle, front, 100, 2, None), 125)
        self.assertTrue(charmed(battle, front))
        battle._settle_turn_buffs(front)
        self.assertTrue(charmed(battle, front))
        battle._settle_turn_buffs(front)
        self.assertFalse(charmed(battle, front))
        self.assertEqual(incoming_damage(battle, front, 100, 2, None), 125)
        self.assertEqual(battle._get_de_ph(front), int(front['de_ph'] * .75))
        battle.add_purify_charges(front, 1)
        self.assertEqual(battle._get_de_ph(front), front['de_ph'])

    def test_purify_blocks_and_cancels_charm_as_one_common_debuff(self):
        battle = self.battle(foe_specs=[('A_1001_5', 0, 1200, 350)])
        owner, target = battle.a[0], battle.b[0]
        battle.add_purify_charges(target, 1)
        battle.control(owner, target, 'charm', 2, .25)
        self.assertFalse(charmed(battle, target))
        self.assertEqual(battle._purify_layers(target), 0)
        battle.control(owner, target, 'weak', 2, .1)
        battle.control(owner, target, 'charm', 2, .25)
        battle.add_purify_charges(target, 1)
        self.assertTrue(charmed(battle, target))
        self.assertIsNone(battle._buff(target, 'weak'))
        battle.add_purify_charges(target, 1)
        self.assertIsNone(battle._buff(target, 'charm'))
        self.assertEqual(battle._get_de_ph(target), target['de_ph'])
        self.assertEqual(incoming_damage(battle, target, 100, 2, None), 100)

    def test_active_shields_keep_their_timers_and_absorb_oldest_first(self):
        battle = self.battle([('A_1001_5', 0, 2600)], [('A_1001_5', 0, 1200, 350)])
        owner, ally = battle.a
        with patch.object(battle, '_roll_attack', return_value=1):
            self.assertTrue(battle._apply_native_skill(owner, battle.b))
            old, = self.rakan_shields(ally)
            battle._settle_turn_buffs(ally)
            self.assertTrue(battle._apply_native_skill(owner, battle.b, 'leader_skill'))
        self.assertEqual([shield.round for shield in self.rakan_shields(ally)], [1, 2])
        self.assertIs(self.rakan_shields(ally)[0], old)
        new_key = battle._add_buff(ally, SHIELD, 0, 40, source=owner)
        new = battle._buff(ally, new_key)
        before = (old.value, new.value)
        battle._injured(ally, 10, 2, source=battle.b[0], derived=True)
        self.assertLess(old.value, before[0])
        self.assertEqual(new.value, before[1])  # The newer shield expires sooner.
        battle._settle_turn_buffs(ally)
        self.assertIsNone(battle._buff(ally, new_key))
        self.assertEqual([shield.round for shield in self.rakan_shields(ally)], [0, 1])
        battle._remove_buff(ally, 'shield')
        self.assertEqual(battle._buff_value(ally, 'shield'), 0)

    def test_aid_cleanses_and_stacks_with_priority_and_round_limit(self):
        battle = self.battle([('A_1001_5', 0, 2600), ('A_1001_5', 1, 2500)], [
            ('A_1001_5', 0, 1200, 350), ('A_1001_5', 1, 1200, 350),
        ])
        owner, local, remote = battle.a
        foe = battle.b[0]
        local['hp'] = local['hp_max'] // 2
        first_feather, = self.rakan_shields(owner)
        initial_feather = first_feather.value
        first_feather.value = 1
        battle._add_buff(owner, 'weak', 2, .2)
        battle._add_buff(remote, 'stun', 1)
        self.assertEqual(owner['line'], 0)
        self.assertGreater(battle._buff_value(local, 'shield'), 0)
        self.assertIsNotNone(battle._buff(remote, 'stun'))
        self.assertIsNone(battle._buff(owner, 'weak'))
        self.assertEqual([shield.value for shield in self.rakan_shields(owner)], [1, initial_feather])
        battle._add_buff(remote, 'silence', 1)
        self.assertEqual(battle._buff_value(remote, 'shield'), 0)
        local['hp'] = local['hp_max']
        battle.round_index += 1
        battle._injured(remote, remote['hp_max'] // 2, 2, source=foe)
        self.assertEqual(owner['line'], 1)
        self.assertIsNone(battle._buff(remote, 'stun'))
        self.assertIsNotNone(battle._buff(remote, 'silence'))
        self.assertGreater(battle._buff_value(remote, 'shield'), 0)
        self.assertEqual(len(self.rakan_shields(owner)), 3)

    def test_solo_lane_and_control_disable_mobility_and_passive_bonuses(self):
        battle = self.battle([('A_1001_5', 1, 2200)], [
            (VOLIBEAR, 0, 900, 550), ('A_1001_5', 0, 1200, 350), ('A_1001_5', 1, 1100, 350),
        ])
        owner, remote = battle.a
        voli, front, stronger = battle.b
        stronger.update(hp=200000, hp_max=200000)
        battle._add_buff(remote, 'stun', 1)
        self.assertEqual(owner['line'], 0)
        self.assertEqual(dodge_points(battle, owner), 25)
        self.assertEqual(incoming_damage(battle, owner, 100, 2, None), 75)
        battle._add_buff(owner, 'camille_wild', 2)
        self.assertEqual(dodge_points(battle, owner), 0)
        self.assertEqual(incoming_damage(battle, owner, 100, 2, None), 100)
        self.assertFalse(battle._apply_native_skill(owner, battle.b, 'leader_skill'))
        battle._remove_buff(owner, 'camille_wild')
        self.assertTrue(battle._apply_native_skill(voli, battle.a, 'leader_skill'))
        before = voli['pos']
        self.assertTrue(battle._apply_native_skill(owner, battle.b, 'leader_skill'))
        self.assertEqual(voli['pos'], before)
        self.assertEqual(owner['line'], 0)
        self.assertIsNone(battle._buff(stronger, 'charm'))
