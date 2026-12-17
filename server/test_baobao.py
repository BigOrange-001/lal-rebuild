"""Exercise the playtest roster and the same active turn path as normal summons."""

from pathlib import Path
from xml.etree import ElementTree
from unittest import TestCase
from unittest.mock import patch

from baobao import BOMB, HERO, SKILLS, apply_baobao
from battle_engine import base_unit
from gateway import load_game_config
from hero_workshop import is_workshop_offer
from manual_ability_sim import SkillCompleteBattle
from prepared_config import SOURCE


class BaobaoTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = load_game_config(SOURCE)
        cls.cfg = cls.doc['cfg']

    def arena(self, copies=1, foes=1):
        allies = [base_unit(self.cfg, HERO, 99, 10, team=1, leader=True) for _ in range(copies)]
        enemies = [base_unit(self.cfg, 'A_1008_6', 99, 10, team=2) for _ in range(foes)]
        for enemy in enemies:
            enemy.update(hp=500000, hp_max=500000, pos=1000, skillB=None)
        battle = SkillCompleteBattle(allies, enemies, config=self.cfg)
        for team in (battle.a, battle.b):
            for unit in team:
                unit['_team'] = team
        return battle, battle.a[0]

    def cast(self, battle, owner, leader=False):
        slot, field = ('leader_skill', '_skill_cd_leader') if leader else ('skill', '_skill_cd')
        owner[field] = -1
        self.assertTrue(battle._use_skill_slot(owner, battle.opponents(owner), slot, field))
        return battle.a[-1]

    @staticmethod
    def turn(battle, unit):
        return battle._run_unit_turn(unit, {1: battle.a, 2: battle.b}, battle._team_number(unit))

    def test_reserved_ids_test_only_and_builtin_icons(self):
        apply_baobao(self.doc)
        self.assertTrue(is_workshop_offer(self.cfg, HERO))
        self.assertFalse(is_workshop_offer(self.cfg, BOMB))
        self.assertTrue(set(SKILLS) <= self.cfg['skill'].keys())
        for pool in self.cfg['summon_calibration']['pools'].values():
            for quality in pool['qualities'].values():
                self.assertFalse({HERO, BOMB} & {card['id'] for card in quality['cards']})
        icons = Path(__file__).resolve().parents[1] / 'client/resources/app/assets/textures/1x/icon'
        for aid in (HERO, BOMB):
            resource = self.cfg['avatar'][aid]['res']
            self.assertIn(resource.rsplit('_', 1)[0], self.cfg['system_simple']['abandoned_hero_families_105'])
            self.assertTrue(any(node.get('name') == resource + '_icon0000'
                                for xml in icons.glob('hero_*.xml') for node in ElementTree.parse(xml).iter()))

    def test_heal_unbounded_summons_and_snapshot(self):
        b, owner = self.arena()
        owner['hp'] = 1
        first = self.cast(b, owner)
        self.assertEqual(owner['hp'], 8498)
        self.assertEqual((first['hp_max'], first['hp'], first['ap']), (127462, 127462, 6308))
        self.assertEqual((first['de_ph'], first['de_ma']), (owner['de_ph'], owner['de_ma']))
        owner['ap'] = 20000
        for _ in range(20):
            last = self.cast(b, owner)
        self.assertEqual((first['ap'], last['ap']), (6308, 14000))
        self.assertEqual(sum(u['aid'] == BOMB and u['hp'] > 0 for u in b.a), 21)
        self.assertEqual(owner['hp'], owner['hp_max'])

    def test_warmup_idle_no_basic_survives_owner_and_uses_current_hp(self):
        b, owner = self.arena()
        m = self.cast(b, owner)
        owner['hp'] = 0
        b.death(owner)
        m['hp'] = 20000
        b._add_buff(m, 'shield', 5, 9000)
        target = b.b[0]
        target.update(pos=m['pos'] - 20, de_ma=0)
        with patch.object(b, '_roll_attack', return_value=1) as roll:
            b._basic_attack(m, target, focus=True)
            for cd in (1, 0):
                self.turn(b, m)
                self.assertEqual((m['_skill_cd'], m['hp'], target['hp']), (cd, 20000, 500000))
            self.turn(b, m)
            self.assertTrue(roll.call_args.kwargs['no_crit'])
        self.assertEqual(500000-target['hp'], int(16000 * .528))
        self.assertEqual(m['hp'], 0)
        self.assertTrue(b.state(m)['death_handled'])

    def test_target_radius_and_damage_snapshot(self):
        b, owner = self.arena(foes=5)
        m = self.cast(b, owner)
        far, center, edge, outside, other = b.b
        for unit, pos, ap in zip(b.b, (200, 1000, 1300, 1301, 1000), (5000, 5000, 4000, 3000, 9000)):
            unit.update(pos=pos, ap=ap)
        other['line'] = 1
        def receive(src, dst, factor, kind, *, raw_override, no_crit):
            self.assertEqual((raw_override, kind, no_crit), (101969, 2, True))
            src['hp'] //= 2
        with patch.object(b, '_native_damage', side_effect=receive) as hit:
            self.cast(b, m)
        self.assertEqual([id(c.args[1]) for c in hit.call_args_list], [id(center), id(edge)])
        self.assertEqual(m['pos'], center['pos'] + 125)

    def test_no_lane_or_root_waits_without_detonating(self):
        b, owner = self.arena()
        m = self.cast(b, owner)
        target = b.b[0]
        target['line'] = 1
        m['_skill_cd'] = 0
        self.turn(b, m)
        self.assertGreater(m['hp'], 0)
        target['line'] = 0
        b._add_buff(m, 'root', 1, 1)
        self.turn(b, m)
        self.assertGreater(m['hp'], 0)
        self.turn(b, m)
        self.assertEqual(m['hp'], 0)

    def test_guard_applies_before_stun_only_to_own_live_bombs(self):
        b, owner = self.arena(copies=2)
        first, second, foreign = self.cast(b, owner), self.cast(b, owner), self.cast(b, b.a[1])
        first['line'] = 1
        b._add_buff(first, 'silence', 3)
        b._add_buff(owner, 'stun', 3)
        self.turn(b, owner)
        self.assertIsNone(b._buff(owner, 'stun'))
        self.assertIsNone(b._buff(first, 'silence'))
        self.assertEqual([m['_skill_cd'] for m in (first, second, foreign)], [1, 1, 2])
        for unit in (owner, first, second):
            self.assertEqual(b._buff_value(unit, 'shield'), 16995)
        self.assertEqual(b._buff_value(foreign, 'shield'), 0)
        self.assertEqual(b._purify_layers(second), 1)
        self.assertEqual(b.a[-1]['_skill_cd'], 2)
        self.turn(b, owner)
        self.assertEqual(second['_skill_cd'], 1)
        self.turn(b, second)
        self.assertGreater(second['hp'], 0)
        self.turn(b, second)
        self.assertEqual(second['hp'], 0)

    def test_two_primed_bombs_resolve_independently_through_magic_defense(self):
        b, owner = self.arena()
        first, second = self.cast(b, owner), self.cast(b, owner)
        first['hp'] = 10000
        second['hp'] = 5000
        target = b.b[0]
        owner['leader'] = 0  # Keep the captain's defense reduction out of this comparison.
        target.update(de_ma=int(first['ap'] * .7), de_ph=0)
        # A matching 0.7 defense/attack ratio gives about 50% mitigation.
        for m in (first, second):
            m['_skill_cd'] = 1
        b._add_buff(owner, 'silence', 1)
        with patch.object(b, '_roll_attack', return_value=1):
            self.turn(b, owner)
            self.assertEqual((first['_skill_cd'], second['_skill_cd']), (0, 0))
            before = target['hp']
            self.turn(b, first)
            self.assertAlmostEqual(before-target['hp'], 2112, delta=1)
            self.turn(b, second)
            self.assertAlmostEqual(before-target['hp'], 3168, delta=2)
        self.assertEqual((first['hp'], second['hp']), (0, 0))

    def test_mirrored_spawns_and_dashes_to_the_high_attack_back_row(self):
        b = SkillCompleteBattle([base_unit(self.cfg, 'A_1008_6', 99, 10, team=1) for _ in range(2)],
                                [base_unit(self.cfg, HERO, 99, 10, team=2)], config=self.cfg)
        front, rear = b.a
        front.update(ap=5000, pos=1550)
        rear.update(ap=15000, pos=2500)
        self.turn(b, b.b[0])
        m = b.b[-1]
        self.assertEqual(m['aid'], BOMB)
        with patch.object(b, '_roll_attack', return_value=1):
            for _ in range(3):
                self.turn(b, m)
        self.assertEqual(m['pos'], 2375)
        self.assertLess(rear['hp'], rear['hp_max'])
        self.assertEqual(front['hp'], front['hp_max'])

    def test_global_gift_refresh_dispel_and_expiry(self):
        b, owner = self.arena(foes=2)
        target = b.b[1]
        target['line'] = 1
        pet = b._spawn_summon(target, BOMB, 1, 5)
        def panel(unit):
            return [getter(unit) for getter in (b._get_damage, b._get_de_ph, b._get_de_ma, b._get_speed)]
        original = panel(target)
        before = panel(owner)
        for _ in range(2):
            self.cast(b, owner, leader=True)
        self.assertTrue(all(b._buff(u, 'baobaoGift') for u in b.b))
        self.assertEqual(panel(owner), before)
        self.assertEqual(panel(target), [x//2 for x in original[:3]] + [int(original[3]*1.5)])
        b._add_buff(target, 'purify', 0, 1)
        self.assertTrue(b._buff(target, 'baobaoGift'))
        b._remove_all_good(pet)
        self.assertIsNotNone(b._buff(pet, 'baobaoGift'))
        for _ in range(2):
            b._tick_buffs(target)
            self.assertTrue(b._buff(target, 'baobaoGift'))
        b._tick_buffs(target)
        self.assertEqual(panel(target), original)
