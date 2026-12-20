"""Resolved combat data, scaling and cast boundaries for the damage pass."""
from functools import reduce
from operator import getitem
from unittest import TestCase

from gateway import load_game_config
from native_skill_snapshot import _native_skill_snapshot
from output_tuning import CAPTAIN, NORMAL, TIMING
from prepared_config import SOURCE, read_prepared
import test_six_star_balance_105 as battle_cases


class OutputTuningTests(TestCase):
    @classmethod
    def setUpClass(cls):
        prepared = read_prepared(SOURCE)
        cls.cfg = (prepared["document"] if prepared else load_game_config(SOURCE))["cfg"]

    def skill_id(self, hero, slot=10):
        return self.cfg["avatar"][f"A_{hero}_6"]["pl"][slot]

    def snapshot(self, hero, slot=10, level=10):
        return _native_skill_snapshot(self.cfg, self.skill_id(hero, slot), level if slot == 10 else 1)

    def test_damage_and_rank_growth(self):
        for slot, table in ((10, NORMAL), (11, CAPTAIN)):
            for hero, changes in table.items():
                scale = self.cfg["system_simple"]["hero_skill_output_rate_104"] if hero in (1129, 1217) else 1
                for rank in ((1, 5, 10) if slot == 10 else (1,)):
                    actions = self.snapshot(hero, slot, rank)["skills"]
                    multiplier = (8 + rank) / 18 if slot == 10 else 1
                    for path, percent in changes.items():
                        with self.subTest(hero=hero, slot=slot, rank=rank, field=path):
                            self.assertEqual(percent % 5, 0)
                            actual = reduce(getitem, path, actions) * scale * 100
                            self.assertAlmostEqual(actual, percent * multiplier, places=5)

    def test_relic_skills_use_final_timing_growth_and_equipment(self):
        from abyss_relics import A_TYPES, variant_id
        from hero_adjustments_107 import variants
        skills = self.cfg["skill"]
        for hero in NORMAL:
            aid = f"A_{hero}_6"
            sid = self.skill_id(hero)
            for source in variants(self.cfg["system_simple"], aid, "skill", sid):
                base = skills[source]
                if base["skill"][0][0] != skills[sid]["skill"][0][0]:
                    continue
                if base["skill"][0][0] == "manual_ability" and base["skill"][0][1] != skills[sid]["skill"][0][1]:
                    continue
                for kind in A_TYPES:
                    for ancient in (False, True):
                        key = variant_id(source, kind, ancient)
                        with self.subTest(hero=hero, source=source, relic=key):
                            row = skills[key]
                            self.assertEqual(row["relic_source_skill"], source)
                            for field in ("skill", "pl", "skillUp", "rankSettingGrowth104",
                                          "rankGrowth104", "fixedCastRange107", "adjustedCast107"):
                                self.assertEqual(row.get(field), base.get(field))

    def test_timing_and_special_multipliers(self):
        for (hero, slot), timing in TIMING.items():
            with self.subTest(hero=hero, slot=slot):
                self.assertEqual(tuple(self.snapshot(hero, slot)["pl"][:2]), timing)
        for rank, percent in ((1, 180), (10, 360)):
            settings = self.snapshot(1011, level=rank)["nativeSettings104"]
            self.assertAlmostEqual(settings["manualFixedScale104"] * 190, percent)
        self.assertEqual(self.snapshot(1086)["skills"][0][6], .65)
        self.assertEqual(self.snapshot(1124, 13)["skills"][0][4], 1)
        self.assertEqual(self.snapshot(1103)["skills"][0][:3], ["burn", 1.2, 4])
        self.assertEqual(self.snapshot(1005)["pl"][2], 350)
        self.assertEqual(self.snapshot(1098)["pl"][2], 1200)
        self.assertEqual(self.snapshot(1098, 11)["pl"][2], 9999)

    def test_display_and_replacement_skills(self):
        for hero, slot, text in ((1011, 10, "{linear:180}"), (1086, 10, "盾量65%"),
                                 (1098, 10, "160%至320%"), (1124, 13, "每名造成100%")):
            self.assertIn(text, self.cfg["skill"][self.skill_id(hero, slot)]["rankInfoTemplate"])
        self.assertEqual(self.cfg["skill"][self.skill_id(1129)]["rankDisplayFactors104"]["0:5"], .8)
        variants = self.cfg["system_simple"]["bond_skill_variants_104"]
        for aid, key, action in (("A_1030_6", "b028", "sunder_percent"),
                                 ("A_1217_6", "b107", "dispel_good")):
            sid = variants[aid][key]["skill"]
            self.assertEqual(self.cfg["skill"][sid]["skill"][0][0], action)

    def test_diana_bond_keeps_its_shield_burst_bonus(self):
        from hero_adjustments_107 import variants
        keys = variants(self.cfg["system_simple"], "A_1086_6", "skill", self.skill_id(1086))
        ratios = set()
        for key in keys:
            row = self.cfg["skill"][key]
            action = row["skill"][0]
            if action[:2] != ["manual_ability", "six_next_diana_n"]:
                continue
            ratios.add(action[6])
            self.assertIn(f"盾量{action[6] * 100:g}%", row["rankInfoTemplate"])
        self.assertEqual(ratios, {.65, 1.1076})

    def test_karthus_cast_uses_configured_range(self):
        harness = battle_cases.SixStarBalanceTests()
        harness.cfg = self.cfg
        for distance, hit in ((1200, True), (1201, False)):
            battle, owner, foes = harness.arena(1098, [(0, 1700 - distance, 100000)])
            self.assertEqual(harness.cast(battle, owner), hit)
            self.assertEqual(foes[0]["hp"] < 100000, hit)
