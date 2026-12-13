"""Exercise shortcut RPCs through the real player transaction boundary."""
import copy
import json
from pathlib import Path
import random
import sqlite3
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))

from gameplay_roster import EQUIP_WASH_MARK_COST, GameplayRosterEquipment
from player_store import GameplayFault, PlayerStore


class QuickGrowthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = json.loads((Path(__file__).resolve().parents[1] /
                                 'config/reconstruction/full-config.json').read_bytes())

    def setUp(self):
        db = sqlite3.connect(':memory:', check_same_thread=False)
        self.addCleanup(db.close)
        self.store = PlayerStore(db, self.config)
        self.uid = self.store.login('qol-growth')['uid']
        self.roster = GameplayRosterEquipment(self.store, self.config)
        self.roster.rng = random.Random(7)

        def seed(p):
            p.update(gold=1000000, lv=10, vip_lv=2, coin=0, mark=0)
            p['my_equips'] = {'eq': {'eid':'E_1001_3', 'lv':1, 'alchemy':[0, 0]}}
            p['avatars'] = {'hero': {'aid':'A_1001_3', 'lv':1, 'slv':9}}
            for i, aid in enumerate(['6996_5', '6997_3', '6998_4', '6992_6', '6992_4',
                                     '6993_5', '1002_3', '6996_3', '6998_5', '6997_5']):
                p['avatars'][str(i)] = {'aid': 'A_' + aid, 'lv':1, 'slv':1}
            p['avatars']['7']['lock'] = 1
            p['team'] = [['hero'], [], ['8']]
            p['attrs']['dn'] = {'1':[1, '9']}
        self.edit(seed)

    def edit(self, fn):
        self.store.atomic_update(self.uid, lambda p: (fn(p) or p, {}))

    def rpc(self, method, **params):
        return self.roster.dispatch(self.uid, 'user.' + method, params)

    def profile(self):
        return self.store.profile_raw(self.uid)

    def test_level_exact_budget_and_protected_cards(self):
        def near_level(p):
            p.update(gold=18)
            p['avatars']['hero']['exp'] = self.roster._exp_requirement('A_1001_3', 2) - 175
        self.edit(near_level)
        answer = self.rpc('avatar_quick_level_max', aid='hero', actionID='once')
        self.assertEqual((answer['consumed_count'], answer['gold'], answer['new_lv']), (2, 0, 2))
        self.assertEqual(set(answer['avatars']), {'hero','0','3','4','5','6','7','8','9'})
        self.assertTrue(self.rpc('avatar_quick_level_max', aid='hero', actionID='once')['replayed'])
        with self.assertRaises(GameplayFault):
            self.rpc('avatar_quick_level_max', aid='hero')
        self.assertEqual(self.profile()['gold'], 0)

    def test_stale_id_and_insufficient_level_progress_spend_nothing(self):
        self.edit(lambda p: (p['avatars']['hero'].update(lv=29) or p.update(gold=18)))
        before = self.profile()
        for target in ('A_1001_3|missing', 'hero'):
            with self.assertRaises(GameplayFault):
                self.rpc('avatar_quick_level_max', aid=target)
        self.assertEqual(self.profile(), before)

    def test_full_level_uses_minimal_overflow(self):
        self.edit(lambda p: p['avatars']['hero'].update(lv=29))
        answer = self.rpc('avatar_quick_level_max', aid='hero')
        self.assertEqual((answer['new_lv'],answer['consumed_count']), (30,1))
        self.assertNotIn('0', answer['avatars'])
        with self.assertRaises(GameplayFault):
            self.rpc('avatar_quick_level_max', aid='hero')

    def test_pending_hero_cannot_be_fed(self):
        self.edit(lambda p: p['attrs'].update(avatar_culture={'aid':'hero'}))
        for method in ['avatar_quick_level_max','avatar_quick_skill_max']:
            with self.assertRaises(GameplayFault) as error:
                self.rpc(method, aid='hero')
            self.assertEqual(error.exception.code, 'PendingOperation')

    def test_skill_stops_at_ten_on_first_success(self):
        with patch.object(self.roster.rng, 'randrange', return_value=0):
            answer = self.rpc('avatar_quick_skill_max', aid='hero')
        self.assertEqual((answer['new_slv'],answer['consumed_count'],answer['gold']), (10,1,999990))
        self.assertNotIn('4',answer['avatars'])
        self.assertIn('3',answer['avatars'])

    def test_max_rise_matches_repeated_single_clicks_with_same_rolls(self):
        for seed in (3, 7, 21):
            with self.subTest(seed=seed):
                single = self.profile()
                single.update(gold=5000, lv=100, vip_lv=8)
                batch = copy.deepcopy(single)
                self.roster.rng = random.Random(seed)
                level = 1
                steps = criticals = 0
                while True:
                    try:
                        next_level, _ = self.roster._mutate(
                            single, 'user.equip_rise', {'eqid': 'eq', 'lv': level})
                    except GameplayFault as exc:
                        self.assertEqual(exc.code, 'InsufficientResource')
                        break
                    steps += 1
                    criticals += int(next_level > level + 1)
                    level = next_level
                self.roster.rng = random.Random(seed)
                result = self.roster._mutate(batch, 'user.equip_rise_max', {'eqid': 'eq', 'lv': 1})
                self.assertGreater(steps, 1)
                self.assertEqual(result, [level, single['gold'], steps, criticals])
                self.assertEqual(batch, single)

    def test_max_rise_clamps_crit_and_stops_when_poor(self):
        with patch('gameplay_roster.equipment_upgrade_result', side_effect=lambda lv,*args: lv+10):
            level, gold, steps, crits = self.rpc('equip_rise_max', eqid='eq', lv=1)
        self.assertEqual((level,steps,crits), (16,2,2))
        with self.assertRaises(GameplayFault):
            self.rpc('equip_rise_max', eqid='eq', lv=16)
        self.edit(lambda p:p.update(lv=80, gold=0))
        with self.assertRaises(GameplayFault):
            self.rpc('equip_rise_max', eqid='eq', lv=16)

    def wash(self, kind):
        return self.rpc('equip_wash', eqid='eq', auto_accept=True, preferred_type=kind)

    def test_auto_accept_and_currency_policy(self):
        cfg = self.roster.simple['equip_config']
        fee = int(cfg[8])+3*int(cfg[9])
        mark = self.roster.simple.get('equip_wash_mark_cost', EQUIP_WASH_MARK_COST)
        self.edit(lambda p: p.update(mark=mark*2,coin=fee))
        self.rpc('equip_wash',eqid='eq',num=1,ttype='mark')
        first = self.wash('mark')
        self.assertEqual((first['num'],first['stopped_reason'],first['coin']), (1,'insufficient',fee))
        self.assertNotIn('equip_wash',self.profile()['attrs'])
        self.assertGreater(sum(first['item']['new_4attrs'].values()),0)
        self.assertEqual(self.wash('mark')['num'],0)
        second = self.wash('auto')
        self.assertEqual((second['ttype'],second['coin']), ('coin',0))
        self.assertEqual(self.profile()['records']['coin_wash_count'],1)
        self.assertNotIn('equip_wash',self.profile()['attrs'])

    def test_auto_switch_and_stop_at_full_without_new_charge(self):
        self.edit(lambda p: p.update(mark=1000000, coin=1000000))
        self.edit(lambda p: p['my_equips']['eq'].update(lv=20))
        first = self.wash('auto')
        self.assertEqual((first['num'],first['ttype']), (10,'mark'))
        def fill(p):
            item = p['my_equips']['eq']
            item['halo'] = {'lv':self.roster.simple['equipwash'][5], 'exp':0}
            values = item['new_4attrs']
            key = max(values,key=values.get)
            values[key] += self.roster._equip_wash_point_cap(item)-sum(values.values())
        self.edit(fill)
        before = self.profile()
        answer = self.wash('auto')
        self.assertEqual((answer['num'],answer['stopped_reason']), (0,'full'))
        self.assertEqual(answer['mark'],before['mark'])

    def test_clear_all_seven_slots_preserves_other_squad(self):
        def dress(p):
            p['abyss_relics']={'relic':{'id':'relic'}}
            p['squad_equips'][0][0]=['eq']+[None]*5+['relic']
        self.edit(dress)
        before=self.profile()
        rows=[[None]*7 for _ in range(6)]
        result=self.rpc('equip_dress',data=rows,squad_index=0)
        self.assertEqual(result['as_equips'],rows)
        self.assertEqual(result['squad_equips'][1:],before['squad_equips'][1:])
        self.assertIn('relic',result['abyss_relics'])
