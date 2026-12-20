from unittest import TestCase
from unittest.mock import patch

from battle_engine import base_unit
from bonds_104 import active_bonds, skill_ids
from equipment_bonds_104 import skill_id
from gateway import load_game_config
from manual_ability_sim import SkillCompleteBattle
from native_skill_snapshot import _native_skill_snapshot
from prepared_config import SOURCE
from six_star_ranged_106 import DESCRIPTIONS, EQUIP_REBINDS, KITS, SECONDARY_KITS


class RangedReworkTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = load_game_config(SOURCE)['cfg']

    def hero(self, number, team, *, leader=False, pos=1500, line=0):
        unit = base_unit(self.cfg, f'A_{number}_6', 60, 10, team=team, leader=leader, line=line)
        unit.update(pos=pos, hp=100_000, hp_max=100_000)
        return unit

    def battle(self, number, team=1, *, slots=None):
        direction = 1 if team == 1 else -1
        owner = self.hero(number, team, leader=True, pos=1500+250*direction)
        owner.update(slots or {})
        ally = self.hero(1008, team, pos=owner['pos']+100*direction)
        enemies = [self.hero(1008, 3-team, pos=1500-i*80*direction) for i in range(3)]
        for enemy in enemies:
            enemy.update(hp=500_000, hp_max=500_000)
        teams = [owner, ally], enemies
        battle = SkillCompleteBattle(*(teams if team == 1 else teams[::-1]), config=self.cfg)
        return battle, (battle.a if team == 1 else battle.b)[0]

    @staticmethod
    def cast(battle, hero, slot='skill'):
        field = '_skill_cd' if slot == 'skill' else '_skill_cd_leader'
        hero[field] = -1
        return battle._use_skill_slot(hero, battle.opponents(hero), slot, field)

    def test_every_slot_executes_in_native_dispatch_for_both_sides(self):
        for number, key, *_ in KITS+SECONDARY_KITS:
            if number == 1097:
                continue  # The promoted skin is covered by test_skin_reworks.
            for team in (1, 2):
                with self.subTest(number=number, team=team):
                    battle, hero = self.battle(number, team)
                    self.assertEqual(battle.ranged_kind(hero), key)
                    with patch.object(battle, '_roll_attack', return_value=1):
                        self.assertTrue(self.cast(battle, hero))
                        self.assertTrue(self.cast(battle, hero, 'leader_skill'))

    def test_design_coefficients_and_timing_are_preserved_at_the_rank_endpoint(self):
        for number, _, _, _, values_n, values_c in KITS+SECONDARY_KITS:
            if number == 1097:
                continue
            avatar = self.cfg['avatar'][f'A_{number}_6']
            for slot, rank, values, data in zip(
                (10, 11), (10, 1), (values_n, values_c), DESCRIPTIONS[number], strict=False,
            ):
                with self.subTest(number=number, slot=slot):
                    skill = _native_skill_snapshot(self.cfg, avatar['pl'][slot], rank)
                    tuned = {(1052,10): (3.2,), (1068,10): (2.8,), (1079,10): (3.5,.75,.12),
                             (1083,10): (3.8,.75), (1083,11): (4,), (1124,10): (1.6,),
                             (1222,10): (2,.16,.85*2/3)}
                    values = tuned.get((number,slot), values)
                    timing = {(1083,11): (0,2), (1124,10): (0,1), (1124,11): (1,2)}
                    self.assertEqual(tuple(skill['pl'][:2]), timing.get((number,slot), data[1:3]))
                    for actual, value in zip(skill['skills'][0][4:], values, strict=True):
                        self.assertAlmostEqual(actual, value)

    def test_twisted_fate_can_pick_a_card_again_next_turn(self):
        battle, owner = self.battle(1096)
        with patch.object(battle, '_roll_attack', return_value=1):
            self.assertTrue(self.cast(battle, owner))
            battle._tick_slot_cd(owner, '_skill_cd')
            self.assertTrue(battle._use_skill_slot(owner, battle.opponents(owner), 'skill', '_skill_cd'))

    def test_super_ezreal_boosts_crystal_ring_without_changing_overdrive_or_ultimate(self):
        battle, owner = self.battle(1222)
        normal = owner['skill']['skills'][0]
        captain = owner['leader_skill']['skills'][0]
        passive = owner['skillB']['skills'][0]
        self.assertAlmostEqual(normal[4], 2.0)
        for actual, previous in zip([normal[6], captain[4], captain[5], passive[4]],
                                    [.85, 2.6, .95, .85], strict=True):
            self.assertAlmostEqual(actual, previous * 2 / 3)
        self.assertAlmostEqual(normal[5], .16)
        battle.state(owner)['master_overdrive'] = True
        with patch.object(battle, 'ranged_hit') as hit:
            target = battle.opponents(owner)[0]
            battle.master_basic(owner, target, True, 'super_ezreal')
            hit.assert_called_once_with(owner, target, passive[4], 3, sure=True)

    def test_all_equipment_variants_rebind_a_live_coefficient(self):
        definitions = self.cfg['system_simple']['equipment_bonds_104']
        for aid, eid, slot, _, index, expected, fields, _ in EQUIP_REBINDS:
            if aid == 'A_1097_6':
                continue
            with self.subTest(hero=aid, item=eid):
                entry = next(row for row in definitions[aid] if row['equipment'] == eid)
                native = self.cfg['avatar'][aid]['pl'][10 if slot == 'normal' else 11]
                augmented = skill_id(self.cfg, aid, native, [entry])
                rank = 10 if slot == 'normal' else 1
                original = _native_skill_snapshot(self.cfg, native, rank)['skills'][index]
                equipped = _native_skill_snapshot(self.cfg, augmented, rank)['skills'][index]
                self.assertEqual(original[:2], ['manual_ability', expected])
                self.assertNotEqual(native, augmented)
                for field in fields:
                    self.assertAlmostEqual(equipped[field], original[field]*(1+entry['strength']))

    def test_retains_passives_with_all_three_replacement_bonds(self):
        bonds = {entry['id']: entry for entry in self.cfg['system_simple']['bonds_104']}
        for number, identifier in ((1071, 'b109'), (1081, 'b102'), (1082, 'b046')):
            bond = bonds[identifier]
            aid = f'A_{number}_6'
            owned = [family+'_6' for family in bond['families']]
            enabled = active_bonds(self.cfg, aid, owned)
            self.assertIn(bond, enabled)
            variants = skill_ids(self.cfg, aid, enabled)
            slots = {}
            base = self.hero(number, 1, leader=True)
            for field in ('skill', 'leader_skill'):
                if field in variants:
                    slots[field] = _native_skill_snapshot(self.cfg, variants[field], 10 if field == 'skill' else 1)
            self.assertTrue(any(base[field]['skills'] != value['skills'] for field, value in slots.items()))
            battle, owner = self.battle(number, slots=slots)
            foe = battle.b[0]
            if number == 1071:
                host = battle.state(owner)['ranged_link']
                with patch.object(battle, '_roll_attack', return_value=1):
                    host['pos'] = foe['pos']+150
                    battle.ranged_cooperate(host, foe)
                self.assertLess(foe['hp'], foe['hp_max'])
            elif number == 1081:
                battle._add_buff(foe, 'stun', 1)
                self.assertEqual(battle.state(owner)['ranged_frost']['stacks'], 1)
            else:
                self.assertEqual(battle.state(owner)['ranged_mushrooms'][0], 1)
                battle.ranged_mushroom(foe)
                self.assertEqual(battle.state(owner)['ranged_mushrooms'][0], 0)

    def test_nidalee_form_switches_range_and_consumes_hunt(self):
        battle, owner = self.battle(1105)
        foe = battle.b[0]
        self.assertEqual(battle._get_raw_attack_range(owner), 650)
        with patch.object(battle, '_roll_attack', return_value=1):
            self.assertTrue(self.cast(battle, owner))
            self.assertTrue(battle.marked(owner, foe, 'ranged_hunt'))
            self.assertEqual(battle._get_raw_attack_range(owner), 350)
            self.assertTrue(self.cast(battle, owner))
        self.assertEqual(battle._get_raw_attack_range(owner), 650)
        self.assertFalse(battle.marked(owner, foe, 'ranged_hunt'))

    def test_anivia_rewinds_once_and_remains_targetable(self):
        battle, owner = self.battle(1081)
        foe = battle.b[0]
        owner['_skill_cd'] = owner['_skill_cd_leader'] = 3
        battle._injured(owner, 2*owner['hp_max'], 2, source=foe)
        self.assertEqual(owner['hp'], int(.60*owner['hp_max']))
        self.assertIn(owner, battle.opponents(foe))
        self.assertEqual((owner['_skill_cd'], owner['_skill_cd_leader']), (-1,-1))
        battle._injured(owner, 2*owner['hp_max'], 2, source=foe)
        self.assertEqual(owner['hp'], 0)

    def test_cassiopeia_blocks_skill_movement_and_spends_cast(self):
        battle, owner = self.battle(1063)
        foe = battle.b[0]
        foe['skill'] = {'skid': 'dash', 'pl': [0, 3, 1500, 0, 0, 1],
                        'skills': [['dash', 500], ['damage', 3, 1]]}
        before = foe['pos'], owner['hp']
        with patch.object(battle, '_roll_attack', return_value=1):
            self.assertTrue(self.cast(battle, owner))
            self.assertTrue(self.cast(battle, foe))
        self.assertEqual((foe['pos'], owner['hp']), before)
        self.assertEqual(foe['_skill_cd'], 3)
        self.assertTrue(battle.ranged_ground(owner, foe))

    def test_blind_stops_basic_but_leaves_active_skills_available(self):
        battle, owner = self.battle(1082)
        foe = battle.b[0]
        with patch.object(battle, '_roll_attack', return_value=1):
            self.assertTrue(self.cast(battle, owner))
        before = owner['hp']
        battle._basic_attack(foe, owner)
        self.assertEqual(owner['hp'], before)
        self.assertEqual(battle.state(owner)['ranged_mushrooms'][0], 0)
        with battle.context(foe, 'active'):
            battle._native_damage(foe, owner, 1, 2, guaranteed=True)
        self.assertLess(owner['hp'], before)


    def test_tristana_fourth_hit_explodes_and_reduces_normal_cooldown(self):
        battle, owner = self.battle(1083)
        primary, neighbor = battle.b[:2]
        mark = ('ranged_firework', owner['_owner_token'])
        with patch.object(battle, '_roll_attack', return_value=0) as roll:
            self.assertTrue(self.cast(battle, owner))
            roll.assert_called_once_with(owner, primary, no_crit=True)
        self.assertNotIn(mark, battle.state(primary))
        self.assertIsNotNone(battle._buff(owner, 'strong'))
        with patch.object(battle, '_roll_attack', return_value=1):
            self.assertTrue(self.cast(battle, owner))
            for _ in range(3):
                battle._basic_attack(owner, primary)
        self.assertLess(neighbor['hp'], neighbor['hp_max'])
        self.assertEqual(owner['_skill_cd'], 0)
        self.assertNotIn(mark, battle.state(primary))

    def test_twitch_caps_stacks_and_detonates_without_consuming_them(self):
        battle, owner = self.battle(1099)
        foe = battle.b[0]
        with patch.object(battle, '_roll_attack', return_value=1):
            self.assertTrue(self.cast(battle, owner, 'leader_skill'))
            for _ in range(3):
                battle._basic_attack(owner, foe)
            self.assertEqual(battle.ranged_twitch_layers(owner, foe), 6)
            with patch.object(battle, '_injured', wraps=battle._injured) as injured:
                self.assertTrue(self.cast(battle, owner))
            self.assertTrue(any(call.args[:1] == (foe,) and call.args[2] == 3
                                for call in injured.call_args_list if len(call.args) > 2))
        self.assertEqual(battle.ranged_twitch_layers(owner, foe), 6)

    def test_zilean_hourglass_converts_to_recovery_or_intercepts_death(self):
        for lethal in (False, True):
            with self.subTest(lethal=lethal):
                battle, owner = self.battle(1095)
                ally = battle.a[1]
                foe = battle.b[0]
                ally['hp'] = ally['hp_max']//4
                ally['_skill_cd_leader'] = 4
                self.assertTrue(self.cast(battle, owner, 'leader_skill'))
                healed = ally['hp']
                self.assertIn('ranged_hourglass', battle.state(ally))
                if lethal:
                    battle._injured(ally, 2*ally['hp_max'], 2, source=foe)
                    self.assertEqual(ally['hp'], int(.60*ally['hp_max']))
                    self.assertEqual(ally['_skill_cd'], -1)
                else:
                    for _ in range(3):
                        battle.turn_start(ally)
                    self.assertGreater(ally['hp'], healed)
                    self.assertEqual(ally['_skill_cd_leader'], 2)
                self.assertNotIn('ranged_hourglass', battle.state(ally))

    def test_janna_knocks_back_only_when_foe_enters_the_protection_radius(self):
        battle, owner = self.battle(1094)
        foe = battle.b[0]
        foe['pos'] = owner['pos']-500
        battle._check_move(foe, True, 100)
        self.assertEqual(foe['pos'], owner['pos']-400)
        battle._check_move(foe, True, 100)
        self.assertEqual(foe['pos'], owner['pos']-620)
        self.assertIsNotNone(battle._buff(foe, 'weak'))
