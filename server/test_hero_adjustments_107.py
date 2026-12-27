"""Regressions for resolved hero, bond and equipment behavior in battle."""
from unittest import TestCase
from unittest.mock import patch

from bonds_104 import active_bonds, skill_ids
from equipment_bonds_104 import apply_equipment_stats, equipped_bonds, skill_id
from hero_adjustments_107 import variants
from native_skill_snapshot import _native_skill_snapshot
import test_six_star_balance_105 as fixtures


class HeroAdjustmentTests(TestCase):
    @classmethod
    def setUpClass(cls):
        fixtures.SixStarBalanceTests.setUpClass()
        cls.fixture = fixtures.SixStarBalanceTests()
        cls.cfg = cls.fixture.cfg

    def test_dark_hunt_keeps_both_talon_skills_and_only_boosts_bounces_with_boots(self):
        aid = 'A_1023_6'
        simple = self.cfg['system_simple']
        bond = next(item for item in simple['bonds_104'] if item['id'] == 'b009')
        roster = [family + '_6' for family in bond['families']]
        resolved = skill_ids(self.cfg, aid, active_bonds(self.cfg, aid, roster))
        base, captain = self.cfg['avatar'][aid]['pl'][10:12]
        self.assertEqual(resolved.get('skill', base), base)
        self.assertEqual(resolved.get('leader_skill', captain), captain)
        self.assertEqual(bond['benefits']['A_1023'], {'stats': {'ap': .52}})
        gear = simple['equipment_bonds_104'][aid]
        equipped = skill_id(self.cfg, aid, captain, gear)
        self.assertNotEqual(equipped, captain)
        battle, owner, foes = self.fixture.arena(1023, [(0,1300,100000),(0,1050,100000),(0,800,100000)])
        owner['leader_skill'] = _native_skill_snapshot(self.cfg, equipped, 1)
        with patch.object(battle, '_native_damage', wraps=battle._native_damage) as hit:
            self.assertTrue(self.fixture.cast(battle, owner, 'leader_skill'))
        self.assertEqual([call.args[1]['pos'] for call in hit.call_args_list], [800,1050,1300])
        ratios = [call.args[2] for call in hit.call_args_list]
        self.assertAlmostEqual(ratios[0], 1.792)
        self.assertGreater(ratios[1], ratios[0])
        self.assertEqual(ratios[1], ratios[2])

    def test_berserker_and_wind_bonds_only_increase_secondary_stats(self):
        simple = self.cfg['system_simple']
        for number, bid, stats in ((1028,'b026',dict(crit=.7)),(1119,'b012',dict(crit=.5,hit=.5))):
            aid = f'A_{number}_6'
            bond = next(row for row in simple['bonds_104'] if row['id'] == bid)
            self.assertEqual(bond['benefits'][aid[:-2]], dict(stats=stats))
            self.assertFalse(skill_ids(self.cfg, aid, [bond]))

    def test_ranged_heroes_cannot_cast_beyond_their_authored_reach(self):
        for hero, slot, reach in ((1022,'skill',1200),(1053,'leader_skill',750),(1811,'skill',1500)):
            battle, owner, foes = self.fixture.arena(hero, [(0,1700-reach-1,100000)])
            owner['_skill_cd']=-1
            self.assertEqual(battle._get_cast_range(owner,owner[slot]),reach)
            self.assertFalse(battle._use_skill_slot(owner,foes,slot,'_skill_cd'))
            foes[0]['pos']+=1
            owner['_skill_cd']=-1
            self.assertTrue(battle._use_skill_slot(owner,foes,slot,'_skill_cd'))

    def test_pulls_and_splash_respect_lane_and_front(self):
        targets = [(0,1000,100000),(0,750,100000),(0,620,100000),(1,1000,100000)]
        battle, owner, foes = self.fixture.arena(1053, targets)
        with patch.object(battle, '_native_damage', wraps=battle._native_damage) as hit:
            self.assertTrue(self.fixture.cast(battle, owner, 'leader_skill'))
        self.assertEqual([(call.args[1]['pos'],call.args[2]) for call in hit.call_args_list], [(1000,3.8),(750,2.6)])
        battle, owner, foes = self.fixture.arena(1135, targets)
        self.assertTrue(self.fixture.cast(battle, owner, 'leader_skill'))
        self.assertEqual(owner['pos'], 1200)
        self.assertEqual(foes[2]['pos'], 1000)
        self.assertEqual(foes[1]['pos'], 750)
        self.assertEqual(foes[3]['hp'], 100000)

    def test_evelynn_heals_actual_damage_and_recasts_after_first_hit_kill(self):
        battle, owner, foes = self.fixture.arena(1033, [(0,1200,1),(0,1150,100000)], allies=[(0,1900,1000)])
        owner['hp'] = 1000
        battle._roll_attack = lambda *args, **kwargs: 1
        self.assertTrue(self.fixture.cast(battle, owner))
        self.assertLessEqual(foes[0]['hp'], 0)
        self.assertLess(foes[1]['hp'], 100000)
        self.assertAlmostEqual(owner['hp']-1000, (100001-foes[1]['hp'])*.72, delta=2)
        self.assertEqual(battle.a[1]['hp'], 1000)

    def test_poison_on_an_ally_triggers_only_once_per_round(self):
        battle, owner, foes = self.fixture.arena(1033, [(0,1300,100000),(1,900,100000)],
                                                allies=[(0,1900,100000),(1,1900,100000)])
        remote, ally = battle.a[2], battle.a[1]
        battle._add_buff(remote, 'poison', 1, 100, source=foes[0])
        self.assertIsNone(battle._buff(owner,'purify'))
        battle._add_buff(ally, 'poison', 1, 100, source=foes[0])
        self.assertIsNotNone(battle._buff(owner,'purify'))
        after = [foe['hp'] for foe in foes]
        self.assertTrue(all(hp<100000 for hp in after))
        battle._injured(ally,100,6,source=foes[0],dot_kind='poison')
        self.assertEqual([foe['hp'] for foe in foes],after)

    def test_panels_and_wearable_affinities(self):
        for n, panel in ((1053,(22500,2150,1480,1420)),(1086,(21500,1880,1420,1450)),
                         (1811,(17500,2329,1120,1060))):
            self.assertEqual(tuple(self.cfg['avatar'][f'A_{n}_6']['pl'][:8:2]),panel)
        expected = {1808: dict(hp=1280, de_ph=1280, de_ma=1280),
                    1809: dict(ap=1280, de_ph=1280, de_ma=1280),
                    1810: dict(hp=1280, flee=1500), 1811: dict(ap=1280, crit=1500)}
        for n in expected:
            rows = self.cfg['system_simple']['equipment_bonds_104'][f'A_{n}_6']
            self.assertEqual(len(rows),2)
            self.assertTrue(all(row['kind']=='stats' for row in rows))
            self.assertNotEqual(rows[0]['equipment'][2], rows[1]['equipment'][2])
            plain = dict.fromkeys(('hp','ap','de_ph','de_ma','hit','crit','tough','flee'),1000)
            panel = plain.copy()
            equipment = [row['equipment'] for row in rows]
            apply_equipment_stats(panel, equipped_bonds(self.cfg, f'A_{n}_6', equipment))
            self.assertEqual(panel, {**plain, **expected[n]})

    def test_new_skin_bonds_activate_with_their_actual_lineup(self):
        expected = {
            'mundo_corporate_107': (1808,1225), 'mundo_zaun_107': (1808,1112,1099),
            'volibear_thunder_107': (1809,1226), 'volibear_freljord_107': (1809,1049,1081),
            'rakan_champion_107': (1810,1805,1806), 'rakan_stage_107': (1810,1207,1228),
        }
        for bid, members in expected.items():
            roster = [f'A_{n}_6' for n in members]
            for aid in roster:
                active = {row['id']:row for row in active_bonds(self.cfg,aid,roster)}
                self.assertIn(bid,active)
                self.assertTrue(active[bid]['benefits'][aid[:-2]]['stats'])
            incomplete = {row['id'] for row in active_bonds(self.cfg,roster[0],roster[:-1])}
            self.assertNotIn(bid,incomplete)

    def test_white_snake_captain_replaces_its_previous_lane_summon(self):
        battle, owner, foes = self.fixture.arena(1227, [(0,1300,100000),(1,1300,100000)])
        self.assertTrue(self.fixture.cast(battle, owner))
        def live_snakes():
            return [u for u in battle.a if u['aid']=='A_2904007_6' and u['hp']>0]
        original, = live_snakes()
        owner['line'] = 1
        self.assertTrue(self.fixture.cast(battle, owner, 'leader_skill'))
        replacement, = live_snakes()
        self.assertEqual(original['hp'], 0)
        self.assertEqual(replacement['line'], 1)
        self.assertTrue(self.fixture.cast(battle, owner, 'leader_skill'))
        self.assertIs(live_snakes()[0], replacement)
        self.assertTrue(self.fixture.cast(battle, owner))
        final, = live_snakes()
        self.assertIsNot(final, replacement)

    def test_steel_wave_crosses_living_enemies_from_the_front_on_either_side(self):
        for side in (1, 2):
            with self.subTest(side=side):
                battle, owner, foes = self.fixture.arena(1310, [
                    (0, 700, 100000), (0, 1300, 100000), (0, 850, 100000),
                    (0, 1100, 100000), (0, 1400, 0), (1, 1350, 100000)])
                if side == 2:
                    battle.a, battle.b = battle.b, battle.a
                    for unit in [owner, *foes]:
                        unit['isme'] = not unit['isme']
                        unit['pos'] = 3000 - unit['pos']
                battle._add_buff(foes[0], 'taunt', 2)
                with patch.object(battle, '_native_damage', wraps=battle._native_damage) as hit:
                    self.assertTrue(self.fixture.cast(battle, owner))
                hits = [(id(call.args[1]), *call.args[2:4]) for call in hit.call_args_list]
                wave = [(id(foes[j]), m, 1) for j, m in ((1, 1), (3, 1.5), (2, 2), (0, 2.5))]
                self.assertEqual(hits, wave * 3)

    def test_steel_wave_recounts_after_front_dies_and_keeps_equipment_scaling(self):
        aid = 'A_1310_6'
        sid = self.cfg['avatar'][aid]['pl'][10]
        self.assertEqual(sid, self.cfg['avatar']['A_1310_5']['pl'][10])
        for sk in variants(self.cfg['system_simple'], aid, 'skill', sid):
            with self.subTest(skill=sk):
                battle, owner, foes = self.fixture.arena(1310, [(0, 1300, 1), (0, 500, 100000)])
                owner['skill'] = _native_skill_snapshot(self.cfg, sk, 10)
                coeff = [a[1] for a in owner['skill']['skills'][:3]]
                if sk == sid:
                    self.assertEqual(coeff, [1, 1, 1])
                self.assertEqual([a[1] * 2 for a in _native_skill_snapshot(self.cfg, sk, 1)['skills'][:3]], coeff)
                with patch.object(battle, '_native_damage', wraps=battle._native_damage) as hit:
                    self.assertTrue(self.fixture.cast(battle, owner))
                self.assertLessEqual(foes[0]['hp'], 0)
                self.assertEqual([x.args[2] for x in hit.call_args_list if x.args[1] is foes[1]],
                                 [coeff[0] * 1.5, coeff[1], coeff[2]])

    def test_steel_wave_relic_copies_keep_rank_and_piercing(self):
        from abyss_relics import A_TYPES, main_text, variant_id
        aid = 'A_1310_6'
        sid = self.cfg['avatar'][aid]['pl'][10]
        skills = self.cfg['skill']
        for base in variants(self.cfg['system_simple'], aid, 'skill', sid):
            for kind in A_TYPES:
                for ancient in (True, False):
                    sk = variant_id(base, kind, ancient)
                    with self.subTest(skill=sk):
                        relic = skills[sk]
                        self.assertEqual(relic['steelWavePierce107'], .5)
                        self.assertEqual(relic['rankGrowth104'], skills[base]['rankGrowth104'])
                        self.assertEqual(relic['info'], skills[base]['info'] + '\n' + main_text(relic['abyss_relic_A']))
                        self.assertEqual(_native_skill_snapshot(self.cfg, sk, 10)['skills'],
                                         _native_skill_snapshot(self.cfg, base, 10)['skills'])

    def test_iron_mushroom_inherits_140_percent_of_the_panel_for_four_turns(self):
        battle, owner, foes = self.fixture.arena(1310, [(0,1300,100000),(0,1050,50000),(1,1380,100)])
        self.assertEqual(owner['skillB']['skills'][0][0], 'purify')
        self.assertEqual(owner['skillB']['pl'][1], 1)
        self.assertEqual(owner['leader_skill']['pl'][:2], [0, 3])
        owner['new_4attrs'].update(hit=1000, flee=2000, crit=3000, tough=4000)
        panel = battle._summon_panel_snapshot(owner)
        self.assertTrue(self.fixture.cast(battle,owner,'leader_skill'))
        mushroom = battle.state(owner)['iron_mushroom']
        self.assertEqual(mushroom['pos'],owner['pos'])
        for key, value in panel.items():
            actual = mushroom.get(key, mushroom['new_4attrs'].get(key))
            self.assertEqual(actual, int(value * 1.4), key)
        self.assertEqual(battle._buff(mushroom, 'summon').round, 4)
        for count in (5,5,5,5,0):
            with patch.object(battle,'_native_damage',wraps=battle._native_damage) as hit:
                battle._run_unit_turn(mushroom,{1:battle.a,2:battle.b},1)
                missiles = [call.args for call in hit.call_args_list if call.args[0] is mushroom]
            self.assertEqual(len(missiles), count)
            self.assertTrue(all(args[1] is foes[1] and args[2:4]==(.95,1) for args in missiles))
        self.assertLessEqual(mushroom['hp'],0)

    def test_yasuo_third_cast_stuns_and_stops_at_the_front(self):
        battle, owner, foes = self.fixture.arena(1119, [(0,1250,100000),(0,1050,100000),(0,780,100000)])
        battle._roll_attack = lambda *args, **kwargs: 1
        for _ in range(2):
            self.assertTrue(self.fixture.cast(battle,owner))
            self.assertIsNone(battle._buff(foes[0],'stun'))
        self.assertTrue(self.fixture.cast(battle,owner))
        self.assertEqual(owner['pos'],1450)
        self.assertTrue(all(battle._buff(foe,'stun') for foe in foes[:2]))
        self.assertIsNone(battle._buff(foes[2],'stun'))
