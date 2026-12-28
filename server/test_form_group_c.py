"""Combat regressions for the growth, summon and composition specializations."""
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from battle_engine import base_unit
from battle_forms import form_snapshot
from gateway import load_game_config
from manual_ability_sim import SkillCompleteBattle


class GroupCFormsTest(TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        cls.cfg = load_game_config(root / 'config/reconstruction/full-config.json')['cfg']
        forms = json.loads((root / 'server/roster_forms.json').read_text('utf8'))
        cls.cards = [int(aid.split('_')[1]) for aid, meta in forms.items() if meta[0] == 'c']

    def battle(self, family, spec, enemy=1002):
        def unit(f, side, form='balanced'):
            return base_unit(self.cfg, f'A_{f}_6', 99, 10, 0, .5, side == 1, side,
                             overrides={'battle_form': form})
        friends = [unit(family, 1, f'spec{spec}'), unit(1002, 1)]
        b = SkillCompleteBattle(friends, [unit(enemy, 2) for _ in range(3)], config=self.cfg)
        for i, foe in enumerate(b.b):
            foe.update(pos=1000 - 50*i, hp=900000, hp_max=1000000, ap=1000)
        for i, ally in enumerate(b.a):
            ally.update(pos=1100 + 50*i, hp=500000, hp_max=1000000, ap=10000)
        b.a[0]['new_4attrs']['hit'] = 100000
        return b, b.a[0]

    def cast(self, b, owner, slot='skill'):
        owner['_skill_cd'] = owner['_skill_cd_leader'] = -1
        return b._apply_native_skill(owner, b.opponents(owner), slot)

    def test_c_roster_can_execute_both_specializations(self):
        self.assertEqual(len(self.cards), 45)
        for card in self.cards:
            for spec in (1, 2):
                with self.subTest(card=card, spec=spec):
                    b, owner = self.battle(card, spec)
                    self.assertEqual(owner['battle_form'], f'spec{spec}')
                    self.assertTrue(self.cast(b, owner))
                    b._basic_attack(owner, b.b[0])
                    self.assertTrue(self.cast(b, owner, 'leader_skill'))
                    b.turn_start(owner)

    def test_morde_reworks_follow_form_not_lineup_or_gear(self):
        aid = 'A_1137_6'
        hero = self.cfg['avatar'][aid]
        ordinary, soul, armor = hero['battleForms']
        variants = self.cfg['system_simple']['equipment_skill_variants_104'][aid]
        for slot, gear, kind, base in ((10, 'E_4016_6', 'dec_morde_n', 2),
                                       (11, 'E_3009_6', 'dec_morde_c', 5)):
            sid = hero['pl'][slot]
            equipped = variants[sid][gear]
            plain = form_snapshot(self.cfg, soul, sid, 10)['skills'][0]
            scaled = form_snapshot(self.cfg, soul, equipped, 10)['skills'][0]
            self.assertEqual(plain[1], kind)
            self.assertAlmostEqual(plain[4], base)
            self.assertEqual(scaled[1], kind)
            self.assertGreater(scaled[4], plain[4])
            for unswapped in (ordinary, armor):
                self.assertNotEqual(form_snapshot(self.cfg, unswapped, equipped, 10)['skills'][0][0],
                                    'manual_ability')

    def test_morde_short_soul_once_and_cannot_summon(self):
        b, knight = self.battle(1137, 1, enemy=1132)
        for foe in b.b:
            foe['hp'] = 1
        self.assertTrue(self.cast(b, knight))
        self.assertEqual(len(b.a), 3)
        ghost = b.a[-1]
        self.assertEqual(ghost['morde_ghost'], 'short')
        self.assertEqual(ghost['hp_max'], int(b.b[0]['_dec_entry']['hp_max']*.8))
        self.assertEqual(b._buff(ghost, 'summon').round, 3)
        self.assertFalse(ghost.get('leader_skill'))
        b.b[1]['hp'] = 200000
        self.cast(b, ghost)
        self.assertEqual(len(b.a), 3)

    def test_morde_captain_claim_wins_over_kill(self):
        b, knight = self.battle(1137, 1)
        b.b[0]['hp'] = 1
        self.assertTrue(self.cast(b, knight, 'leader_skill'))
        self.assertEqual(len(b.a), 3)
        soul = b.a[-1]
        self.assertEqual(soul['morde_ghost'], 'permanent')
        self.assertEqual(soul['hp_max'], int(b.b[0]['_dec_entry']['hp_max']*1.5))
        self.assertFalse(b._buff(soul, 'summon'))

    def test_malzahar_burn_lane_and_front_hit(self):
        for spec, duration, value in ((1, 2, 20000), (2, 8, 15000)):
            b, mage = self.battle(1103, spec)
            b.b[-1]['line'] = 1
            self.assertTrue(self.cast(b, mage))
            for foe in b.b[:2]:
                burn = b._buff(foe, 'burn')
                self.assertEqual((burn.round, burn.value), (duration, value))
            self.assertFalse(b._buff(b.b[-1], 'burn'))
            self.assertEqual(bool(b._buff(b.b[0], 'silence')), spec == 1)
            self.assertEqual(b.b[0]['hp'] < 900000, spec == 1)
            self.assertFalse(b._buff(b.b[1], 'silence'))

    def test_teemo_waves_and_captain_cooldown(self):
        for spec, expected in ((1, [1.7]*3), (2, [.7, 1.6, 2.5])):
            b, teemo = self.battle(1310, spec)
            self.assertEqual(teemo['skill']['pl'][1], 2)
            self.assertEqual(teemo['leader_skill']['pl'][1], 3)
            with patch.object(b, '_native_damage', wraps=b._native_damage) as damage:
                self.assertTrue(self.cast(b, teemo))
            self.assertEqual([round(c.args[2], 2) for c in damage.call_args_list], expected*3)

    def test_super_teemo_true_damage_follows_debuff_targets(self):
        for spec in (1, 2):
            b, teemo = self.battle(1309, spec)
            b.b[-1]['hp'] = 500000
            self.assertTrue(self.cast(b, teemo))
            self.assertLess(b.b[-1]['hp'], 500000)
            self.assertEqual(bool(b._buff(b.b[-1], 'curse')), spec == 1)
            for foe in b.b[:2]:
                self.assertEqual(foe['hp'] < 900000, spec == 2)

    def test_reactive_team_buffs_at_passive_rank_one(self):
        for family, shield, strong in ((1139, 15000, .45), (1311, 35000, .75)):
            b, support = self.battle(family, 2)
            # Precision also scales heals/shields. Remove it to isolate AP ratios.
            support['new_4attrs']['hit'] = 0
            self.assertTrue(self.cast(b, support, 'skillB'))
            for ally in b.a:
                self.assertEqual(b._buff(ally, 'shield').value, shield)
                self.assertEqual(b._buff(ally, 'strong').value, strong)
                if family == 1139:
                    self.assertEqual(ally['hp'], 510000)
                else:
                    self.assertEqual(b._buff(ally, 'steel').value, 1.5)

    def test_elise_control_uses_effective_weakness(self):
        b, owner = self.battle(1036, 2)
        self.assertTrue(self.cast(b, owner))
        self.assertEqual(b._buff(b.b[0], 'stun').round, 2)
        weak = b._buff(b.b[0], 'weak')
        self.assertEqual(weak.round, 2)
        self.assertAlmostEqual(1 / (1 + weak.value), .4)
