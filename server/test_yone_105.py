"""永恩（A_1811_6）配置、技能、被动、暴击倍率与内置媒体回归。"""
import copy
import unittest
from unittest.mock import patch
from pathlib import Path

from battle_engine import base_unit
from gateway import load_game_config
from manual_ability_sim import SkillCompleteBattle
from mod_policy import channel_enabled
from roguelite_abyss import is_skin, unlocked_pool
from yone_105 import AID, CAPTAIN, NORMAL, PASSIVE, apply_yone_105, attach_yone_media_105

ROOT = Path(__file__).resolve().parents[1]


class YoneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = load_game_config(ROOT / "config/reconstruction/full-config.json")["cfg"]

    def unit(self, aid, side, pos, leader=False):
        unit = base_unit(self.cfg, aid, 99, 1, 1, 0.2, leader, side)
        unit.update(pos=pos, line=0, hp=100000, hp_max=100000, ap=1000,
                    de_ph=0, de_ma=0)
        unit["new_4attrs"] = dict(hit=1000000, flee=0, crit=0, tough=0)
        return unit

    def battle(self, leader=False, *, enemy_aid="A_1001_6"):
        owner = self.unit(AID, 1, 2400, leader)
        enemies = [self.unit(enemy_aid, 2, 1400 - i * 300) for i in range(3)]
        battle = SkillCompleteBattle([owner], enemies, config=self.cfg, trace_abilities=True)
        return battle, battle.a[0], battle.b

    def test_config_identity_skills_and_idempotency(self):
        hero = self.cfg["avatar"][AID]
        self.assertEqual((hero["name"], hero["role"], hero["res"]), ("永恩", "战士", "MOD_YONE104"))
        self.assertEqual((hero["critRateMultiplier104"], hero["critDamageMultiplier104"]), (2.0, 1.0))
        self.assertTrue(hero["voiceDisabled104"])
        self.assertEqual(hero["pl"][10:14], [NORMAL, CAPTAIN, "E_008", PASSIVE])
        self.assertEqual(self.cfg["skill"][NORMAL]["pl"][:2], [0, 2])
        self.assertEqual(self.cfg["skill"][CAPTAIN]["pl"][:2], [2, 3])
        self.assertEqual(self.cfg["skill"][PASSIVE]["modCondition"]["event"], "basic_attack")
        self.assertEqual(self.cfg["skill"][PASSIVE]["modCondition"]["relation"], "enemy")
        self.assertEqual(self.cfg["avatar"]["A_1144_6"]["name"], "赛娜")
        self.assertTrue(channel_enabled(self.cfg, AID, "usage.destiny"))
        fresh = copy.deepcopy(self.cfg)
        apply_yone_105(fresh)
        attach_yone_media_105(fresh)
        self.assertEqual(fresh, self.cfg)

    def test_standalone_skin_recruitment_and_abyss_unlock(self):
        cfg = self.cfg
        simple = cfg["system_simple"]
        calibration = cfg["summon_calibration"]
        self.assertEqual(cfg["avatar"][AID]["hero_category_104"], "skin")
        self.assertEqual(simple["skin_hero_ids"].count(AID), 1)
        self.assertIn(AID, calibration["normalization"]["skin_hero_ids"])
        for pool, channel in (("advanced", "advanced"), ("vip", "activity")):
            self.assertTrue(channel_enabled(cfg, AID, f"acquisition.summon.{channel}"))
            cards = calibration["pools"][pool]["qualities"]["orange"]["cards"]
            senna_weight = next(card["weight"] for card in cards if card["id"] == "A_1144_6")
            self.assertGreater(senna_weight, 0)
            self.assertEqual([card["weight"] for card in cards if card["id"] == AID], [senna_weight])
        normal = calibration["pools"]["normal"]["qualities"]
        self.assertFalse(any(card["id"] == AID for quality in normal.values() for card in quality["cards"]))
        activity = cfg["ploy_system_simple"]["extract_avatar"]["activity_pool"]
        self.assertEqual([row for row in activity if row["aid"] == AID],
                         [{"kind": "avatar", "aid": AID, "weight": senna_weight}])
        self.assertIn(AID, simple["vip_daily_pack_pools_105"]["skin_orange"])
        self.assertNotIn(AID, simple["vip_daily_pack_pools_105"]["ordinary_orange"])
        self.assertTrue(is_skin(AID, cfg))
        self.assertIn(AID, simple["roguelite_abyss"]["enemy_skin_orange"])
        self.assertNotIn(AID, unlocked_pool({}, cfg)[2])
        self.assertIn(AID, unlocked_pool({"avatars": {AID + "|1": {"aid": AID + "|1"}}}, cfg)[2])

    def test_normal_skill_dash_combo_stun_shield_return(self):
        battle, owner, enemies = self.battle()
        self.assertTrue(battle._use_skill_slot(owner, enemies, "skill", "_skill_cd"))
        # move_to_target 贴到前排 1400 前方 200（即 1600），回撤 700 后应退到 2300。
        self.assertEqual(owner["pos"], 2300)
        losses = [100000 - enemy["hp"] for enemy in enemies]
        self.assertGreater(losses[0], losses[1])
        self.assertGreater(losses[1], 0)
        self.assertGreater(losses[2], 0)
        self.assertEqual(battle._buff(enemies[0], "stun").round, 1)
        self.assertIsNone(battle._buff(enemies[1], "stun"))
        self.assertGreater(battle._buff_value(owner, "shield"), 0)
        self.assertEqual(owner["_skill_cd"], 2)

    def test_captain_skill_damage_and_stun(self):
        battle, owner, enemies = self.battle(True)
        self.assertTrue(battle._use_skill_slot(owner, enemies, "leader_skill", "_skill_cd_leader"))
        losses = [100000 - enemy["hp"] for enemy in enemies]
        self.assertGreater(losses[0], 0)
        self.assertGreater(losses[1], 0)
        self.assertEqual(battle._buff(enemies[0], "stun").round, 1)
        self.assertEqual(owner["_skill_cd_leader"], 3)
        # 拉拽应把后排向永恩方向拉近，而不是只结算最前排。
        self.assertGreater(enemies[1]["pos"], 1100)
        self.assertEqual(enemies[2]["pos"], 800)
        self.assertEqual(losses[2], 0)

    def test_passive_adds_magic_damage_to_heroes_and_creeps(self):
        for enemy_aid in ("A_1001_6", "A_2001_3"):
            with self.subTest(enemy_aid=enemy_aid):
                damage = []
                for has_passive in (True, False):
                    battle, owner, enemies = self.battle(enemy_aid=enemy_aid)
                    if not has_passive:
                        owner["skillB"] = None
                    battle.rng.get_random = lambda *args: 99
                    before = enemies[0]["hp"]
                    battle._basic_attack(owner, enemies[0])
                    damage.append(before - enemies[0]["hp"])
                self.assertGreater(damage[0], damage[1])

    def test_crit_rate_doubled_and_standard_crit_damage(self):
        battle, owner, enemies = self.battle()
        enemy = enemies[0]
        owner["new_4attrs"]["crit"] = 100
        self.assertEqual(battle._get_crit(owner), 100)
        with patch("battle_engine.crit_chance", return_value=0) as chance:
            battle._roll_attack(owner, enemy, guaranteed_hit=True)
        self.assertEqual(chance.call_args.args[0], 200)
        # 和使用标准暴击伤害倍率的同一次攻击比较。
        owner["new_4attrs"]["crit"] = 1000000
        enemy["new_4attrs"]["tough"] = 0
        battle.rng.get_random = lambda *args: 0
        actual = battle._roll_attack(owner, enemy)
        owner["critDamageMultiplier104"] = 1
        normal = battle._roll_attack(owner, enemy)
        self.assertAlmostEqual(actual, normal, places=6)

    def test_media_manifest_and_dispatch(self):
        media = self.cfg["yone_105"]["media"]
        from orange_ascension_104 import builtin_asset
        for entry in media["assets"]:
            data, content_type = builtin_asset(self.cfg, media["digest"], entry["path"])
            self.assertEqual(len(data), entry["bytes"])
            self.assertEqual(content_type, "image/png")
        icon = next(row for row in media["assets"] if row["alias"].endswith("_icon0000"))
        self.assertEqual(icon["cardFrame"], [24, 16, 112, 128])


if __name__ == "__main__":
    unittest.main()
