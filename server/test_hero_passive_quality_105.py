from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from battle_engine import base_unit
from gateway import load_game_config


CONFIG = Path(__file__).resolve().parents[1] / 'config/reconstruction/full-config.json'


class HeroPassiveQualityTests(TestCase):
    @classmethod
    def setUpClass(cls):
        with patch('hero_active_quality_106.remove_legacy_passive_slots'), patch('hero_active_quality_106.synchronize_hero_kits'):
            cls.before = load_game_config(CONFIG)['cfg']
        with patch('hero_active_quality_106.synchronize_hero_kits'):
            cls.legacy = load_game_config(CONFIG)['cfg']
        cls.cfg = load_game_config(CONFIG)['cfg']

    def test_new_slots_and_swapped_effects_need_no_hero_allowlist(self):
        from hero_active_quality_106 import bind_skill_effects, load_skill_bindings, remove_legacy_passive_slots
        plan = load_skill_bindings()
        sid = next(key for key, effect in plan['nativeEffects'].items() if effect == 'ashe_frost')
        cards = {aid: {'pl': [None] * 10 + ['another', None, None, sid]}
                 for aid in ('A_1033_5', 'A_1002_6', 'A_1999_2')}
        cfg = {'avatar': cards, 'skill': {key: {'skill': [['damage']]} for key in ('another', sid)},
               'system_simple': {'equipment_skill_variants_104': {}}}
        remove_legacy_passive_slots(cfg, plan['removedPassiveSlots'])
        bind_skill_effects(cfg, plan['nativeEffects'])
        for card in cards.values():
            self.assertEqual(card['pl'][13], sid)
        self.assertEqual(cfg['skill'][sid]['battleEffect106'], 'ashe_frost')
        self.assertNotIn('battleEffect106', cfg['skill']['another'])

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

    def test_all_playable_lower_rarities_share_final_skills_and_keep_passive_unlocks(self):
        from native_skill_snapshot import _native_skill_snapshot
        from bonds_104 import skill_ids
        from hero_active_quality_106 import TRUE_PREFIXES

        simple, book = self.cfg['system_simple'], self.cfg['skill']
        families = {family for bond in simple['bonds_104'] for family in bond['families']}
        checked = 0
        for low, card in self.cfg['avatar'].items():
            family, _, rarity = low.rpartition('_')
            if family not in families or rarity == '6':
                continue
            high = family + '_6'
            checked += 1
            with self.subTest(card=low):
                panel, final = card['pl'], self.cfg['avatar'][high]['pl']
                original = self.legacy['avatar'][low]['pl']
                self.assertEqual(panel[:10], original[:10])
                self.assertEqual(panel[12], original[12])
                self.assertEqual(len(panel), len(original))
                unlocked = len(original) > 13 and bool(original[13])
                if not unlocked:
                    self.assertEqual(panel[13:], original[13:])
                ordinary = (book[final[11]]['name'].startswith(TRUE_PREFIXES)
                            and not book[original[11]]['name'].startswith(TRUE_PREFIXES))
                for slot in (10, 11, 13):
                    if slot == 13 and not unlocked:
                        continue
                    if slot == 11 and ordinary:
                        self.assertEqual(panel[slot], f'S_9894{family[2:]}_5')
                        self.assertEqual(book[panel[slot]]['captainMagnitude106'], .75)
                        self.assertEqual(book[panel[slot]]['name'], book[final[slot]]['name'][2:])
                        self.assertEqual(book[panel[slot]]['pl'], book[final[slot]]['pl'])
                        continue
                    self.assertEqual(panel[slot], final[slot])
                    for rank in range(1, 11):
                        self.assertEqual(*[_native_skill_snapshot(self.cfg, sid, rank)
                                           for sid in (panel[slot], final[slot])])
                for key in simple['bond_skill_variants_104'].get(high, {}):
                    bonds = [{'id': bond} for bond in key.split('|')]
                    a, b = [skill_ids(self.cfg, aid, bonds) for aid in (low, high)]
                    self.assertEqual(a.get('skillB'), b.get('skillB') if unlocked else None)
                    self.assertEqual(a.get('skill'), b.get('skill'))
                    captain = a.get('leader_skill')
                    if captain and book[captain].get('captainMagnitude106'):
                        self.assertEqual(book[captain]['name'], book[b['leader_skill']]['name'][2:])
                    else:
                        self.assertEqual(captain, b.get('leader_skill'))
        self.assertGreaterEqual(checked, 199)

    def test_equipment_and_relic_copies_retain_native_skill_events(self):
        from native_skill_snapshot import _native_skill_snapshot
        from skill_effects import skill_effect

        book, simple = self.cfg['skill'], self.cfg['system_simple']
        sources = [(source, copy) for variants in simple['equipment_skill_variants_104'].values()
                   for source, copies in variants.items() for copy in copies.values()]
        relics = [(row['relic_source_skill'], sid) for sid, row in book.items() if row.get('relic_source_skill')]
        for pairs in (sources, relics):
            checked = 0
            for original, variant in pairs:
                effect = book[original].get('battleEffect106')
                if effect:
                    self.assertEqual(skill_effect(_native_skill_snapshot(self.cfg, variant, 10)), effect, variant)
                    checked += 1
            self.assertGreater(checked, 0)

    def test_passive_follows_equipped_skill_instead_of_card(self):
        from manual_ability_sim import SkillCompleteBattle
        from december_battle_106 import after_damage
        from winter_skin_battle_106 import aura
        donor, receiver, ally = [base_unit(self.cfg, aid, 50, 10)
                                 for aid in ('A_1203_6', 'A_1001_2', 'A_1228_5')]
        battle = SkillCompleteBattle([donor, receiver, ally], [base_unit(self.cfg, 'A_1001_2', 50, team=2)],
                                     config=self.cfg)
        donor, receiver, ally = battle.a
        target = battle.b[0]
        battle._add_buff(target, 'curse', 1)
        donor['skillB'], receiver['skillB'] = ally['skillB'], donor['skillB']
        initial = target['hp_max']
        after_damage(battle, donor, target, 100, 1, None)
        self.assertEqual(target['hp_max'], initial)
        after_damage(battle, receiver, target, 100, 1, None)
        self.assertEqual(target['hp_max'], initial - initial // 20)
        ally['skillB'] = None
        with patch('winter_skin_battle_106.melodies', return_value={'hit': 400}):
            self.assertEqual(aura(battle, receiver, 'hit'), 200)
            donor['skillB'] = None
            self.assertEqual(aura(battle, receiver, 'hit'), 0)

    def test_native_riders_and_channel_follow_the_cast_slot(self):
        from manual_ability_sim import SkillCompleteBattle
        units = [base_unit(self.cfg, aid, 50, 10, leader=True)
                 for aid in ('A_1001_6', 'A_1002_2', 'A_1218_5')]
        b = SkillCompleteBattle(units, [base_unit(self.cfg, 'A_1002_2', 50, team=2)], config=self.cfg)
        garen, ashe, fiddle = b.a
        garen['leader_skill'], ashe['leader_skill'] = ashe['leader_skill'], garen['leader_skill']
        foe = b.b[0]
        foe.update(hp=5000, hp_max=10000)
        for unit, expected in [(garen, 0), (ashe, 900)]:
            with b.context(unit, 'active', skill=unit['leader_skill']) as ctx:
                ctx['six_slot'] = 'leader_skill'
                self.assertEqual(b.promoted_direct(unit, foe, 1, 3, ctx, 0)[1], expected)
        self.assertEqual(b._get_speed(fiddle), 0)
        ashe['skill'], fiddle['skill'] = fiddle['skill'], ashe['skill']
        self.assertEqual(b._get_speed(ashe), 0)
        self.assertGreater(b._get_speed(fiddle), 0)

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
