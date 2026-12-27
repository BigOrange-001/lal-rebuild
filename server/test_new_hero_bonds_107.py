"""Tests for Laughing Batman's juggernaut panel and the 10 new hero bonds."""
import copy
import json
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

from battle_engine import base_unit
from bonds_104 import active_bonds, apply_stats, profile_bonds, skill_ids
from champion_camille_battle import execute as camille_execute, trigger_fmvp as camille_trigger_fmvp
from champion_kaisa_battle import apply_beacon as kaisa_apply_beacon, detonate_beacon as kaisa_detonate_beacon
from empyrean_varus_battle import after_damage as varus_after_damage, execute as varus_execute, turn_start as varus_turn_start
from gameplay_roster import GameplayRosterEquipment
from gateway import load_game_config
from laughing_batman_battle import execute as batman_execute, shield_at_turn_start as batman_shield_at_turn_start
from manual_ability_sim import SkillCompleteBattle
from prepared_config import SOURCE, read_prepared
from senna_battle import basic_finished as senna_basic_finished, cast as senna_cast
import test_stat_power_103 as stat_tests

NEW_BOND_IDS = (
    'senna_lucian_107',
    'senna_sentinels_107',
    'batman_gotham_107',
    'batman_heroes_107',
    'varus_darkin_107',
    'varus_prism_107',
    'camille_junglers_107',
    'kaisa_ig_107',
    'dafeiyu_feast_107',
    'dafeiyu_lulu_107',
)


class NewHeroBondsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = load_game_config(SOURCE)
        cls.cfg = cls.doc['cfg']

    def _profile(self, heroes):
        ids = [aid + '|bond-107' for aid in heroes]
        return {
            'avatars': {iid: {'aid': aid, 'lv': 99, 'slv': 10, 'phase': 0} for iid, aid in zip(ids, heroes)},
            'team': [ids + [None] * (6 - len(ids))],
            'attrs': {'team_num': 0, 'dn': {}},
            'my_equips': {},
            'as_equips': [[] for _ in range(6)],
        }, ids

    def _battle(self, allies, enemies, *, line=0):
        cfg = copy.deepcopy(self.cfg)
        cfg['combat_rules'] = {}
        return SkillCompleteBattle(allies, enemies, config=cfg, trace_abilities=True)

    def test_prepared_snapshot_loads_and_batman_panel_is_juggernaut(self):
        prepared = read_prepared(SOURCE)
        self.assertIsNotNone(prepared)
        batman = prepared['document']['cfg']['avatar']['A_1225_6']
        pl = batman['pl']
        self.assertAlmostEqual(pl[0], 23323.151976, places=4)
        self.assertAlmostEqual(pl[2], 2033.164359, places=4)
        self.assertAlmostEqual(pl[4], 1459.157564, places=4)
        self.assertAlmostEqual(pl[6], 1397.014318, places=4)
        self.assertEqual(pl[9], 700)
        self.assertTrue(batman['ranged_skill'])

    def test_ten_bonds_and_champion_summit_cover_each_new_hero_twice(self):
        bonds = self.cfg['system_simple']['bonds_104']
        by_id = {b['id']: b for b in bonds}
        for bid in NEW_BOND_IDS:
            self.assertIn(bid, by_id)
        for aid in ('A_1144_6', 'A_1225_6', 'A_1807_6', 'A_1806_6', 'A_1805_6', 'A_1804_6'):
            fam = aid[:-2]
            count = sum(fam in by_id[bid]['families'] for bid in (*NEW_BOND_IDS, 'champion_summit_107'))
            self.assertEqual(count, 2, aid)

        p, ids = self._profile(['A_1144_6', 'A_1136_6', 'A_1223_6', 'A_1139_6'])
        self.assertEqual({b['id'] for b in profile_bonds(self.cfg, p, ids[0])},
                         {'senna_lucian_107', 'senna_sentinels_107'})

        # Verify skill popup notes are appended on affected skills.
        self.assertIn('涤魂双枪激活时', self.cfg['skill']['S_9863501_6']['info'])
        self.assertIn('涤魂双枪激活时', self.cfg['skill']['S_9863503_6']['info'])
        self.assertIn('涤魂双枪激活时', self.cfg['skill'][self.cfg['avatar']['A_1136_6']['pl'][13]]['info'])
        self.assertIn('哥谭狂宴激活时', self.cfg['skill']['S_98612250_6']['info'])
        self.assertIn('哥谭狂宴激活时', self.cfg['skill']['S_98612251_6']['info'])
        self.assertIn('哥谭狂宴激活时', self.cfg['skill'][self.cfg['avatar']['A_1128_6']['pl'][13]]['info'])
        self.assertIn('暗裔裂界激活时', self.cfg['skill']['S_98618070_6']['info'])
        self.assertIn('暗裔裂界激活时', self.cfg['skill']['S_98618073_6']['info'])
        self.assertIn('暗裔裂界激活时', self.cfg['skill'][self.cfg['avatar']['A_1113_6']['pl'][13]]['info'])
        self.assertIn('冠军野王激活时', self.cfg['skill']['S_98618050_6']['info'])
        self.assertIn('深海鲸宴激活时', self.cfg['skill']['S_98618041_6']['info'])
        self.assertIn('深海鲸宴激活时', self.cfg['skill'][self.cfg['avatar']['A_1052_6']['pl'][13]]['info'])
        self.assertIn('深海鲸宴激活时', self.cfg['skill'][self.cfg['avatar']['A_1138_6']['pl'][13]]['info'])

    def test_senna_and_lucian_bond_mechanics(self):
        for bonded in (False, True):
            bonds = ['senna_lucian_107'] if bonded else []
            senna = base_unit(self.cfg, 'A_1144_6', 60, 10, 0, .80, True, 1)
            lucian = base_unit(self.cfg, 'A_1136_6', 60, 10, 0, .85, False, 1)
            tank = base_unit(self.cfg, 'A_1001_6', 60, 10, 0, .82, False, 1)
            foe = base_unit(self.cfg, 'A_1001_6', 60, 10, 0, .30, False, 2)
            for u in (senna, lucian, tank, foe):
                u.update(hp=100000, hp_max=100000, bonds_104=bonds)
            b = self._battle([senna, lucian, tank], [foe])
            s, l, _, f = b.a[0], b.a[1], b.a[2], b.b[0]

            # Opening bond prefers Lucian over closer tank when bonded.
            if bonded:
                self.assertIs(s.get('_senna_partner'), l)
            else:
                self.assertIsNone(s.get('_senna_partner'))

            # Dawn threshold drops from 8 to 6 shots when bonded.
            s['_senna_shots'] = 5
            s['_skill_cd_leader'] = -1
            senna_basic_finished(b, s, f, True, 100)
            self.assertEqual(s['_skill_cd_leader'], 3 if bonded else -1)
            self.assertEqual(s['_senna_shots'], 0 if bonded else 6)

            # Lucian second shot ratio (0.75 -> 1.0) and +1500 crit with same-lane Senna.
            l['new_4attrs'] = {'hit': 100000, 'flee': 0, 'crit': 100, 'tough': 0}
            seen = []
            orig_native = b._native_damage

            def spy_native(att, vic, ratio, kind, *args, **kwargs):
                if att is l and (b._context(l) or {}).get('kind') == 'basic':
                    seen.append((ratio, b._get_crit(l)))
                return orig_native(att, vic, ratio, kind, *args, **kwargs)

            b.state(l)['master_double_shot'] = True
            with patch.object(b, '_native_damage', side_effect=spy_native):
                b._basic_attack(l, f)
            self.assertEqual(seen, [(1, 1600), (1.0, 1600)] if bonded else [(1, 100), (.75, 100)])

    def test_laughing_batman_and_shaco_bond_mechanics(self):
        for bonded in (False, True):
            bonds = ['batman_gotham_107'] if bonded else []
            bat = base_unit(self.cfg, 'A_1225_6', 60, 10, 0, .80, True, 1)
            shaco = base_unit(self.cfg, 'A_1128_6', 60, 10, 0, .85, False, 1)
            foe = base_unit(self.cfg, 'A_1001_6', 60, 10, 0, .20, False, 2)
            for u in (bat, shaco, foe):
                u.update(hp=100000, hp_max=100000, bonds_104=bonds)
            b = self._battle([bat, shaco], [foe])
            bm, sh, f = b.a[0], b.a[1], b.b[0]

            # Grenade heal cut turns: 1 -> 2.
            self.assertTrue(batman_execute(b, bm, 'grenade', bm['skill']['skills'][0]))
            f['_mod_owner_turn'] = 2
            self.assertEqual(b._injured(f, 100, 4, fixed_recovery=True), -20 if bonded else -100)

            # Bat summon inheritance: 50% -> 65%.
            bm.update(ap=1000, hp=10000, hp_max=10000)
            self.assertTrue(batman_execute(b, bm, 'car', bm['leader_skill']['skills'][0]))
            summon = next(u for u in b.a if u['aid'] == 'A_2901225_6')
            self.assertEqual(summon['ap'], 650 if bonded else 500)

            # Shaco curse dagger ratio (1.75 -> 2.1) and 10% shield capped at 2 per round.
            sh['new_4attrs'] = {'hit': 100000, 'flee': 0, 'crit': 0, 'tough': 0}
            with patch.object(b, 'six_followup_hit', return_value=True) as hit_mock:
                for _ in range(3):
                    b.six_batch_curse(f)
            self.assertEqual(hit_mock.call_args.args[2], 2.1 if bonded else 1.75)
            sh_shield = b._buff(sh, 'shield')
            if bonded:
                self.assertIsNotNone(sh_shield)
                self.assertEqual(sh_shield.value, 10000)
                self.assertEqual(b.state(sh)['shaco_bond_shield_count'], 2)
            else:
                self.assertIsNone(sh_shield)

    def test_varus_and_aatrox_bond_mechanics(self):
        for bonded in (False, True):
            bonds = ['varus_darkin_107'] if bonded else []
            varus = base_unit(self.cfg, 'A_1807_6', 60, 10, 0, .80, True, 1)
            aatrox = base_unit(self.cfg, 'A_1113_6', 60, 10, 0, .70, False, 1)
            foe = base_unit(self.cfg, 'A_1001_6', 60, 10, 0, .30, False, 2)
            for u in (varus, aatrox, foe):
                u.update(hp=100000, hp_max=100000, bonds_104=bonds)
            b = self._battle([varus, aatrox], [foe])
            v, aa, f = b.a[0], b.a[1], b.b[0]

            # Pierce purify charges: 1 -> 2.
            self.assertTrue(varus_execute(b, v, 'empyrean_pierce', v['skill']['skills'][0]))
            self.assertEqual(b._purify_layers(v), 2 if bonded else 1)

            # Awake turns: 2 -> 3.
            varus_after_damage(b, v, f, 100, True)
            self.assertEqual(b.state(v)['empyrean_awake'], 3 if bonded else 2)

            # Aatrox blade period: 3 -> 2 stacks.
            b.six_fta_aatrox_stack(aa)
            b.six_fta_aatrox_stack(aa)
            self.assertEqual(bool(b.state(aa).get('aatrox_blade_ready')), bonded)

    def test_camille_junglers_bond_mechanics(self):
        for bonded in (False, True):
            bonds = ['camille_junglers_107'] if bonded else []
            cam = base_unit(self.cfg, 'A_1805_6', 60, 10, 0, .80, True, 1)
            foe = base_unit(self.cfg, 'A_1001_6', 60, 10, 0, .30, False, 2)
            for u in (cam, foe):
                u.update(hp=100000, hp_max=100000, bonds_104=bonds)
            b = self._battle([cam], [foe])
            c = b.a[0]
            self.assertTrue(camille_execute(b, c, 'engage', c['skill']['skills'][0]))
            trophy = next(u for u in b.a if u['aid'] == 'A_2905000_6')
            self.assertEqual(b._buff(trophy, 'summon').round, 6 if bonded else 5)
            self.assertTrue(camille_execute(b, trophy, 'rain', trophy['skill']['skills'][0]))
            strong = b._buff(c, 'strong')
            self.assertEqual(strong.value if strong else 0, .15 if bonded else 0)

    def test_dafeiyu_fizz_tahm_bond_mechanics(self):
        for bonded in (False, True):
            bonds = ['dafeiyu_feast_107'] if bonded else []
            fish = base_unit(self.cfg, 'A_1804_6', 60, 10, 0, .80, True, 1)
            fizz = base_unit(self.cfg, 'A_1052_6', 60, 10, 0, .75, False, 1)
            tahm = base_unit(self.cfg, 'A_1138_6', 60, 10, 0, .70, False, 1)
            foe = base_unit(self.cfg, 'A_1001_6', 60, 10, 0, .30, False, 2)
            for u in (fish, fizz, tahm, foe):
                u.update(hp=100000, hp_max=100000, ap=1000, bonds_104=bonds)
            b = self._battle([fish, fizz, tahm], [foe])
            df, fz, tm, f = b.a[0], b.a[1], b.a[2], b.b[0]

            # Whale summon lifetime: 3 -> 4.
            b._apply_native_skill(df, b.b, 'leader_skill')
            whale = next(u for u in b.a if u['aid'] == 'A_2906001_6')
            self.assertEqual(b._buff(whale, 'summon').round, 4 if bonded else 3)

            # Fizz trident bleed ratio: 0.60 -> 0.80.
            b.ranged_fizz_wound(fz, f)
            bleed = next(iter(f['_manual_dots'].values()))
            self.assertEqual(bleed['apTick'], 800 if bonded else 600)

            # Tahm grey HP heal ratio: 0.50 -> 0.65.
            tm['hp'] = 90000
            b.state(tm)['six_tahm_grey'] = 1000
            b.six_followup_turn(tm)
            self.assertEqual(tm['hp'], 90650 if bonded else 90500)

    def test_focused_stat_bonds_only_change_the_intended_panel_stat(self):
        by_id = {b['id']: b for b in self.cfg['system_simple']['bonds_104']}
        self.assertNotIn('mechanism', by_id['b096'])
        cases = [('b021', 1006, 'ap', 140), ('b075', 1215, 'ap', 140),
                 ('b096', 1201, 'hp', 140), ('b096', 1211, 'ap', 140),
                 ('b104', 1131, 'ap', 152), ('b107', 1216, 'ap', 152),
                 ('b132', 1140, 'ap', 128)]
        for key, number, stat, expected in cases:
            aid = f'A_{number}_6'
            with self.subTest(bond=key, hero=aid):
                team = [f'{family}_6' for family in by_id[key]['families']]
                self.assertFalse(active_bonds(self.cfg, aid, [aid]))
                bonds = active_bonds(self.cfg, aid, team)
                self.assertEqual([b['id'] for b in bonds], [key])
                self.assertFalse(skill_ids(self.cfg, aid, bonds))
                stats = dict(hp=100, ap=100, de_ph=100, de_ma=100)
                wanted = {**stats, stat: expected}
                apply_stats(stats, aid, bonds)
                self.assertEqual(stats, wanted)
        # Pursuit and Night Watch stack on the panel without replacing either skill.
        combined = [by_id['b088'], by_id['b096']]
        self.assertFalse(skill_ids(self.cfg, 'A_1211_6', combined))
        panel = dict(ap=100, hit=10000)
        apply_stats(panel, 'A_1211_6', combined)
        self.assertEqual(panel, dict(ap=140, hit=17000))

    def test_defense_pair_costs_one_stat_slot(self):
        for bond in self.cfg['system_simple']['bonds_104']:
            if not (bond['id'].startswith('b') and bond['id'][1:].isdigit()):
                continue
            for family, benefit in bond['benefits'].items():
                stats = benefit.get('stats', {})
                if not {'de_ph', 'de_ma'} <= stats.keys():
                    continue
                with self.subTest(bond=bond['id'], hero=family):
                    budget = {2: .28, 3: .40, 4: .52, 5: .64}[len(bond['families'])]
                    share = budget / (len(stats) - 1)
                    self.assertEqual(stats, dict.fromkeys(stats, share))

    def test_stat_bonds_match_server_and_native_harness(self):
        harness = stat_tests.StatPower103Tests()
        stat_tests.StatPower103Tests.setUpClass()
        roster = GameplayRosterEquipment(None, self.doc)

        cases = [
            (['A_1144_6', 'A_1223_6', 'A_1139_6'],
             {'A_1144_6': {'ap': 1.4},
              'A_1223_6': {'hit': 1.7},
              'A_1139_6': {'hp_max': 1.2, 'de_ph': 1.2, 'de_ma': 1.2}},
             ('senna_sentinels_107',)),
            (['A_1225_6', 'A_1128_6', 'A_1129_6'],
             {'A_1129_6': {'ap': 1.2, 'hp_max': 1.2}},
             ('batman_gotham_107',)),
            (['A_1225_6', 'A_1309_6', 'A_1311_6'],
             {'A_1225_6': {'hp_max': 1.2, 'de_ph': 1.2, 'de_ma': 1.2},
              'A_1309_6': {'hit': 1.7},
              'A_1311_6': {'ap': 1.4}},
             ('batman_heroes_107',)),
            (['A_1807_6', 'A_1113_6', 'A_1133_6'],
             {'A_1133_6': {'ap': 1.2, 'hp_max': 1.2}},
             ('varus_darkin_107',)),
            (['A_1807_6', 'A_1140_6'],
             {'A_1807_6': {'ap': 1.14, 'hp_max': 1.14},
              'A_1140_6': {'ap': 1.28}},
             ('varus_prism_107',)),
            (['A_1805_6', 'A_1215_6'],
             {'A_1215_6': {'ap': 1.14, 'hp_max': 1.14}},
             ('camille_junglers_107',)),
            (['A_1806_6', 'A_1024_6', 'A_1127_6'],
             {'A_1806_6': {'ap': 1.2, 'hp_max': 1.2},
              'A_1024_6': {'ap': 1.2, 'hp_max': 1.2},
              'A_1127_6': {'flee': 1.7}},
             ('kaisa_ig_107',)),
            (['A_1804_6', 'A_1045_6'],
             {'A_1804_6': {'hp_max': 1.14, 'de_ph': 1.14, 'de_ma': 1.14},
              'A_1045_6': {'hp_max': 1.14, 'de_ph': 1.14, 'de_ma': 1.14}},
             ('dafeiyu_lulu_107',)),
        ]

        neutral_doc = copy.deepcopy(self.doc)
        neutral_doc['cfg']['system_simple']['bonds_104'] = [
            b for b in neutral_doc['cfg']['system_simple']['bonds_104'] if b['id'] not in NEW_BOND_IDS
        ]
        neutral_roster = GameplayRosterEquipment(None, neutral_doc)

        for heroes, expected_rates, _ in cases:
            with self.subTest(heroes=heroes):
                profile, ids = self._profile(heroes)
                harness.compare(profile)
                for aid, iid in zip(heroes, ids):
                    actual = roster.battle_attributes(profile, iid)
                    with patch('battle_forms.apply_panel'):
                        base = neutral_roster.battle_attributes(profile, iid)
                    for stat, rate in expected_rates.get(aid, {}).items():
                        self.assertEqual(actual[stat], int(int(round(base[stat] * rate, 5)) * (1.1 if aid in self.cfg['avatar'] and self.cfg['avatar'][aid].get('battleForms') else 1)))

    def test_new_hero_equipment_bonds_notes_and_slots(self):
        eq_bonds = self.cfg['system_simple']['equipment_bonds_104']
        for aid in ('A_1144_6', 'A_1225_6', 'A_1807_6', 'A_1805_6', 'A_1806_6', 'A_1804_6'):
            rows = eq_bonds[aid]
            self.assertEqual(len(rows), 2, aid)
            self.assertEqual(len({self.cfg['equip'][r['equipment']]['slot'] for r in rows}), 2, aid)

        self.assertIn('穿戴圣光双枪时', self.cfg['skill']['S_9863500_6']['info'])
        self.assertIn('穿戴小丑面具时', self.cfg['skill']['S_98612253_6']['info'])
        self.assertIn('暗裔裂界激活时', self.cfg['skill']['S_98618070_6']['info'])
        self.assertIn('穿戴虚空吊坠时', self.cfg['skill']['S_98618070_6']['info'])
        self.assertIn('穿戴王者战衣时', self.cfg['skill']['S_98618053_6']['info'])
        self.assertIn('登峰造极境激活时', self.cfg['skill']['S_98618063_6']['info'])
        self.assertIn('穿戴影刃战靴时', self.cfg['skill']['S_98618063_6']['info'])

    def test_batman_shield_at_opening_and_refresh(self):
        for equipped in (False, True):
            bat = base_unit(self.cfg, 'A_1225_6', 60, 10, 0, .80, True, 1)
            foe = base_unit(self.cfg, 'A_1001_6', 60, 10, 0, .30, False, 2)
            bat.update(hp=10000, hp_max=10000, equipment_bonds_104=['E_4021_6'] if equipped else [])
            b = self._battle([bat], [foe])
            self.assertEqual(b._buff_value(b.a[0], 'shield'), 3000 if equipped else 2500)
            batman_shield_at_turn_start(b, b.a[0])
            self.assertEqual(b._buff_value(b.a[0], 'shield'), 3000 if equipped else 2500)

    def test_new_hero_equipment_mechanic_bonds(self):
        # 1. Senna E_1020_6: +15% beam heal and damage.
        for equipped in (False, True):
            senna = base_unit(self.cfg, 'A_1144_6', 60, 1, 0, .80, True, 1)
            foe = base_unit(self.cfg, 'A_1001_6', 60, 10, 0, .30, False, 2)
            senna.update(hp=50000, hp_max=100000, ap=1000, equipment_bonds_104=['E_1020_6'] if equipped else [])
            foe.update(hp=100000, hp_max=100000, de_ph=0, de_ma=0)
            b = self._battle([senna], [foe])
            s, f = b.a[0], b.b[0]
            s['new_4attrs'] = {'hit': 100000, 'flee': 0, 'crit': 0, 'tough': 0}
            f['new_4attrs'] = {'hit': 0, 'flee': 0, 'crit': 0, 'tough': 0}
            b._config['combat_rules'] = {}
            with patch.object(b, 'hit') as hit_mock:
                self.assertTrue(senna_cast(b, s, 'senna_beam', s['skill']['skills'][0]))
            self.assertAlmostEqual(hit_mock.call_args.args[2], 2 * (1.15 if equipped else 1.0))
            self.assertEqual(s['hp'] - 50000, int(1000 * .9 * (1.15 if equipped else 1.0)))

        # 3. Empyrean Varus E_4024_6: 15% vs 12% missing-HP mark detonation.
        for equipped in (False, True):
            varus = base_unit(self.cfg, 'A_1807_6', 60, 10, 0, .80, True, 1)
            foe = base_unit(self.cfg, 'A_1001_6', 60, 10, 0, .30, False, 2)
            varus.update(hp=100000, hp_max=100000, ap=100, equipment_bonds_104=['E_4024_6'] if equipped else [])
            foe.update(hp=90000, hp_max=100000, de_ph=0, de_ma=0)
            b = self._battle([varus], [foe])
            v, f = b.a[0], b.b[0]
            b.state(f)['empyrean_marks'] = [v, v]
            b.state(v)['empyrean_channel'] = 4.0
            with patch.object(b, '_native_damage', side_effect=lambda *a, **kw: setattr(b, '_ability_last_hit', True) or 0):
                varus_turn_start(b, v)
            self.assertEqual(90000 - f['hp'], 3000 if equipped else 2400)

        # 4. Champion Camille E_3003_6: 65% vs 50% FMVP shield.
        for equipped in (False, True):
            cam = base_unit(self.cfg, 'A_1805_6', 60, 10, 0, .80, True, 1)
            foe = base_unit(self.cfg, 'A_1001_6', 60, 10, 0, .30, False, 2)
            cam.update(hp=4000, hp_max=10000, equipment_bonds_104=['E_3003_6'] if equipped else [])
            b = self._battle([cam], [foe])
            camille_trigger_fmvp(b, b.a[0], 6000)
            self.assertEqual(b._buff_value(b.a[0], 'shield'), 6500 if equipped else 5000)

        # 5. Champion Kai'Sa E_5006_6: 10% HP + 55% AP vs 8% HP + 40% AP beacon heal.
        for equipped in (False, True):
            kaisa = base_unit(self.cfg, 'A_1806_6', 60, 10, 0, .80, True, 1)
            ally = base_unit(self.cfg, 'A_1001_6', 60, 10, 0, .75, False, 1)
            foe = base_unit(self.cfg, 'A_1001_6', 60, 10, 0, .30, False, 2)
            kaisa.update(hp=10000, hp_max=10000, ap=1000, equipment_bonds_104=['E_5006_6'] if equipped else [])
            ally.update(hp=5000, hp_max=10000)
            foe.update(hp=10000, hp_max=10000)
            b = self._battle([kaisa, ally], [foe])
            k, al, f = b.a[0], b.a[1], b.b[0]
            kaisa_apply_beacon(b, k, f)
            kaisa_detonate_beacon(b, k, f)
            self.assertEqual(al['hp'] - 5000, 1550 if equipped else 1200)

    def test_new_hero_equipment_stat_bonds_server_and_native(self):
        harness = stat_tests.StatPower103Tests()
        stat_tests.StatPower103Tests.setUpClass()
        # Isolate equipment as before. Arena power currently omits Batman's
        # passive secondary multiplier, although the in-battle getters use it.
        harness.avatar_methods['laughingBatmanSecondary'] = ('value', 'return value;')
        roster = GameplayRosterEquipment(None, self.doc)

        cases = [
            ('A_1144_6', ['E_1020_6', 'E_5002_6'], {'ap': 1.28}),
            ('A_1225_6', ['E_4021_6', 'E_3007_6'], {'hp_max': 1.28}),
            ('A_1807_6', ['E_4024_6', 'E_1032_6'], {'ap': 1.28}),
            ('A_1805_6', ['E_3003_6', 'E_1061_6'], {'ap': 1.28}),
            ('A_1806_6', ['E_5006_6', 'E_3004_6'], {'hp_max': 1.14, 'ap': 1.14}),
            ('A_1804_6', ['E_4002_6', 'E_5016_6'], {'hp_max': 1.28, 'ap': 1.28}),
        ]

        for aid, eids, expected_rates in cases:
            with self.subTest(aid=aid):
                profile, ids = self._profile([aid])
                for idx, eid in enumerate(eids):
                    key = f'eq{idx}'
                    profile['my_equips'][key] = {'eid': eid, 'lv': 1, 'stat_roll_ppm': 1000000}
                    profile['as_equips'][0].append(key)
                harness.compare(profile)
                neutral_doc = copy.deepcopy(self.doc)
                neutral_doc['cfg']['system_simple']['equipment_bonds_104'][aid] = []
                neutral_roster = GameplayRosterEquipment(None, neutral_doc)
                actual = roster.battle_attributes(profile, ids[0])
                with patch('battle_forms.apply_panel'):
                    base = neutral_roster.battle_attributes(profile, ids[0])
                self.assertEqual(set(actual['equipment_bonds_104']), set(eids))
                for stat, rate in expected_rates.items():
                    self.assertEqual(actual[stat], int(int(round(base[stat] * rate, 5)) * (1.1 if aid in self.cfg['avatar'] and self.cfg['avatar'][aid].get('battleForms') else 1)))

    def test_native_equip_bond_number_extracts_active_mechanics(self):
        definition = stat_tests.methods('137_Avatar.as', {'equipBondNumber104': 'key,fallback=0'})['equipBondNumber104']
        rows = self.cfg['system_simple']['equipment_bonds_104']['A_1806_6']
        script = (
            'const assert=require("assert");const rows=' + json.dumps(rows) + ';'
            'const effect=function(' + definition[0] + '){with(this){' + definition[1] + '}};'
            'const owner={getEquipmentBondRows104:()=>[],effect};'
            'assert.equal(owner.effect("kaisa_beacon_heal_hp",.08),.08);'
            'owner.getEquipmentBondRows104=()=>rows;'
            'assert.equal(owner.effect("kaisa_beacon_heal_hp",.08),.10);'
            'assert.equal(owner.effect("kaisa_beacon_heal_ap",.40),.55);'
        )
        run = subprocess.run(['node'], input=script, text=True, encoding='utf8', capture_output=True)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
