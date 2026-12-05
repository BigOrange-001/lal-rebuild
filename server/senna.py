"""Built-in six-star Senna, her artwork, and native skills."""
import copy
import hashlib
import json
from pathlib import Path

AID = "A_1144_6"
MEDIA = Path(__file__).resolve().parents[1] / "config/reconstruction/senna-media"
NORMAL = "S_9863500_6"
CAPTAIN = "S_9863501_6"
PASSIVE = "S_9863503_6"
SKILLS = (NORMAL, CAPTAIN, PASSIVE)


def register_skills(cfg):
    rows = [
        (NORMAL, "透魂圣光", "beam", 1, 2, [.9, 1.35],
         "向本路射出一道圣光。\n"
         "治疗自身及前方友军，治疗量为赛娜攻击力的{rank:0:4}。\n"
         "本路敌人各受到{rank:0:5}攻击力的物理伤害。\n\n"
         "与最近的友军结成魂契，持续至下次施放。"),
        (CAPTAIN, "破晓天光", "dawn", 0, 3, [],
         "普攻累计8次且冷却就绪时自动施放，\n"
         "随后清空普攻计数。\n\n"
         "清除自身所有通用负面状态，获得1次净化。\n"
         "全体友军获得护盾，持续2回合。\n"
         "护盾量为赛娜攻击力的125%。\n"
         "每层赦魂使护盾倍率提高5个百分点。\n\n"
         "对全体敌人造成200%攻击力的物理伤害。\n"
         "每击杀一名敌人，获得1层赦魂。"),
        (PASSIVE, "赦魂", "soul", 0, 0, [],
         "普攻或集火命中时，获得1层赦魂。\n"
         "本路友军普攻时，优先尝试魂契追击。\n"
         "魂契未触发且友军普攻命中时，发动协攻。")
    ]
    for sid, name, kind, warmup, cooldown, values, desc in rows:
        if sid in cfg["skill"]:
            raise ValueError("Duplicate Senna skill " + sid)
        cfg["skill"][sid] = dict(id=sid, name=name, res="S_9004_6",
            info=desc.replace("{rank:0:4}", "90%").replace("{rank:0:5}", "135%"),
            rankInfoTemplate=desc, pl=[warmup, cooldown, 3001, 0, 0, 1],
            skill=[["manual_ability", "senna_" + kind, 1, "", *values]],
            skillUp=[[0, 4, .1], [0, 5, .15]] if sid == NORMAL else None,
            calibration_104=True, actionTargetPolicies=["ally_self"], actionTargetMaxTargets=[1])
    soul = ["赦魂", "每层攻击力+5%、暴击+200、射程+25。\n各层加算，持续整场战斗，层数无上限。"]
    assist = ["协攻", "普攻同一目标，每回合最多2次。"]
    bond = ["魂契", "契约友军普攻赛娜射程内的目标时，赛娜追加普攻。双方各恢复此次追击实际伤害80%的生命。魂契追击不限次数。"]
    cfg["skill"][PASSIVE]["tipNotes105"] = [soul, assist, bond]
    cfg["skill"][NORMAL]["tipNotes105"] = [bond]
    cfg["skill"][CAPTAIN]["tipNotes105"] = [soul]
    cfg["skill"][PASSIVE]["tipTerms105"] = {"赦魂": 0x86EBDA, "魂契": 0xFFD582, "协攻": 0x8BCBFF}


def register(cfg):
    if AID in cfg["avatar"]:
        raise ValueError("Duplicate Senna hero " + AID)
    register_skills(cfg)
    # Keep the authored orange card panel and growth used by the original project.
    reference = cfg["avatar"]["A_1136_6"]
    traits = list(reference["tl"])
    traits[0:4] = [1, 2, 1, 50]
    traits[8] = []
    traits[9] = 1 + max(r["tl"][9] for aid, r in cfg["avatar"].items() if aid.startswith("A_1"))
    hero = dict(id=AID, name="赛娜", res="MOD_SENNA_6", role="射手",
                info="远程物理射手。收集赦魂强化普攻，与同路友军协同射击，并以破晓天光庇护全队。",
                tl=traits, pl=[15180.56, 619.61, 2008.7, 81.99, 859.16, 35.07, 900.35, 36.75,
                               350, 850, NORMAL, CAPTAIN, "E_008", PASSIVE],
                skillup=600, love=600, skill_diff=0, stat_profile=reference["stat_profile"],
                ranged_skill=True, modUnitType="hero", voiceDisabled104=True,
                tipTerms105=dict(cfg["skill"][PASSIVE]["tipTerms105"]))
    cfg["avatar"][AID] = hero
    for pool in ("advanced", "vip"):
        cards = cfg["summon_calibration"]["pools"][pool]["qualities"]["orange"]["cards"]
        ordinary = next(card for card in cards if card["id"] == reference["id"])
        cards.append(dict(ordinary, id=AID, name=hero["name"]))
        if pool == "vip":
            cfg["ploy_system_simple"]["extract_avatar"]["activity_pool"].append(
                dict(kind="avatar", aid=AID, weight=ordinary["weight"]))

    media = json.loads((MEDIA / "manifest.json").read_text("utf8"))
    cfg["builtin_assets_104"]["assets"].extend(copy.deepcopy(media["assets"]))
    cfg["mod_runtime"]["assets"].extend(copy.deepcopy(media["assets"]))
    cfg["senna"] = {"id": AID, "media": media}


def builtin_asset(cfg, digest, path):
    media = cfg.get("senna", {}).get("media", {})
    if digest != media.get("digest"):
        return None
    entry = next((row for row in media["assets"] if row["path"] == path), None)
    if entry is None:
        raise ValueError("Unknown Senna asset")
    data = (MEDIA / entry["path"]).read_bytes()
    if hashlib.sha256(data).hexdigest() != entry["sha256"]:
        raise ValueError("Senna asset checksum mismatch")
    return data, "image/png"
