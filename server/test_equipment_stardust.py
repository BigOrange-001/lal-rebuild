"""Stardust decomposition, stardust alchemy and affix inheritance."""
import json
import sqlite3
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from equipment_growth_v2 import instance_affixes, template_wash_stats, wash_stats
from equipment_magic import apply_equipment_magic_config
from equipment_stardust import alchemy_cost, decompose_yield, stardust_for_star
from gameplay_roster import GameplayRosterEquipment
from player_store import GameplayFault, PlayerStore


class FixedRandom:
    def __init__(self, value):
        self.value = value

    def random(self):
        return self.value

    @staticmethod
    def randint(low, _high):
        return low


class StardustRulesTest(unittest.TestCase):
    def test_decomposition_yield_counts_same_star_copies_by_phase(self):
        self.assertEqual([stardust_for_star(s) for s in range(1, 9)],
                         [1, 4, 16, 64, 256, 1024, 4096, 16384])
        for phase in range(3):
            for base, extra, base_yield, base_refund_percent in (
                (5, 0, 256, 20), (5, 1, 1024, 20), (6, 0, 1024, 40),
                (5, 2, 4096, 20), (6, 1, 4096, 20),
            ):
                with self.subTest(base=base, extra=extra, phase=phase):
                    item = {'eid': f'E_1001_{base}', 'alchemy': [phase, extra]}
                    copies = phase + 1
                    expected_yield = base_yield * copies
                    self.assertEqual(decompose_yield(item), expected_yield)
                    self.assertEqual(expected_yield * 100, alchemy_cost(item) * base_refund_percent * copies)
        self.assertEqual(decompose_yield({'eid': 'E_1001_6', 'alchemy': [0, 2]}), 16384)
        self.assertEqual(decompose_yield({'eid': 'E_6001_2'}), 0)

    def test_alchemy_cost_discounts_native_orange_only_while_orange(self):
        self.assertEqual(alchemy_cost({'eid': 'E_1001_6'}), 2560)
        for phase in range(3):
            for base, extra, cost in (
                (5, 0, 1280), (5, 1, 5120), (6, 0, 2560),
                (5, 2, 20480), (6, 1, 20480),
            ):
                with self.subTest(base=base, extra=extra, phase=phase):
                    item = {'eid': f'E_1001_{base}', 'alchemy': [phase, extra]}
                    self.assertEqual(alchemy_cost(item), cost)


class StardustFlowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = json.loads((Path(__file__).resolve().parents[1] /
                                 'config/reconstruction/full-config.json').read_text(encoding='utf-8'))

    def setUp(self):
        self.config = apply_equipment_magic_config(self.source)
        self.simple = self.config['cfg']['system_simple']
        self.db = sqlite3.connect(':memory:', check_same_thread=False)
        self.addCleanup(self.db.close)
        self.store = PlayerStore(self.db, self.config)
        self.uid = self.store.login('stardust-test')['uid']
        self.roster = GameplayRosterEquipment(self.store, self.config)

        def seed(profile):
            profile['my_equips'] = {
                'eq0': {'eid': 'E_1001_3', 'lv': 1, 'alchemy': [0, 0]},
                'eq1': {'eid': 'E_1001_3', 'lv': 1, 'alchemy': [0, 0]},
                'eq2': {'eid': 'E_1002_3', 'lv': 1, 'alchemy': [0, 0]},
                'eq3': {'eid': 'E_3001_3', 'lv': 1, 'alchemy': [0, 0]},
                'eq4': {'eid': 'E_1503_3', 'lv': 1, 'alchemy': [0, 0]},
                'eq5': {'eid': 'E_1502_3', 'lv': 1, 'alchemy': [0, 0]},
                'eq6': {'eid': 'E_1504_3', 'lv': 1, 'alchemy': [0, 0]},
                'book': {'eid': 'E_6001_2', 'lv': 1, 'slv': 1},
            }
            profile['squad_equips'][0] = [[] for _ in range(6)]
            profile['vip_lv'] = 0
            return profile, {}
        self.store.atomic_update(self.uid, seed)

    def call(self, method, action, **params):
        return self.roster.dispatch(self.uid, method, {'actionID': action, **params})

    def fault(self, code, method, action, **params):
        before = self.store.profile_raw(self.uid)
        with self.assertRaises(GameplayFault) as caught:
            self.call(method, action, **params)
        self.assertEqual(caught.exception.code, code)
        self.assertEqual(self.store.profile_raw(self.uid), before)

    def patch(self, fn):
        def change(profile):
            fn(profile)
            return profile, {}
        self.store.atomic_update(self.uid, change)

    def test_decompose_adds_stardust_to_sale_refund_and_replays(self):
        def seed(profile):
            profile['my_equips']['eq1']['alchemy'] = [1, 0]
            profile['my_equips']['eq2']['alchemy'] = [2, 0]
        self.patch(seed)

        before = self.store.profile_raw(self.uid)
        first_gold, first_mark, first_dust = self.roster._equip_sell_rewards(before['my_equips']['eq1'])
        second_gold, second_mark, second_dust = self.roster._equip_sell_rewards(before['my_equips']['eq2'])
        result = self.call('user.equip_decompose', 'dec-1', eqids=['eq1', 'eq2'])
        self.assertEqual(result['stardust_gain'], 80)
        self.assertEqual(self.call('user.equip_decompose', 'dec-1', eqids=['eq1', 'eq2']), result)
        after = self.store.profile_raw(self.uid)
        self.assertNotIn('eq1', after['my_equips'])
        self.assertNotIn('eq2', after['my_equips'])
        self.assertEqual(after['attrs']['stardust'], 80)
        self.assertEqual(after['gold'], before['gold'] + first_gold + second_gold)
        self.assertEqual(after['mark'], before['mark'] + first_mark + second_mark)
        starting_dust = before['attrs'].get('dust', [0, 0, 0, 0])
        expected_dust = [a + b + c for a, b, c in zip(starting_dust, first_dust, second_dust)]
        self.assertEqual(after['attrs']['dust'], expected_dust)

    def test_decompose_rejects_protected_items_atomically(self):
        self.patch(lambda p: p['squad_equips'][0].__setitem__(0, ['eq0']))
        self.fault('EquipmentInUse', 'user.equip_decompose', 'worn', eqids=['eq1', 'eq0'])
        self.patch(lambda p: p['my_equips']['eq1'].__setitem__('lock', 1))
        self.fault('EquipmentLocked', 'user.equip_decompose', 'locked', eqids=['eq2', 'eq1'])
        self.patch(lambda p: p['attrs'].__setitem__('equip_wash', {'eqid': 'eq2', 'rolled': {}}))
        self.fault('PendingOperation', 'user.equip_decompose', 'pending', eqids=['eq2'])
        self.fault('IncompatibleEquipment', 'user.equip_decompose', 'book', eqids=['book'])
        self.fault('InvalidSelection', 'user.equip_decompose', 'dup', eqids=['eq3', 'eq3'])

    def test_stardust_alchemy_spends_five_copies_and_keeps_inventory(self):
        cost = 5 * 16
        self.patch(lambda p: p['attrs'].__setitem__('stardust', cost - 1))
        self.fault('InsufficientStardust', 'user.equip_alchemy', 'poor', eqids=['eq0'], stardust=1)
        self.patch(lambda p: p['attrs'].__setitem__('stardust', cost + 7))
        before = self.store.profile_raw(self.uid)
        result = self.call('user.equip_alchemy', 'rich', eqids=['eq0'], stardust=1)
        self.assertEqual(self.call('user.equip_alchemy', 'rich', eqids=['eq0'], stardust=1), result)
        after = self.store.profile_raw(self.uid)
        self.assertEqual(after['my_equips']['eq0']['alchemy'], [1, 0])
        self.assertEqual(after['attrs']['stardust'], 7)
        self.assertEqual(set(after['my_equips']), set(before['my_equips']))
        self.assertEqual((after['gold'], after['mark']), (before['gold'], before['mark']))
        self.fault('InvalidSelection', 'user.equip_alchemy', 'two', eqids=['eq0', 'eq1'], stardust=1)
        self.fault('IncompatibleEquipment', 'user.equip_alchemy', 'book-alc', eqids=['book'], stardust=1)

    def test_native_orange_discount_ends_when_the_item_reaches_red(self):
        def seed(profile):
            profile['attrs']['stardust'] = 50000
            profile['my_equips'].update({
                'native': {'eid': 'E_1001_6', 'lv': 1, 'alchemy': [2, 0]},
                'promoted': {'eid': 'E_1001_5', 'lv': 1, 'alchemy': [2, 1]},
            })
        self.patch(seed)

        for eqid, orange_fee, red_alchemy in (
            ('native', 2560, [0, 1]), ('promoted', 5120, [0, 2]),
        ):
            orange = self.call('user.equip_alchemy', f'{eqid}-orange', eqids=[eqid], stardust=1)
            self.assertEqual(orange['stardust_cost'], orange_fee)
            self.assertEqual(orange['my_equips'][eqid]['alchemy'], red_alchemy)
            red = self.call('user.equip_alchemy', f'{eqid}-red', eqids=[eqid], stardust=1)
            self.assertEqual(red['stardust_cost'], 20480)
        self.assertEqual(self.store.profile_raw(self.uid)['attrs']['stardust'], 1360)

    def test_stardust_alchemy_keeps_vip_bonus_and_star_cap(self):
        self.patch(lambda p: (p.__setitem__('vip_lv', 15), p['attrs'].__setitem__('stardust', 10 ** 9)))
        self.roster.rng = FixedRandom(0.0)
        result = self.call('user.equip_alchemy', 'vip', eqids=['eq0'], stardust=1)
        self.assertEqual(result['alchemy_bonus_step'], 1)
        self.assertEqual(self.store.profile_raw(self.uid)['my_equips']['eq0']['alchemy'], [2, 0])
        max_star = min(8, int(self.simple['equip_alchemy']['star_lv']))
        self.patch(lambda p: p['my_equips']['eq0'].__setitem__('alchemy', [0, max_star - 3]))
        self.fault('MaxGrowth', 'user.equip_alchemy', 'capped', eqids=['eq0'], stardust=1)

    def test_ordinary_alchemy_is_unchanged(self):
        self.roster.rng = FixedRandom(0.99)
        result = self.call('user.equip_alchemy', 'normal', eqids=['eq0', 'eq1'])
        after = self.store.profile_raw(self.uid)
        self.assertEqual(result['alchemy_bonus_step'], 0)
        self.assertEqual(after['my_equips']['eq0']['alchemy'], [1, 0])
        self.assertNotIn('eq1', after['my_equips'])
        self.assertNotIn('stardust', after['attrs'])

    def test_inheritance_adds_displayed_affixes_up_to_three_times(self):
        profile = self.store.profile_raw(self.uid)
        equipment = self.config['cfg']['equip']
        target_mark = self.roster._equip_sell_rewards(profile['my_equips']['eq0'])[1]
        expected = {key: 0 for key in ('hit', 'flee', 'crit', 'tough')}
        potential_per_material = int(self.simple['equip_config'][3]) * 3
        for count, mat in enumerate(('eq2', 'eq4', 'eq5'), start=1):
            action = f'inh-{count}'
            item = self.store.profile_raw(self.uid)['my_equips'][mat]
            gained = template_wash_stats(item, equipment[item['eid']], self.simple)
            refund = self.roster._equip_sell_rewards(item)
            before = self.store.profile_raw(self.uid)
            result = self.call('user.equip_inherit', action, eqids=['eq0', mat])
            self.assertEqual(self.call('user.equip_inherit', action, eqids=['eq0', mat]), result)
            after = self.store.profile_raw(self.uid)
            for key in expected:
                expected[key] += gained[key]
            self.assertEqual(after['my_equips']['eq0']['inherit_4attrs'], expected)
            self.assertEqual(result['wash_potential_gain'], potential_per_material)
            self.assertEqual(after['my_equips']['eq0']['inherit_wash_potential'],
                             potential_per_material * count)
            self.assertNotIn(mat, after['my_equips'])
            self.assertEqual(after['gold'], before['gold'] + refund[0])
            self.assertEqual(after['mark'], before['mark'] + refund[1])
            self.assertEqual(after['attrs'].get('stardust', 0), before['attrs'].get('stardust', 0))
        self.assertEqual(self.store.profile_raw(self.uid)['my_equips']['eq0']['inherit_count'], 3)
        self.assertTrue(all(expected.values()))
        self.fault('MaxGrowth', 'user.equip_inherit', 'inh-4', eqids=['eq0', 'eq6'])
        target = self.store.profile_raw(self.uid)['my_equips']['eq0']
        # Inherited points never become sale marks, so they cannot be farmed.
        self.assertEqual(self.roster._equip_sell_rewards(target)[1], target_mark)
        own = template_wash_stats(target, equipment['E_1001_3'], self.simple)
        self.assertEqual(wash_stats(target, equipment['E_1001_3'], self.simple),
                         {key: own[key] + expected[key] for key in expected})

    def test_inherited_wash_potential_is_spent_only_when_wash_is_saved(self):
        point_rate = int(self.simple['equip_config'][3])
        target_cap = point_rate * 3
        material_cap = point_rate * 4 * 2
        definition = self.config['cfg']['equip']['E_1001_3']

        def seed(profile):
            profile['coin'] = 100000
            target = profile['my_equips']['eq0']
            material = profile['my_equips']['eq1']
            target_point = instance_affixes(target, definition)[0]
            material_point = instance_affixes(material, definition)[0]
            target['new_4attrs'] = {target_point: target_cap}
            material.update(lv=2, alchemy=[0, 1], new_4attrs={material_point: material_cap - 7})
        self.patch(seed)

        received = self.call('user.equip_inherit', 'with-potential', eqids=['eq0', 'eq1'])
        self.assertEqual(received['wash_potential_gain'], 7)
        target = received['my_equips']['eq0']
        self.assertEqual(target['inherit_wash_potential'], 7)
        self.assertEqual(sum(target['new_4attrs'].values()), target_cap)

        _, proposed = self.call('user.equip_wash', 'potential-preview', eqid='eq0', ttype='coin')
        self.assertEqual(sum(proposed.values()), 7)
        self.call('user.equip_wash_cancel', 'potential-cancel')
        after_cancel = self.store.profile_raw(self.uid)['my_equips']['eq0']
        self.assertEqual(after_cancel['new_4attrs'], target['new_4attrs'])
        self.assertEqual(after_cancel['inherit_wash_potential'], 7)

        _, proposed = self.call('user.equip_wash', 'potential-reroll', eqid='eq0', ttype='coin')
        self.assertEqual(sum(proposed.values()), 7)
        self.store.login('stardust-test')
        saved = self.call('user.equip_wash_save', 'potential-save')
        self.assertEqual(sum(saved['new_4attrs'].values()), target_cap + 7)
        self.assertEqual(saved['inherit_wash_potential'], 7)
        self.store.login('stardust-test')
        restored = self.store.profile_raw(self.uid)['my_equips']['eq0']
        self.assertEqual(restored['new_4attrs'], saved['new_4attrs'])
        before_stats = wash_stats(target, definition, self.simple)
        after_stats = wash_stats(restored, definition, self.simple)
        self.assertEqual(sum(after_stats.values()) - sum(before_stats.values()), 7)
        _, exhausted = self.call('user.equip_wash', 'potential-exhausted', eqid='eq0', ttype='coin')
        self.assertEqual(sum(exhausted.values()), 0)

    def test_inheritance_does_not_chain_material_inheritance(self):
        self.call('user.equip_inherit', 'chain-1', eqids=['eq1', 'eq2'])
        mat = self.store.profile_raw(self.uid)['my_equips']['eq1']
        own = template_wash_stats(mat, self.config['cfg']['equip']['E_1001_3'], self.simple)
        potential = int(self.simple['equip_config'][3]) * 3
        self.assertEqual(mat['inherit_wash_potential'], potential)
        target = self.call('user.equip_inherit', 'chain-2', eqids=['eq0', 'eq1'])['my_equips']['eq0']
        self.assertEqual(target['inherit_4attrs'], own)
        self.assertEqual(target['inherit_wash_potential'], potential)

    def test_inheritance_rejects_other_slots_and_protected_material(self):
        self.fault('IncompatibleEquipment', 'user.equip_inherit', 'slot', eqids=['eq0', 'eq3'])
        self.fault('IncompatibleEquipment', 'user.equip_inherit', 'book-inh', eqids=['eq0', 'book'])
        self.patch(lambda p: p['my_equips']['eq2'].__setitem__('lock', 1))
        self.fault('EquipmentLocked', 'user.equip_inherit', 'locked-mat', eqids=['eq0', 'eq2'])
        self.patch(lambda p: p['squad_equips'][0].__setitem__(0, ['eq4']))
        self.fault('EquipmentInUse', 'user.equip_inherit', 'worn-mat', eqids=['eq0', 'eq4'])
        # A worn target may receive affixes.
        self.patch(lambda p: p['squad_equips'][0].__setitem__(0, ['eq0']))
        self.call('user.equip_inherit', 'worn-target', eqids=['eq0', 'eq5'])

    def test_inherited_affixes_reach_battle_snapshot(self):
        profile = self.store.profile_raw(self.uid)
        hero_id = profile['team'][0][0]
        profile['squad_equips'][0] = [['eq0']] + [[] for _ in range(5)]
        before = self.roster.battle_attributes(profile, hero_id)
        profile['my_equips']['eq0']['inherit_4attrs'] = {'hit': 0, 'flee': 11, 'crit': 0, 'tough': 7}
        after = self.roster.battle_attributes(profile, hero_id)
        self.assertEqual(after['flee'] - before['flee'], 11)
        self.assertEqual(after['tough'] - before['tough'], 7)
        self.assertEqual(after['hit'], before['hit'])


if __name__ == '__main__':
    unittest.main()
