"""永恩四条 6★ 羁绊：激活门槛、纯数值加成与技能变体回归。"""
import copy
import unittest
from pathlib import Path

from battle_engine import base_unit, _native_skill_snapshot
from bonds_104 import active_bonds, apply_stats, skill_ids
from equipment_bonds_104 import equipped_bonds, skill_id
from gateway import load_game_config
from manual_ability_sim import SkillCompleteBattle
from yone_105 import AID, CAPTAIN, NORMAL
from yone_bonds_105 import apply_yone_bonds_105

ROOT = Path(__file__).resolve().parents[1]
WIND = "yone_wind_105"
NIGHT = "yone_night_105"
SOUL = "yone_soul_105"
JUDGMENT = "yone_judgment_105"


class YoneBondTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = load_game_config(ROOT / "config/reconstruction/full-config.json")["cfg"]

    def unit(self, aid, side, pos, hp=100000, leader=False):
        unit = base_unit(self.cfg, aid, 99, 1, 1, 0.2, leader, side)
        unit.update(pos=pos, line=0, hp=hp, hp_max=100000, ap=1000,
                    de_ph=0, de_ma=0)
        unit["new_4attrs"] = dict(hit=1000000, flee=0, crit=0, tough=0)
        return unit

    def battle(self, aids, *, leader=False, hp=100000):
        bonds = active_bonds(self.cfg, AID, aids)
        ids = skill_ids(self.cfg, AID, bonds)
        owner = self.unit(AID, 1, 2400, leader=leader)
        owner["skill"] = _native_skill_snapshot(self.cfg, ids.get("skill", NORMAL), 1)
        if leader:
            owner["leader_skill"] = _native_skill_snapshot(
                self.cfg, ids.get("leader_skill", CAPTAIN), 1)
        allies = [self.unit(aid, 1, 1600 - i * 80) for i, aid in enumerate(aids[1:])]
        enemies = [self.unit("A_1001_6", 2, 1400 - i * 300, hp) for i in range(3)]
        battle = SkillCompleteBattle([owner] + allies, enemies, config=self.cfg)
        battle.rng.get_random = lambda *args: 99
        return battle, battle.a[0], battle.b, bonds, ids

    def variant(self, aids, aid=AID):
        return self.cfg["skill"][skill_ids(self.cfg, aid, active_bonds(self.cfg, aid, aids))["skill"]] \
            if "skill" in skill_ids(self.cfg, aid, active_bonds(self.cfg, aid, aids)) else None

    def test_bonds_require_six_star(self):
        definitions = {row["id"]: row for row in self.cfg["system_simple"]["bonds_104"]}
        for bond_id in (WIND, NIGHT, SOUL, JUDGMENT):
            self.assertIn(bond_id, definitions)
            self.assertEqual(set(definitions[bond_id]["minimum_quality"].values()), {6})
        self.assertEqual(active_bonds(self.cfg, "A_1811_5", ["A_1811_5", "A_1119_5"]), [])
        self.assertEqual([b["id"] for b in active_bonds(
            self.cfg, AID, ["A_1811_6", "A_1119_6"])], [WIND])
        self.assertEqual([b["id"] for b in active_bonds(
            self.cfg, AID, ["A_1811_6", "A_1802_6"])], [NIGHT])
        self.assertEqual([b["id"] for b in active_bonds(
            self.cfg, AID, ["A_1811_6", "A_1022_6"])], [SOUL])
        self.assertEqual([b["id"] for b in active_bonds(
            self.cfg, AID, ["A_1811_6", "A_1119_6", "A_1056_6"])],
                         [WIND, JUDGMENT])

    def test_bonds_are_pure_numbers(self):
        """四条羁绊不得再挂任何机制动作。"""
        forbidden = {"sunder_percent", "focus_fire", "recast_on_kill",
                     "heal_missing_hp", "mod_step"}
        for aids in (["A_1811_6", "A_1119_6"], ["A_1811_6", "A_1802_6"],
                     ["A_1811_6", "A_1022_6"], ["A_1811_6", "A_1119_6", "A_1056_6"]):
            bonds = active_bonds(self.cfg, AID, aids)
            ids = skill_ids(self.cfg, AID, bonds)
            for sid in ids.values():
                kinds = {action[0] for action in self.cfg["skill"][sid]["skill"]}
                self.assertFalse(kinds & forbidden, (aids, kinds & forbidden))

    def test_bond_stats(self):
        stats = {"ap": 1000, "hp": 10000, "de_ph": 100, "de_ma": 100, "crit": 10000}
        apply_stats(stats, AID, active_bonds(self.cfg, AID, ["A_1811_6", "A_1119_6"]))
        self.assertEqual(stats["ap"], 1100)
        self.assertEqual(stats["crit"], 12000)
        stats = {"ap": 1000, "hp": 10000, "de_ph": 100, "de_ma": 100, "crit": 10000}
        apply_stats(stats, AID, active_bonds(self.cfg, AID, ["A_1811_6", "A_1802_6"]))
        self.assertEqual(stats["ap"], 1120)
        self.assertEqual(stats["crit"], 13000)

    def test_wind_scales_and_true_damage(self):
        base = self.cfg["skill"][NORMAL]
        wind = self.variant(["A_1811_6", "A_1119_6"])
        # 技能伤害 +10%：每段系数都要比基础高，第三段改成真实伤害。
        for index in (1, 2, 3):
            self.assertGreater(wind["skill"][index][1], base["skill"][index][1])
        self.assertEqual(wind["skill"][3][0], "true_damage")
        self.assertEqual(wind["skill"][1][0], "damage")

    def test_night_zero_preparation_for_both_captains(self):
        night = self.variant(["A_1811_6", "A_1802_6"])
        self.assertEqual(night["pl"][0], 0)
        self.assertEqual(self.cfg["skill"][CAPTAIN]["pl"][0], 2)
        yasuo_ids = skill_ids(self.cfg, "A_1802_6",
                              active_bonds(self.cfg, "A_1802_6", ["A_1811_6", "A_1802_6"]))
        yasuo_captain = self.cfg["skill"][yasuo_ids["leader_skill"]]
        self.assertEqual(yasuo_captain["pl"][0], 0)
        self.assertEqual([a[0] for a in yasuo_captain["skill"]], ["manual_ability"])

    def test_soul_first_hit_true_damage(self):
        soul = self.variant(["A_1811_6", "A_1022_6"])
        self.assertEqual(soul["skill"][1][0], "true_damage")
        self.assertEqual(soul["skill"][3][0], "damage")

    def test_judgment_captain_true_damage(self):
        bonds = active_bonds(self.cfg, AID, ["A_1811_6", "A_1119_6", "A_1056_6"])
        captain = self.cfg["skill"][skill_ids(self.cfg, AID, bonds)["leader_skill"]]
        self.assertEqual(captain["skill"][3][0], "true_damage")
        self.assertEqual(captain["pl"][0], 2)

    def test_wind_battle_keeps_control_and_shield(self):
        battle, owner, enemies, _, _ = self.battle(["A_1811_6", "A_1119_6"])
        self.assertTrue(battle._use_skill_slot(owner, enemies, "skill", "_skill_cd"))
        self.assertGreater(100000 - enemies[0]["hp"], 0)
        self.assertIsNotNone(battle._buff(enemies[0], "stun"))
        self.assertGreater(battle._buff_value(owner, "shield"), 0)
        self.assertEqual(owner["_skill_cd"], 2)

    def test_night_battle_casts_captain(self):
        battle, owner, enemies, _, _ = self.battle(["A_1811_6", "A_1802_6"], leader=True)
        owner["_skill_cd_leader"] = int((owner["leader_skill"].get("pl") or [0, 0])[0])
        self.assertEqual(owner["_skill_cd_leader"], 0)
        # 真实回合流程：进入回合先 tick 冷却，准备 0 会直接落到 -1 并可释放。
        battle._tick_slot_cd(owner, "_skill_cd_leader")
        self.assertEqual(owner["_skill_cd_leader"], -1)
        self.assertTrue(battle._use_skill_slot(owner, enemies, "leader_skill", "_skill_cd_leader"))
        self.assertGreater(100000 - enemies[0]["hp"], 0)

    def test_yasuo_wind_and_judgment_stack_on_existing_panel_bond(self):
        yasuo = "A_1119_6"
        old_team = [yasuo, "A_1012_6", "A_1056_6"]
        prior = skill_ids(self.cfg, yasuo, active_bonds(self.cfg, yasuo, old_team))
        combined = skill_ids(self.cfg, yasuo, active_bonds(self.cfg, yasuo, [AID, *old_team]))
        self.assertEqual(prior, {})
        baseline = self.cfg["skill"][self.cfg["avatar"][yasuo]["pl"][10]]
        variant = self.cfg["skill"][combined["skill"]]
        self.assertEqual(len(baseline["skill"]), len(variant["skill"]))
        self.assertAlmostEqual(variant["bond_power_rate_104"], 1.1 * 1.12)

    def test_manual_skills_scale_damage_but_leave_utility_unchanged(self):
        for aid, partners, slot, field, ratio, damage_fields, utility_fields in (
            ("A_1022_6", [AID], 11, "leader_skill", 1.10, (4, 5), ()),
            ("A_1056_6", [AID, "A_1119_6"], 10, "skill", 1.12, (4, 5, 6), (7, 8)),
            ("A_1056_6", [AID, "A_1119_6"], 11, "leader_skill", 1.12, (4, 5), (6, 7)),
        ):
            with self.subTest(aid=aid, field=field):
                base_id = self.cfg["avatar"][aid]["pl"][slot]
                bonds = active_bonds(self.cfg, aid, [aid, *partners])
                variant_id = skill_ids(self.cfg, aid, bonds)[field]
                for rank in (1, 10):
                    base = _native_skill_snapshot(self.cfg, base_id, rank)["skills"][0]
                    variant = _native_skill_snapshot(self.cfg, variant_id, rank)["skills"][0]
                    for index in damage_fields:
                        self.assertAlmostEqual(variant[index], base[index] * ratio)
                    for index in utility_fields:
                        self.assertEqual(variant[index], base[index])

    def test_team_bonds_keep_equipment_affinities(self):
        for aid, partners, equipment, fields in (
            ("A_1119_6", [AID], ["E_1001_6"], ((2, 1),)),
            ("A_1022_6", [AID], ["E_1002_5", "E_4014_6"], ((1, 1), (2, 1))),
            ("A_1056_6", [AID, "A_1119_6"], ["E_1003_6", "E_3003_6"], ((0, 6), (0, 8))),
        ):
            with self.subTest(aid=aid):
                base_id = self.cfg["avatar"][aid]["pl"][10]
                bonds = active_bonds(self.cfg, aid, [aid, *partners])
                variant_id = skill_ids(self.cfg, aid, bonds)["skill"]
                items = equipped_bonds(self.cfg, aid, equipment)
                equipment_id = skill_id(self.cfg, aid, base_id, items)
                combined_id = skill_id(self.cfg, aid, variant_id, items)
                self.assertNotEqual(combined_id, variant_id)
                self.assertEqual(self.cfg["skill"][combined_id]["equipment_bonds_104"], sorted(equipment))
                for rank in (1, 10):
                    base, bonded, equipped, combined = (
                        _native_skill_snapshot(self.cfg, sid, rank)["skills"]
                        for sid in (base_id, variant_id, equipment_id, combined_id)
                    )
                    for index, position in fields:
                        self.assertAlmostEqual(combined[index][position] / bonded[index][position],
                                               equipped[index][position] / base[index][position])

    def test_idempotent(self):
        fresh = copy.deepcopy(self.cfg)
        apply_yone_bonds_105(fresh)
        self.assertEqual(fresh["system_simple"]["bonds_104"],
                         self.cfg["system_simple"]["bonds_104"])
        self.assertEqual(fresh["system_simple"]["bond_skill_variants_104"],
                         self.cfg["system_simple"]["bond_skill_variants_104"])


if __name__ == "__main__":
    unittest.main()
