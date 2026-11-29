from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from battle_engine import base_unit
from equipment_bonds_104 import skill_id
from gateway import load_game_config
from manual_ability_sim import SkillCompleteBattle
from native_skill_snapshot import _native_skill_snapshot
from six_star_fta_106 import SIX_STAR_REDESIGNS_FTA
from six_star_ftb_106 import SIX_STAR_REDESIGNS_FTB
from six_star_ftc_106 import SIX_STAR_REDESIGNS_FTC


CONFIG = Path(__file__).resolve().parents[1] / 'config/reconstruction/full-config.json'
GROUPS = {
    'a': (1028, 1041, 1101, 1113, 1143),
    'b': (1049, 1074, 1077, 1085, 1106),
    'c': (1073, 1090, 1108, 1112),
}


class FighterTankIntegrationTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = load_game_config(CONFIG)['cfg']

    def battle(self, number, team=1):
        owner = base_unit(self.cfg, f'A_{number}_6', 60, 10, leader=True, team=team)
        owner.update(pos=1750 if team == 1 else 1250, hp=100_000, hp_max=100_000)
        enemies = []
        for i in range(3):
            target = base_unit(self.cfg, 'A_1008_6', 60, 10, team=3-team)
            target.update(pos=(1500 - i * 80 if team == 1 else 1500 + i * 80),
                          ap=150, hp=500_000, hp_max=500_000, skill=None, skillB=None)
            enemies.append(target)
        battle = SkillCompleteBattle([owner] if team == 1 else enemies,
                                     enemies if team == 1 else [owner], config=self.cfg)
        return battle, (battle.a if team == 1 else battle.b)[0]

    def test_all_active_slots_dispatch_through_normal_engine_on_either_team(self):
        for group, numbers in GROUPS.items():
            for number in numbers:
                for team in (1, 2):
                    for slot, cooldown in (('skill', '_skill_cd'), ('leader_skill', '_skill_cd_leader')):
                        with self.subTest(group=group, hero=number, team=team, slot=slot):
                            battle, owner = self.battle(number, team)
                            owner[cooldown] = -1
                            action = owner[slot]['skills'][0]
                            self.assertEqual(action[0], 'manual_ability')
                            self.assertTrue(action[1].startswith('six_ft' + group + '_'))
                            self.assertTrue(battle._use_skill_slot(owner, battle.opponents(owner), slot, cooldown))

    def test_rebound_affinities_change_the_runtime_skill_component(self):
        slots = {'normal': 10, 'captain': 11, 'passive': 13}
        definitions = self.cfg['system_simple']['equipment_bonds_104']
        for aid, eid, slot, _, action_index, expected, fields, _ in (
                *SIX_STAR_REDESIGNS_FTA, *SIX_STAR_REDESIGNS_FTB, *SIX_STAR_REDESIGNS_FTC):
            with self.subTest(hero=aid, item=eid):
                definition = next(row for row in definitions[aid] if row['equipment'] == eid)
                sid = self.cfg['avatar'][aid]['pl'][slots[slot]]
                augmented = skill_id(self.cfg, aid, sid, [definition])
                rank = 10 if slot == 'normal' else 1
                original = _native_skill_snapshot(self.cfg, sid, rank)['skills'][action_index]
                equipped = _native_skill_snapshot(self.cfg, augmented, rank)['skills'][action_index]
                self.assertNotEqual(augmented, sid)
                self.assertEqual(original[:2], ['manual_ability', expected])
                for field in fields:
                    self.assertAlmostEqual(equipped[field], original[field] * (1 + definition['strength']))

    def test_noncritical_bonus_reuses_hit_and_settles_damage_once(self):
        battle, owner = self.battle(1028)
        target = battle.b[0]
        with patch.object(battle, '_roll_attack', return_value=2) as roll:
            with patch.object(battle, '_final_direct_damage', return_value=100) as direct:
                with patch.object(battle, '_injured', return_value=200) as settle:
                    battle._native_damage(owner, target, 1, 2, no_crit_raw=500)
        roll.assert_called_once()
        self.assertEqual([call.args[2] for call in direct.call_args_list], [2, 1])
        settle.assert_called_once()
        self.assertEqual(settle.call_args.args[:3], (target, 200, 2))

    def test_poppy_interrupts_native_combo_but_consumes_its_cooldown(self):
        battle, poppy = self.battle(1108)
        mover = battle.b[0]
        mover['skill'] = {'skid': 'dash_combo', 'pl': [0, 3, 1500, 0, 0, 1],
                          'skills': [['dash', 500], ['damage', 3, 1]]}
        mover['_skill_cd'] = -1
        before = (mover['pos'], mover['hp'], poppy['hp'])
        with patch.object(battle, '_emit_mod_event', wraps=battle._emit_mod_event) as event:
            self.assertTrue(battle._use_skill_slot(mover, battle.a, 'skill', '_skill_cd'))
        self.assertEqual((mover['pos'], poppy['hp']), (before[0], before[2]))
        self.assertLess(mover['hp'], before[1])
        self.assertIsNotNone(battle._buff(mover, 'stun'))
        self.assertEqual(mover['_skill_cd'], 3)
        self.assertFalse(any(call.args[:2] == (mover, 'skill_cast') for call in event.call_args_list))

    def test_poppy_preserves_champion_kaisa_shield_and_stops_followup_on_intercept(self):
        poppy = base_unit(self.cfg, 'A_1108_6', 60, team=1)
        kaisa = base_unit(self.cfg, 'A_1806_6', 60, team=2)
        poppy.update(pos=1750, hp=100_000, hp_max=100_000)
        kaisa['pos'] = 1000
        battle = SkillCompleteBattle([poppy], [kaisa], config=self.cfg)
        poppy, kaisa = battle.a[0], battle.b[0]
        kaisa['_skill_cd'] = -1
        with patch.object(battle, '_roll_attack', return_value=1):
            self.assertTrue(battle._use_skill_slot(kaisa, battle.a, 'skill', '_skill_cd'))
        self.assertEqual(kaisa['pos'], 1000)
        self.assertGreater(battle._buff_value(kaisa, 'shield'), 0)
        self.assertEqual((poppy['hp'], poppy['pos']), (100_000, 1750))
        self.assertIsNotNone(battle._buff(kaisa, 'stun'))

    def test_poppy_stops_demonblades_manual_damage_loop(self):
        poppy = base_unit(self.cfg, 'A_1108_6', 60, team=1)
        demonblade = base_unit(self.cfg, 'A_1803_6', 60, team=2)
        poppy.update(pos=1750, hp=100_000, hp_max=100_000)
        demonblade['pos'] = 1000
        battle = SkillCompleteBattle([poppy], [demonblade], config=self.cfg)
        poppy, demonblade = battle.a[0], battle.b[0]
        demonblade['_skill_cd'] = -1
        with patch.object(battle, '_roll_attack', return_value=1):
            self.assertTrue(battle._use_skill_slot(demonblade, battle.a, 'skill', '_skill_cd'))
        self.assertIsNotNone(battle._buff(demonblade, 'stun'))
        self.assertEqual((poppy['hp'], demonblade['pos']), (100_000, 1000))
        self.assertGreaterEqual(demonblade['_skill_cd'], 0)
