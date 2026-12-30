"""Player sequences that cross exploration, progression, and the battle ledger."""
import sqlite3
import unittest

from gameplay_combat import GameplayCombat
from gateway import load_game_config
from player_store import GameplayFault, PlayerStore
from prepared_config import SOURCE


class OutingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = load_game_config(SOURCE, prepared_metadata={})

    def setUp(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        self.store = PlayerStore(db, self.doc)
        self.uid = self.store.login(self.id())['uid']
        self.combat = GameplayCombat(self.store, self.doc)
        self.team = ['A_1103_6|11', 'A_1036_6|12', 'A_1040_6|13']
        self.weak = 'A_1002_3|14'

        def seed(p):
            p['lv'] = 99
            for iid in self.team + [self.weak]:
                lv = 1 if iid == self.weak else 99
                p['avatars'][iid] = dict(id=iid, aid=iid, lv=lv, slv=min(lv, 10), phase=0, morph=0)
            return p, {}
        self.store.atomic_update(self.uid, seed)

    def call(self, method, **params):
        return self.combat.dispatch(self.uid, 'user.' + method, params)

    def test_send_away_must_not_consume_locked_or_pending_cultivation_cards(self):
        first, second = self.team[:2]
        for status, fault in [('lock', 'HeroLocked'), ('aid', 'PendingOperation'), ('eqid', 'PendingOperation')]:
            def protect(p):
                p['avatars'][second]['lock'] = int(status == 'lock')
                p['attrs']['avatar_culture'] = {} if status == 'lock' else {status: second}
                return p, {}
            self.store.atomic_update(self.uid, protect)
            before = self.store.profile_raw(self.uid)
            with self.assertRaises(GameplayFault) as caught:
                self.call('expedition', aids=[first, second])
            self.assertEqual(caught.exception.code, fault)
            self.assertEqual(self.store.profile_raw(self.uid), before)

    def test_bench_a_level_one_opener_cannot_freeze_map_at_its_power(self):
        self.call('exploration_make_army', aids=[self.weak])
        weak = self.call('exploration_opponent')
        self.call('exploration_make_army', aids=self.team)
        strong = self.call('exploration_opponent')
        self.assertGreater(strong['power'], weak['power'])
        self.call('exploration_make_army', aids=[self.weak])
        self.assertEqual(self.call('exploration_opponent')['units'], strong['units'])
        self.call('exploration_make_army', aids=self.team)
        start = self.call('exploration_combat', team=[[iid, 0, .2 + .1*i] for i, iid in enumerate(self.team)])
        self.assertEqual(start['orgin_team_b'], strong['units'])

    def test_one_hp_survives_removing_mode_health_boost_but_death_sticks(self):
        self.call('exploration_make_army', aids=self.team)
        bonus = self.call('exploration_buy_mode')
        self.assertEqual(bonus['stage_mode'][0], 'hp')
        start = self.call('exploration_combat', team=[[iid, 0, .2 + .1*i] for i, iid in enumerate(self.team)])
        final = start['orgin_team_a']
        final[0]['hp'], final[1]['hp'] = 1, -42
        result = self.call('battle_finish', fight_kind='exploration', fight_id=start['fight_id'],
                           metadata=start['metadata'], sign=1, teams={'team_a': final})
        live, fallen, unhurt = [result['army'][iid] for iid in self.team]
        self.assertEqual(live['current_hp'], 1)
        self.assertEqual(fallen['current_hp'], 0)
        self.assertEqual(unhurt['current_hp'], unhurt['max_hp'])
        self.call('exploration_get_reward')
        next_fight = self.call('exploration_combat', team=[[self.team[0], 0, .2]])
        self.assertEqual(next_fight['orgin_team_a'][0]['hp'], 1)
