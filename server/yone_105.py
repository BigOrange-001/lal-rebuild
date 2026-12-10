"""永恩（Yone）：6★ 内置英雄，数据驱动技能 + 内置媒体。

- 普通技能：突进 → 三连斩 → 第三段眩晕 → 护盾 → 回撤 → 回身斩
- 队长技能：突进 → 拉拽 → 眩晕 → 范围追击
- 被动：暴击率翻倍、暴击伤害 -10%、普攻附带 35% 攻击力魔法伤害

战斗使用通用暴击字段与 effect-sequence 被动，回身斩播放专属风刃。
移植自 WitcherLeo/lal-rebuild 的 S8 分支（7c5c585）。
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

from mod_effects import compile_skill

AID = "A_1811_6"
NORMAL = "S_98618110_6"
CAPTAIN = "S_98618111_6"
PASSIVE = "S_98618113_6"
MEDIA = Path(__file__).resolve().parents[1] / "config/reconstruction/yone-media"


def _next_order(avatars):
    values = [int(row.get("tl", [0] * 10)[9]) for row in avatars.values()
              if len(row.get("tl", [])) > 9]
    return (max(values) if values else 0) + 1


def _skill(row_id, name, skill_pl, actions, policies, locks, targets, info, template, skill_up):
    return {
        "id": row_id,
        "name": name,
        "res": "S_621119_6",
        "pl": skill_pl,
        "skill": actions,
        "skillUp": skill_up,
        "info": info,
        "rankInfoTemplate": template,
        "actionTargetPolicies": policies,
        "actionTargetLocks": locks,
        "actionTargetGroups": [None] * len(actions),
        "actionTargetMaxTargets": targets,
    }


def apply_yone_105(document):
    cfg = document.get("cfg", document)
    if cfg.get("yone_105"):
        return document
    if AID in cfg["avatar"] or {NORMAL, CAPTAIN, PASSIVE} & cfg["skill"].keys():
        raise ValueError("Yone identity already exists")

    hero = copy.deepcopy(cfg["avatar"]["A_1119_6"])
    for key in ("nightbringerYasuo104", "dragonmancerKaisa104", "skin_revision_v2_104",
                "orange_ascension_104", "stat_profile"):
        hero.pop(key, None)
    hero.update(
        id=AID,
        name="永恩",
        res="MOD_YONE104",
        role="战士",
        hero_category_104="ordinary",
        voiceDisabled104=True,
        acquisitionDisabled=True,
        critRateMultiplier104=2.0,
        critDamageMultiplier104=0.9,
    )
    hero["tl"] = [1, 4, 1, 50, 99, 1, 150, 120, [], _next_order(cfg["avatar"]), 1]
    # 面板对齐黑夜亚索（A_1802_6）的 95%：Lv99 面板战力约 36.5 万 vs 39.4 万。
    hero["pl"] = [
        11850, 484, 2329, 95, 1018, 42, 884, 36, 250, 520,
        NORMAL, CAPTAIN, "E_008", PASSIVE,
    ]
    hero["skillup"] = hero["love"] = 600
    cfg["avatar"][AID] = hero

    normal = _skill(
        NORMAL, "狩猎之刃", [0, 2, 1500, 0, 0, 0],
        [
            # 用 move_to_target（盖伦/嘉文同款）而不是 move_to_target_lane：
            # 前者走 checkMove 的可见突进动画，后者是 reline 瞬移闪烁，
            # 会出现「原地打三下再滑一步」的观感。
            ["move_to_target", "enemy_lane_frontmost", 0, "FX60_GAREN_DASH"],
            ["damage", 0.86, 1, "FX_A_1119_PHYSICAL"],
            ["damage", 0.94, 1, "FX_A_1119_PHYSICAL"],
            ["damage", 1.17, 1, "FX_A_1119_PHYSICAL"],
            ["stun", 0.0, 1, 1, "FX60_SILENCE"],
            ["hp_shield", 0.125, 2, "FX60_SHIELD"],
            # move_self 正数是后撤：突进→三连斩→护盾→大幅回撤→远程追击。
            ["move_self", 700, "FX60_GAREN_DASH"],
            ["damage", 0.47, 2, "FX_YONE_VORTEX105"],
        ],
        ["enemy_lane_frontmost", None, None, None, None, "ally_self", None, "enemy_lane_all"],
        [None, 0, 0, 0, 0, None, None, None],
        [1, 1, 1, 1, 1, 1, 1, 3],
        "突进至本分路最前排敌人面前，连续斩击三次，分别造成86%、94%、117%攻击力物理伤害；"
        "第三段眩晕1回合。随后获得自身生命上限12.5%的护盾，持续2回合，并回撤700距离，"
        "对最多3名敌人追加47%攻击力魔法伤害。",
        "突进至本分路最前排敌人面前，连续斩击三次，分别造成{rank:1:1}、{rank:2:1}、{rank:3:1}"
        "攻击力物理伤害；第三段眩晕1回合。随后获得自身生命上限{rank:5:1}的护盾，"
        "持续2回合，并回撤700距离，对最多3名敌人追加{rank:7:1}攻击力魔法伤害。",
        [[1, 1, 0.057], [2, 1, 0.063], [3, 1, 0.078], [5, 1, 0.0083], [7, 1, 0.031]],
    )
    captain = _skill(
        CAPTAIN, "封命斩", [2, 3, 1500, 0, 0, 0],
        [
            ["move_to_target_lane", "enemy_lane_frontmost", 0, 0, "FX60_GAREN_DASH"],
            ["pull_group", 1.19, 1, 400, 100, "FX60_GAREN_R"],
            ["stun", 0.75, 1, 1, "FX60_SILENCE"],
            ["damage", 1.19, 1, "FX_A_1119_PHYSICAL"],
        ],
        ["enemy_lane_frontmost", "enemy_lane_all", "enemy_lane_all", "enemy_lane_all"],
        [None, None, None, None],
        [1, 3, 3, 3],
        "突进至本分路最前排敌人面前，将附近最多3名敌人向自身拉近最多400距离，造成119%攻击力物理伤害；"
        "随后眩晕1回合并追加75%攻击力物理伤害，最后再造成119%攻击力物理伤害。",
        "突进至本分路最前排敌人面前，将附近最多3名敌人向自身拉近最多400距离，造成{rank:1:1}"
        "攻击力物理伤害；随后眩晕1回合并追加{rank:2:1}攻击力物理伤害，最后再造成{rank:3:1}"
        "攻击力物理伤害。",
        [[1, 1, 0.083], [2, 1, 0.053], [3, 1, 0.083]],
    )
    passive_src = {
        "id": PASSIVE,
        "name": "猎人之道",
        "description": "暴击率翻倍，暴击伤害降低10%。普通攻击额外造成35%攻击力的魔法伤害。",
        "rankInfoTemplate": "暴击率翻倍，暴击伤害降低10%。普通攻击额外造成35%攻击力的魔法伤害。",
        "model": "effect-sequence-v1",
        "warmup": 0,
        "cooldown": 0,
        "range": 9999,
        "trigger": {"kind": "event", "event": "basic_attack", "relation": "enemy",
                    "unitType": "hero", "maxPerRound": 1, "allowChain": False},
        "actions": [{"type": "damage", "target": "event_target", "attackRatio": 0.4375,
                     "damageType": "magic", "effect": "builtin:effect/FX60_MAGIC"}],
        "maxLevel": 1,
    }
    passive = compile_skill(
        passive_src, PASSIVE,
        lambda ref, *_: ref.rsplit("/", 1)[-1] if ref else None,
    )
    passive["yone_passive_105"] = AID

    for skill in (normal, captain, passive):
        cfg["skill"][skill["id"]] = skill
    # 客户端用专属标记播放风刃旋风（素材 MOD_YONE_VORTEX105_0..3）。
    cfg.setdefault("effect", {})["FX_YONE_VORTEX105"] = {}

    media = json.loads((MEDIA / "manifest.json").read_text("utf-8"))
    cfg["yone_105"] = {
        "id": AID,
        "skills": [NORMAL, CAPTAIN, PASSIVE],
        "media": media,
        "critRateMultiplier104": 2.0,
        "critDamageMultiplier104": 0.9,
    }
    return document


def attach_yone_media_105(document):
    """把永恩素材登记进内置素材清单。

    必须在 apply_orange_ascension_104 之后调用：该层会整体替换
    builtin_assets_104 与 mod_runtime.assets，早于它的追加会被覆盖，
    客户端就找不到 MOD_YONE104 / MOD_YONE104_icon0000。
    """
    cfg = document.get("cfg", document)
    media = (cfg.get("yone_105") or {}).get("media")
    if not media:
        return document
    for key in ("builtin_assets_104", "mod_runtime"):
        assets = cfg.setdefault(key, {}).setdefault("assets", [])
        aliases = {row["alias"] for row in assets}
        assets.extend(copy.deepcopy(row) for row in media["assets"] if row["alias"] not in aliases)
    return document


def builtin_asset(cfg, content_digest, path):
    manifest = cfg.get("yone_105", {}).get("media", {})
    if not manifest or content_digest != manifest.get("digest"):
        return None
    entry = next((row for row in manifest.get("assets", []) if row.get("path") == path), None)
    if entry is None:
        raise ValueError("Unknown Yone asset")
    file = (MEDIA / path).resolve()
    if not file.is_relative_to(MEDIA.resolve()):
        raise ValueError("Invalid Yone asset path")
    data = file.read_bytes()
    if hashlib.sha256(data).hexdigest() != entry["sha256"]:
        raise ValueError("Yone asset hash mismatch")
    return data, "image/png"
