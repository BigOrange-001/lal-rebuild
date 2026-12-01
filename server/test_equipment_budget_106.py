"""Check final runtime budgets, recorded rolls and signature ownership."""
import copy
import json
import sqlite3
import unittest
from collections import Counter, defaultdict
from unittest.mock import patch

from battle_engine import base_unit
from equipment_budget_106 import DESIGN
from equipment_growth_v2 import main_stat, to_int
from gameplay_roster import GameplayRosterEquipment
from gameplay_common import grant_reward
from player_store import PlayerStore
from gateway import Backend
from manual_ability_sim import SkillCompleteBattle


class EquipmentBudgetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        backend = Backend(':memory:', DESIGN.with_name('full-config.json'))
        cls.addClassCleanup(backend.db.close)
        cls.cfg = backend.config['cfg']
        cls.roster = GameplayRosterEquipment(None, backend.config)
        cls.design = json.loads(DESIGN.read_text('utf-8'))

    def test_each_allocation_at_every_reachable_stage_and_roll(self):
        quality = [84, 133, 168, 210, 350, 700, 700 * 1.12**3, 700 * 1.12**6]
        simple = self.cfg['system_simple']
        for eid, allocation in self.design['items'].items():
            row = self.cfg['equip'][eid]
            base = row['quality']
            rolls = (1200000,) if 'owners' in allocation else (850000, 1000000, 1150000)
            anchors = quality.copy()
            if 'owners' not in allocation and base <= 5:
                orange_share = 0.85 if base == 5 else 0.70
                anchors[5:] = [budget * orange_share for budget in anchors[5:]]
                if base <= 4:
                    anchors[4] = 350 * 0.85
            for star in range(base, 9):
                for phase in range(1 if star == 8 else 3):
                    target = anchors[star - 1]
                    if phase:
                        target *= (anchors[star] / target)**(phase / 3)
                    item = {'eid': eid, 'alchemy': [phase, star - base]}
                    rate = self.roster._equip_alchemy_rate(item, 0)
                    for ppm in rolls:
                        item['stat_roll_ppm'] = ppm
                        for lv, growth in ((1, 1), (200, 25)):
                            actual = [main_stat(b, lv, simple, item, alchemy_rate=rate) for b in row['pl'][:4]]
                            expected = [to_int(unit * pct / 100 * target / 700 * ppm / 1000000 * growth)
                                        for unit, pct in zip((16000, 700, 1600, 1600), allocation['shares'])]
                            self.assertEqual(actual, expected, (eid, star, phase, ppm, lv))

    def test_all_exclusive_allocations_match_current_skill_owners(self):
        owners = defaultdict(set)
        simple = self.cfg['system_simple']
        for aid, bonds in simple['equipment_bonds_104'].items():
            for bond in bonds:
                if bond['kind'] == 'exclusive':
                    owners[bond['equipment']].add(aid)
        allocations = {eid: set(row['owners']) for eid, row in self.design['items'].items() if 'owners' in row}
        self.assertEqual(allocations, owners)
        self.assertEqual(set(allocations), set(simple['equipment_roll_policy']['exclusive_ids']))
        self.assertEqual(self.cfg['equip']['E_1031_6']['pl'][:4], [11200, 70, 160, 160])
        self.assertEqual(self.cfg['equip']['E_1041_6']['pl'][:4], [12000, 175, 0, 0])

    def test_books_and_legacy_terminal_instances(self):
        rate = self.roster._equip_alchemy_rate
        self.assertAlmostEqual(rate({'eid': 'E_6001_2', 'alchemy': [0, 6]}, 0), 1.12**18)
        self.assertEqual(rate({'eid': 'E_1001_2', 'alchemy': [2, 6]}, 0),
                         rate({'eid': 'E_1001_2', 'alchemy': [0, 6]}, 0))

    def test_affix_coverage_by_quality_and_acquisition(self):
        counts = defaultdict(Counter)
        for eid, design in self.design['items'].items():
            row = self.cfg['equip'][eid]
            pair = row['pl'][6:8]
            self.assertEqual(set(pair), set(design['affixes']))
            counts[row['quality'], bool(design.get('owners'))].update(pair)
        ordinary = counts[5, False] + counts[6, False]
        self.assertEqual(dict(ordinary), dict.fromkeys(('crit','hit','flee','tough'), 32))
        for quality in (5, 6):
            all_drops = counts[quality, True] + counts[quality, False]
            self.assertLessEqual(max(all_drops.values()) - min(all_drops.values()), 1)
        self.assertEqual(self.cfg['equip']['E_1004_5']['pl'][6:8], ['crit', 'hit'])

    def test_grants_pending_wash_and_inheritance_across_update(self):
        db = sqlite3.connect(':memory:', check_same_thread=False)
        self.addCleanup(db.close)
        doc = {'cfg': self.cfg}
        store = PlayerStore(db, doc)
        uid = store.login('affix-upgrade')['uid']
        roster = GameplayRosterEquipment(store, doc)
        eid = 'E_1004_5'

        def seed(profile):
            profile['as_equips'] = [[] for _ in range(6)]
            profile['mark'] = 100000
            profile['my_equips'] = {'old': {'eid':eid, 'lv':5, 'wash_schema_version':1,
                'new_4attrs':{'flee':11, 'tough':7}, 'alchemy':[0,0]}}
            profile['attrs']['equip_wash'] = {'eqid':'old','rolled':{'flee':2,'tough':3}}
            grant_reward(profile, {'items':[{'eid':eid,'num':1}]}, doc)
            self.assertEqual(roster._new_equip(profile, eid), 'eq1')
            return profile, {}
        store.atomic_update(uid, seed)
        mail = store.send_mail('affix-upgrade', 'gear', {'equip':{eid:1}}, 'affix-mail')
        store.claim(uid, mail)
        roster.dispatch(uid, 'user.equip_wash_save', {'actionID':'pending-from-before'})
        items = store.profile_raw(uid)['my_equips']
        self.assertEqual(items['old']['native_affixes'], ['flee','tough'])
        self.assertEqual(items['old']['new_4attrs'], {'hit':0,'crit':0,'flee':13,'tough':10})
        for key in ('eq0','eq1','eq2'):
            self.assertEqual(items[key]['native_affixes'], ['crit','hit'])
        for key in ('old','eq0'):
            args = {'eqid':key,'num':1,'ttype':'mark','actionID':'roll-'+key}
            delta = roster.dispatch(uid, 'user.equip_wash', args)[1]
            self.assertGreater(sum(delta.values()), 0)
            self.assertLessEqual({k for k,v in delta.items() if v}, set(items[key]['native_affixes']))
            roster.dispatch(uid, 'user.equip_wash_cancel', {'actionID':'cancel-'+key})
        result = roster.dispatch(uid, 'user.equip_inherit', {'eqids':['eq0','old'], 'actionID':'inherit-old'})
        self.assertEqual(result['inherit_4attrs'], {'flee':38,'tough':35,'hit':0,'crit':0})
        self.assertEqual(result['my_equips']['eq0']['native_affixes'], ['crit','hit'])

    def test_nurse_signature_trades_normal_heal_for_survival_and_captain_retribution(self):
        aid, eid = 'A_1208_6', 'E_1031_6'
        iid = aid + '|1'
        profile = {
            'avatars': {iid: {'aid': aid, 'lv': 60, 'slv': 1}}, 'team': [[iid]],
            'my_equips': {'weapon': {'eid': eid, 'lv': 60, 'stat_roll_ppm': 1200000, 'alchemy': [0, 0]}},
            'as_equips': [['weapon']], 'attrs': {'team_num': 0, 'dn': {}},
        }
        weapon = self.cfg['equip'][eid]
        with patch.dict(weapon, pl=[0, 700, 0, 0, *weapon['pl'][4:]]):
            old = self.roster.battle_attributes(profile, iid)
        new = self.roster.battle_attributes(profile, iid)
        self.assertEqual(new['equipment_bonds_104'], [eid])
        for stat in ('hp_max', 'de_ph', 'de_ma'):
            self.assertGreater(new[stat], old[stat])

        def damage_at_full_health(panel, slot):
            owner = base_unit(self.cfg, aid, 60, 1, leader=True, overrides=copy.deepcopy(panel))
            enemy = base_unit(self.cfg, 'A_1001_5', 60, 1, team=2)
            owner['pos'], enemy['pos'] = 1000, 1040
            enemy['hp'] = enemy['hp_max'] = 10**9
            battle = SkillCompleteBattle([owner], [enemy], config=self.cfg)
            for team in (battle.a, battle.b):
                team[0]['_team'] = team
            battle._apply_native_skill(battle.a[0], battle.b, slot)
            return enemy['hp_max'] - battle.b[0]['hp']

        self.assertGreater(damage_at_full_health(new, 'leader_skill'), damage_at_full_health(old, 'leader_skill'))
        self.assertLess(damage_at_full_health(new, 'skill'), damage_at_full_health(old, 'skill'))
