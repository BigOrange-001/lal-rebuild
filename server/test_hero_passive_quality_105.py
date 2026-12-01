from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from battle_engine import base_unit
from gateway import load_game_config


CONFIG = Path(__file__).resolve().parents[1] / 'config/reconstruction/full-config.json'


class HeroPassiveQualityTests(TestCase):
    @classmethod
    def setUpClass(cls):
        with patch('hero_passive_quality_105.restrict_low_star_passives'), patch('hero_active_quality_106.synchronize_five_star_kits'):
            cls.before = load_game_config(CONFIG)['cfg']
        with patch('hero_active_quality_106.synchronize_five_star_kits'):
            cls.legacy = load_game_config(CONFIG)['cfg']
        cls.cfg = load_game_config(CONFIG)['cfg']

    def test_only_the_requested_low_star_slots_change(self):
        removed = {
            'A_1033_5', 'A_1123_5', 'A_1129_5', 'A_1132_5', 'A_1134_5', 'A_1137_5',
            'A_1139_5', 'A_1202_5', 'A_1208_5', 'A_1217_5', 'A_1221_5', 'A_1222_5',
            'A_1223_5', 'A_1227_5', 'A_1309_5', 'A_1310_5', 'A_1311_5',
        }
        self.assertEqual(self.before['avatar'].keys(), self.cfg['avatar'].keys())
        self.assertEqual(self.before['skill'], self.legacy['skill'])
        for aid, original in self.before['avatar'].items():
            with self.subTest(aid=aid):
                current = self.legacy['avatar'][aid]
                if aid in removed:
                    self.assertTrue(original['pl'][13])
                    panel = original['pl'].copy()
                    panel[13] = None
                    self.assertEqual(current, {**original, 'pl': panel})
                else:
                    self.assertEqual(current, original)

    def test_five_star_active_slots_and_original_passives_across_the_roster(self):
        from panel_balance_106 import ROLES
        from native_skill_snapshot import _native_skill_snapshot
        from bonds_104 import skill_ids

        for number in ROLES:
            five, six = (f'A_{number}_{quality}' for quality in (5, 6))
            if five not in self.cfg['avatar']:
                continue
            with self.subTest(hero=five):
                panel = self.cfg['avatar'][five]['pl']
                original = self.legacy['avatar'][five]['pl']
                self.assertEqual(panel[12:], original[12:])
                self.assertEqual(panel[:10], original[:10])
                for slot, ranks in ((10, range(1, 11)), (11, (1,))):
                    other = self.cfg['avatar'][six]['pl'][slot]
                    for rank in ranks:
                        snapshots = [_native_skill_snapshot(self.cfg, sid, rank) for sid in (panel[slot], other)]
                        for snapshot in snapshots:
                            snapshot.pop('skid')
                            snapshot.pop('equipment_source_skill_104')
                        if slot == 11 and self.cfg['skill'][panel[slot]].get('captainMagnitude106'):
                            self.assertEqual(snapshots[0]['pl'], snapshots[1]['pl'])
                            self.assertEqual(snapshots[0]['actionTargetPolicies'], snapshots[1]['actionTargetPolicies'])
                        else:
                            self.assertEqual(*snapshots)
                keys = self.cfg['system_simple']['bond_skill_variants_104'].get(six, {})
                for key in keys:
                    bonds = [{'id': bond} for bond in key.split('|')]
                    low, high = [skill_ids(self.cfg, aid, bonds) for aid in (five, six)]
                    self.assertEqual(low.get('skillB'), skill_ids(self.legacy, five, bonds).get('skillB'))
                    for field in ('skill', 'leader_skill'):
                        sid = low.get(field)
                        if field == 'leader_skill' and sid and self.cfg['skill'][sid].get('captainMagnitude106'):
                            self.assertEqual(self.cfg['skill'][sid]['name'], self.cfg['skill'][high[field]]['name'][2:])
                        else:
                            self.assertEqual(sid, high.get(field))

    def test_unprefixed_captain_coefficients_and_bond_combinations(self):
        from bonds_104 import skill_ids

        heroes, book = self.cfg['avatar'], self.cfg['skill']
        scaled = set()
        for number in range(1001, 1022):
            low, high = (f'A_{number}_{tier}' for tier in (5, 6))
            pairs = {(heroes[low]['pl'][11], heroes[high]['pl'][11])}
            variants = self.cfg['system_simple']['bond_skill_variants_104'].get(high, {})
            for key in variants:
                bonds = [{'id': b} for b in key.split('|')]
                pair = tuple(skill_ids(self.cfg, aid, bonds).get('leader_skill') for aid in (low, high))
                if all(pair):
                    pairs.add(pair)
            for lid, hid in pairs:
                small, full = book[lid], book[hid]
                if not full['name'].startswith(('真-', '真·')):
                    self.assertEqual(lid, hid)
                    continue
                scaled.add(lid)
                with self.subTest(hero=number, skill=lid):
                    self.assertEqual(small['name'], full['name'][2:])
                    self.assertEqual(small['captainMagnitude106'], .75)
                    self.assertEqual(small['pl'], full['pl'])
                    for a, b in zip(small['skill'], full['skill'], strict=True):
                        changed = {i for i,(x,y) in enumerate(zip(a,b,strict=True)) if x != y}
                        if a[0] == 'locked_sequence' or a[0] == 'locked_sequence_area':
                            expected = range(2, 2+b[1])
                        elif a[0] == 'manual_ability':
                            expected = range(4, len(b))
                        else:
                            expected = {'attrup':(1,), 'damage':(1,), 'true_damage':(1,),
                                        'hp_shield':(1,), 'strong':(1,), 'stun':(1,), 'cure':(1,),
                                        'caster_hp_shield':(1,), 'steel':(1,), 'locked_combo_group':(3,),
                                        'stat_flat':(2,), 'conditional_damage':(1,4), 'kill_buff':(2,),
                                        'summon_turret':(1,), 'weak_percent':(1,3), 'sunder_percent':(1,3),
                                        'stun_by_condition':(1,)}.get(a[0], ())
                        self.assertEqual(changed, {i for i in expected if b[i] != 0})
                        for i in changed:
                            self.assertAlmostEqual(a[i], .75*b[i])
                    if number == 1005:
                        for field in ('manualDamageMultiplier','manualEffectMultiplier'):
                            self.assertAlmostEqual(small[field], full[field]*.75)
                            for a,b in zip(small['rankSettingGrowth104'][field],full['rankSettingGrowth104'][field]):
                                self.assertAlmostEqual(a,b*.75)
        self.assertEqual(scaled, {sid for sid,r in book.items() if r.get('captainMagnitude106')})
        ez = book[heroes['A_1021_5']['pl'][11]]
        self.assertIn('243.75%', ez['info'])
        self.assertIn('162.5%', ez['info'])

    def test_five_star_nami_heals_and_blesses_without_granting_movement_aura(self):
        from manual_ability_sim import SkillCompleteBattle
        owner, low, high = [base_unit(self.cfg, aid, 60, 10, leader=i == 0)
                            for i, aid in enumerate(('A_1131_5', 'A_1001_2', 'A_1001_2'))]
        foe = base_unit(self.cfg, 'A_1001_2', 60, team=2)
        for unit, attack in ((owner, 1000), (low, 500), (high, 2000), (foe, 500)):
            unit.update(ap=attack, hp=50000, hp_max=100000, pos=1500)
        battle = SkillCompleteBattle([owner, low, high], [foe], config=self.cfg)
        owner, low, high = battle.a
        self.assertIsNone(owner['skillB'])
        self.assertTrue(battle._apply_native_skill(owner, battle.b, 'skill'))
        self.assertGreater(high['hp'], 50000)
        self.assertEqual(low['hp'], 50000)
        self.assertEqual(battle.b[0]['hp'], 50000)
        self.assertEqual(battle.state(high)['six_nami_bless']['left'], 3)
        self.assertEqual(battle.six_followup_speed(high), 1)
        battle.rng.get_random = lambda *args: 99
        for remaining in (2, 1, 0):
            with patch.object(battle, '_fixed_true_damage', wraps=battle._fixed_true_damage) as damage:
                battle._basic_attack(high, battle.b[0])
                self.assertEqual(damage.call_count, 1)
            self.assertEqual(battle.state(high)['six_nami_bless']['left'], remaining)
        self.assertTrue(battle._buff(battle.b[0], 'weak'))

    def test_combat_snapshots_use_the_final_passive_slot(self):
        for aid in ('A_1221_5', 'A_1221_6', 'A_1209_4', 'A_1209_5'):
            with self.subTest(aid=aid):
                unit = base_unit(self.cfg, aid, 1, leader=True)
                self.assertIsNotNone(unit['skill'])
                self.assertIsNotNone(unit['leader_skill'])
                if aid == 'A_1221_5':
                    self.assertIsNone(unit['skillB'])
                else:
                    self.assertEqual(unit['skillB']['skid'], self.cfg['avatar'][aid]['pl'][13])
