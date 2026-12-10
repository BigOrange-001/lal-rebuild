"""永恩（A_1811_6）配置、技能、被动、暴击倍率与内置媒体回归。"""
import copy
import unittest
from unittest.mock import patch
from pathlib import Path

from battle_engine import base_unit
from gateway import load_game_config
from manual_ability_sim import SkillCompleteBattle
from mod_policy import CHANNELS, channel_enabled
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

    def battle(self, leader=False):
        owner = self.unit(AID, 1, 2400, leader)
        enemies = [self.unit("A_1001_6", 2, 1400 - i * 300) for i in range(3)]
        battle = SkillCompleteBattle([owner], enemies, config=self.cfg, trace_abilities=True)
        return battle, battle.a[0], battle.b

    def test_config_identity_skills_and_idempotency(self):
        hero = self.cfg["avatar"][AID]
        self.assertEqual((hero["name"], hero["role"], hero["res"]), ("永恩", "战士", "MOD_YONE104"))
        self.assertEqual((hero["critRateMultiplier104"], hero["critDamageMultiplier104"]), (2.0, 0.9))
        self.assertTrue(hero["voiceDisabled104"])
        self.assertEqual(hero["pl"][10:14], [NORMAL, CAPTAIN, "E_008", PASSIVE])
        self.assertEqual(self.cfg["skill"][NORMAL]["pl"][:2], [0, 2])
        self.assertEqual(self.cfg["skill"][CAPTAIN]["pl"][:2], [2, 3])
        self.assertEqual(self.cfg["skill"][PASSIVE]["modCondition"]["event"], "basic_attack")
        self.assertEqual(self.cfg["skill"][PASSIVE]["modCondition"]["relation"], "enemy")
        # 获取渠道按用户要求暂不接入，先确认没有被顺手塞进卡池。
        for pool in ("normal", "advanced", "vip"):
            cards = self.cfg.get("summon_calibration", {}).get("pools", {}).get(pool, {}).get(
                "qualities", {}).get("orange", {}).get("cards", [])
            self.assertFalse(any(card.get("id") == AID for card in cards))
        self.assertEqual(self.cfg["avatar"]["A_1144_6"]["name"], "赛娜")
        for channel in CHANNELS:
            if channel.startswith("acquisition."):
                self.assertFalse(channel_enabled(self.cfg, AID, channel))
        self.assertTrue(channel_enabled(self.cfg, AID, "usage.destiny"))
        fresh = copy.deepcopy(self.cfg)
        apply_yone_105(fresh)
        attach_yone_media_105(fresh)
        self.assertEqual(fresh, self.cfg)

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
        self.assertGreater(losses[0], losses[1])
        self.assertGreater(losses[1], 0)
        self.assertEqual(battle._buff(enemies[0], "stun").round, 1)
        self.assertEqual(owner["_skill_cd_leader"], 3)
        # 拉拽应把后排向永恩方向拉近，而不是只结算最前排。
        self.assertGreater(enemies[1]["pos"], 1100)
        self.assertGreater(enemies[2]["pos"], 800)

    def test_passive_basic_attack_adds_magic_damage(self):
        battle, owner, enemies = self.battle()
        battle.rng.get_random = lambda *args: 99
        battle._basic_attack(owner, enemies[0])
        with_passive = 100000 - enemies[0]["hp"]
        battle2, owner2, enemies2 = self.battle()
        owner2["skillB"] = None
        battle2.rng.get_random = lambda *args: 99
        battle2._basic_attack(owner2, enemies2[0])
        without_passive = 100000 - enemies2[0]["hp"]
        self.assertGreater(with_passive, without_passive)
        # 被动按配置倍率造成额外魔法伤害；平衡层会把 35% 缩放到当前展示值。
        ratio = float(self.cfg["skill"][PASSIVE]["skill"][0][5])
        self.assertGreater(ratio, 0)
        self.assertGreater(with_passive - without_passive, 0)

    def test_crit_rate_doubled_and_crit_damage_reduced(self):
        battle, owner, enemies = self.battle()
        enemy = enemies[0]
        owner["new_4attrs"]["crit"] = 100
        self.assertEqual(battle._get_crit(owner), 100)
        with patch("battle_engine.crit_chance", return_value=0) as chance:
            battle._roll_attack(owner, enemy, guaranteed_hit=True)
        self.assertEqual(chance.call_args.args[0], 200)
        # 强制暴击后，0.9 的暴击伤害倍率应恰好作用在最终暴击倍数上。
        owner["new_4attrs"]["crit"] = 1000000
        enemy["new_4attrs"]["tough"] = 0
        battle.rng.get_random = lambda *args: 0
        reduced = battle._roll_attack(owner, enemy)
        owner["critDamageMultiplier104"] = 1
        normal = battle._roll_attack(owner, enemy)
        self.assertAlmostEqual(reduced / normal, 0.9, places=6)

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
