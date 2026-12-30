"""Replays of legal player lineups that used to change the winner or stall."""
import unittest

from battle_engine import base_unit
from gateway import load_game_config
from manual_ability_sim import SkillCompleteBattle
from prepared_config import SOURCE
from siege_battle import end_action


class PlayerBattleStressTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = load_game_config(SOURCE)['cfg']

    def hero(self, number, team, lane=0, form='spec1', *, lead=False, pos=.48, level=99):
        return base_unit(self.cfg, f'A_{number}_6', level, 10 if level == 99 else 1,
                         lane, pos, lead, team, overrides={'battle_form': form})

    def battle(self, left, right):
        return SkillCompleteBattle(left, right, config=self.cfg, seed=204,
                                   max_rounds=120, trace_abilities=True)

    def test_syndra_keeps_ball_targets_after_pushing_the_front(self):
        b = self.battle([self.hero(1126, 1, form='balanced', level=1)],
                        [self.hero(1001, 2, form='balanced') for _ in range(4)])
        owner = b.a[0]
        owner['pos'] = 1774
        for enemy, pos in zip(b.b, (1380, 1191, 1160, 1150)):
            enemy['pos'] = pos
        # The last three are all within 250 of the front, but only two are hit.
        self.assertTrue(b._apply_native_skill(owner, b.b))
        self.assertEqual([u['pos'] for u in b.b], [980, 791, 760, 1150])
        self.assertTrue(b._buff(b.b[0], 'stun'))
        self.assertFalse(any(b._buff(u, 'stun') for u in b.b[1:]))

    def test_syndra_basic_range_is_not_ball_range(self):
        b = self.battle([self.hero(1126, 1, form='balanced', level=1)],
                        [self.hero(1001, 2, form='balanced')])
        owner, target = b.a[0], b.b[0]
        owner.update(pos=2130, _skill_cd=-1)
        target['pos'] = 1380
        self.assertFalse(b._use_skill_slot(owner, b.b, 'skill', '_skill_cd'))
        self.assertEqual((owner['_skill_cd'], target['pos']), (-1, 1380))

    def test_jarvan_ultimate_does_not_stun_distant_enemies(self):
        b = self.battle([self.hero(1007, 1, form='balanced', level=1, lead=True)],
                        [self.hero(1001, 2, form='balanced') for _ in range(3)])
        for enemy, pos in zip(b.b, (1380, 1080, 1079)):
            enemy['pos'] = pos
        self.assertTrue(b._apply_native_skill(b.a[0], b.b, 'leader_skill'))
        self.assertEqual([bool(b._buff(u, 'stun')) for u in b.b], [True, True, False])

    def test_jarvan_cluster_uses_front_target_in_either_roster_order(self):
        for side in (1, 2):
            for distances in ((900, 600, 300), (300, 600, 900)):
                with self.subTest(side=side, distances=distances):
                    caster = [self.hero(1007, side, form='balanced', level=1, lead=True)]
                    opponents = [self.hero(1001, 3 - side, form='balanced') for _ in distances]
                    b = self.battle(caster, opponents) if side == 1 else self.battle(opponents, caster)
                    owner, enemies = (b.a[0], b.b) if side == 1 else (b.b[0], b.a)
                    owner['pos'] = 1000 if side == 1 else 2000
                    for enemy, distance in zip(enemies, distances):
                        enemy['pos'] = owner['pos'] + (-distance if side == 1 else distance)
                    self.assertTrue(b._apply_native_skill(owner, enemies, 'leader_skill'))
                    self.assertEqual([bool(b._buff(u, 'stun')) for u in enemies],
                                     [d <= 600 for d in distances])

    def test_jarvan_cluster_uses_taunting_enemy_as_center(self):
        b = self.battle([self.hero(1007, 1, form='balanced', level=1, lead=True)],
                        [self.hero(1001, 2, form='balanced') for _ in range(2)])
        b.a[0]['pos'] = 1000
        b.b[0]['pos'], b.b[1]['pos'] = 700, 100
        b._add_buff(b.b[1], 'taunt', 2)
        self.assertTrue(b._apply_native_skill(b.a[0], b.b, 'leader_skill'))
        self.assertEqual([bool(b._buff(u, 'stun')) for u in b.b], [False, True])

    def test_swallowed_akali_cannot_dodge_and_counter_dragon_kaisa(self):
        # The old volley alternated Tahm and his hidden passenger. Akali
        # could dodge and counter from inside Tahm, winning on round three.
        b = self.battle([self.hero(1138, 1, form='spec2', lead=True),
                         self.hero(1015, 1, pos=.43)],
                        [self.hero(1801, 2, lead=True),
                         self.hero(1095, 2, form='spec2', pos=.41)])
        result = b.run()
        volley = [e['target'] for e in b.ability_events if e['kind'] == 'kaisa_missile'][:6]
        self.assertEqual(volley, ['A_1138_6'] * 6)
        self.assertEqual((result['winner'], result['rounds']), (2, 1))

    def test_kaisa_can_reacquire_passenger_after_tahm_dies(self):
        b = self.battle([self.hero(1801, 1, lead=True)],
                        [self.hero(1138, 2, form='spec2', lead=True, level=25),
                         self.hero(1109, 2, form='spec2', pos=.43)])
        tahm, guest = b.b
        self.assertTrue(b._apply_native_skill(tahm, b.a))
        self.assertIs(b.state(guest)['carrier'], tahm)
        self.assertTrue(b._apply_native_skill(b.a[0], b.b))
        shots = [e['target'] for e in b.ability_events if e['kind'] == 'kaisa_missile']
        self.assertEqual(shots[0], tahm['aid'])
        self.assertEqual(tahm['hp'], 0)
        self.assertIn(guest['aid'], shots)

    def test_three_lane_cleanup_reaches_the_last_fight(self):
        # Both flank winners used to idle indefinitely. Even the engineer's
        # two orphaned turrets could win on total HP at the simulation limit.
        for middle in (1014, 1801, 1802):
            with self.subTest(middle=middle):
                b = self.battle([self.hero(1801, 1, 0, lead=True),
                                 self.hero(1125, 1, 1, 'balanced', level=25),
                                 self.hero(1802, 1, 2)],
                                [self.hero(1003, 2, 0, 'balanced', level=25),
                                 self.hero(middle, 2, 1, lead=True),
                                 self.hero(1093, 2, 2, 'balanced', level=25)])
                result = b.run()
                self.assertLess(result['rounds'], b.max_rounds)
                self.assertEqual((b.a[0]['line'], b.a[2]['line']), (1, 1))
                self.assertFalse(any(u['hp'] > 0 for u in (b.b if result['winner'] == 1 else b.a)))
                if middle == 1014:
                    self.assertEqual(result['winner'], 1)

    def test_victory_transfers_whole_lane_but_retires_standing_bomb(self):
        for side in (1, 2):
            with self.subTest(side=side):
                allies = [self.hero(1808, side, 1, lead=True), self.hero(1125, side, 1, 'spec2'),
                          self.hero(1801, side, 0), self.hero(1802, side, 2)]
                enemies = [self.hero(1003, 3-side, 1, 'balanced', level=25),
                           self.hero(1015, 3-side, 0, lead=True), self.hero(1093, 3-side, 2)]
                b = self.battle(allies, enemies) if side == 1 else self.battle(enemies, allies)
                team, foes = (b.a, b.b) if side == 1 else (b.b, b.a)
                mundo, ziggs = team[:2]
                self.assertFalse(b._reline(mundo, 0, forced=True))
                self.assertTrue(b._apply_native_skill(ziggs, foes))
                bomb = next(u for u in team if u.get('_siege_bomb'))
                self.assertGreater(bomb['hp'], 0)
                end_action(b)
                self.assertEqual(mundo['line'], 1)
                self.assertTrue(b._apply_native_skill(mundo, foes))
                self.assertEqual(foes[0]['hp'], 0)
                end_action(b)
                self.assertEqual((mundo['line'], ziggs['line']), (0, 0))
                self.assertEqual(mundo['pos'], b._LINE_POS if side == 1 else 0)
                self.assertEqual(bomb['hp'], 0)
                self.assertNotIn('_siege_spent', bomb)

    def test_leaving_a_lane_alive_does_not_trigger_victory(self):
        b = self.battle([self.hero(1801, 1, lead=True), self.hero(1802, 1, 1)],
                        [self.hero(1125, 2), self.hero(1014, 2, 1, lead=True)])
        self.assertTrue(b._reline(b.b[0], 1))
        end_action(b)
        self.assertEqual(b.a[0]['line'], 0)
        self.assertNotIn(0, b._kaisa_closed_lanes)


if __name__ == '__main__':
    unittest.main()
