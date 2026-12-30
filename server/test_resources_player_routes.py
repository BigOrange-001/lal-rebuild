"""Exercise dungeon receipts, sweeps and a full tower climb on in-memory accounts.

These tests report three-star wins to the normal settlement path. They check
what a win pays, not whether the starter lineup can beat these opponents.
"""
import sqlite3
import unittest

from gateway import load_game_config
from gameplay_combat import GameplayCombat
from gameplay_economy import GameplayEconomy
from player_store import PlayerStore
from prepared_config import SOURCE


class Clock:
    timestamp = 1792425600

    def now(self):
        return self.timestamp


class ResourceRoutesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.document = load_game_config(SOURCE, Clock.timestamp)
        cls.cfg = cls.document['cfg']
        cls.stages = cls.cfg['combat_ploy']

    def setUp(self):
        db = sqlite3.connect(':memory:', check_same_thread=False)
        self.addCleanup(db.close)
        self.clock = Clock()
        self.store = PlayerStore(db, self.document, self.clock)
        self.uid = self.store.login(self.id())['uid']
        self.combat = GameplayCombat(self.store, self.document)
        self.team = [[iid, i, .25] for i, iid in enumerate(list(self.profile()['avatars'])[:3])]

    def profile(self):
        return self.store.profile_raw(self.uid)

    def clear(self, cid):
        start = self.combat._start_main(self.uid, dict(cid=cid, team=self.team, diff=0,
                                                        actionID='enter-' + cid))
        return self.combat._finish(self.uid, dict(cid=cid, diff=0, fight_id=start['fight_id'],
                                                  sign=1, combat_star=3, actionID='clear-' + cid))

    def test_ancient_trial_keeps_basic_materials_on_clear_and_sweep(self):
        for tier in range(3, 16):
            stage = self.stages[f'P_001_{tier}']
            self.assertEqual(stage['reward']['attrs'], {'dust': [3, 0, 0, 0], 'dn_stone': 3})
            self.assertEqual(stage['reward']['heroes'], [{'aid': 'A_3001_2', 'num': 1}])
            self.assertNotIn('items', stage['reward'])
            self.assertIn('共享', stage['info'])
            self.assertIn('德诺石×3', stage['info'])
            self.assertIn(stage['reward_note'], stage['info'])
        for tier in (3, 4, 15):
            cid = f'P_001_{tier}'
            before = self.profile()['attrs']
            won = self.clear(cid)
            self.assertEqual(won['dn_stone'] - before['dn_stone'], 3)
            self.assertEqual(won['dust'][0] - before['dust'][0], 3)
            self.assertEqual(len(won['get_avatars']), 1)
            swept = self.combat.dispatch(self.uid, 'user.stage_sweep', dict(
                cid=cid, diff=0, times=2, max_coin=0, actionID='repeat-' + cid))
            gift = swept['sweep']['gift_dict']
            self.assertEqual(gift['dn_stone'], 6)
            self.assertEqual(gift['dust'], [6, 0, 0, 0])
            self.assertEqual(gift['avatar'], {'A_3001_2': 2})
        self.assertEqual(self.profile()['records']['material_activity']['uses']['P_001'], 9)

    def test_tier_descriptions_match_the_grants(self):
        for chapter, key in (('P_103', 'dust'), ('P_105', 'items'), ('P_107', 'sp')):
            for tier in range(1, 6):
                cid = f'{chapter}_{tier}'
                stage = self.stages[cid]
                self.assertNotIn('见掉落预览', stage['info'])
                before = self.profile()['attrs']
                receipt = self.clear(cid)
                if key == 'items':
                    items = [u['eid'] for u in receipt['get_equips'].values()]
                    for row in stage['reward']['items']:
                        name = self.cfg['equip'][row['eid']]['name']
                        self.assertIn(f"{name}×{row['num']}", stage['info'])
                        self.assertEqual(items.count(row['eid']), row['num'])
                else:
                    delta = [n - old for n, old in zip(receipt['attrs'][key], before[key])]
                    self.assertEqual(delta, stage['reward']['attrs'][key])
                    self.assertIn('、'.join(map(str, delta)), stage['info'])
                self.clock.timestamp += 4 * 3600

    def test_climb_all_180_floors_without_seeding_progress(self):
        for floor in range(1, 181):
            self.clock.timestamp += 4 * 3600
            cid = f'P_200_{floor}'
            won = self.clear(cid)
            self.assertEqual(won['tower_floor'], floor + 1)
            if floor <= 40:
                self.assertEqual(len(won['get_avatars']), 1)
            else:
                souls = won['new_avatar_soul']
                self.assertEqual(len(souls), 10)
                self.assertEqual(sum(souls.values()), 100 + 2 * floor)
                self.assertIn(f'{sum(souls.values())}个', self.stages[cid]['info'])
        before = self.profile()['coin']
        economy = GameplayEconomy(self.store, self.document)
        gift = economy.get_pass_battle_gift(self.uid, dict(bid='P_200', diff=-1, actionID='complete'))
        self.assertEqual(gift['coin'] - before, 188888)


if __name__ == '__main__':
    unittest.main()
