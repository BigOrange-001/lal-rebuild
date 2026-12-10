"""永恩四条 6★ 羁绊：纯数值型（攻击/生命/技能伤害），不做额外战斗机制。

- 风起双刃（永恩 + 亚索）：双方攻击 +10%、技能伤害 +10%；永恩第三段斩击转真实伤害
- 永夜双刃（永恩 + 黑夜亚索）：双方攻击 +12%；双方队长技能准备回合变 0，起手放大招
- 阴阳摄魂（永恩 + 阿狸）：永恩第一段斩击转真实伤害；双方攻击/技能伤害提升
- 三刃断罪（永恩 + 亚索 + 剑姬）：三人攻击 +12%、技能伤害 +12%；永恩队长斩击转真实伤害

数值都落在 `benefits.stats` / `flat_by_quality` / `skill_rate` 和技能行的系数上，
不新增动作、不挂 buff、不做破防/合击/重放/吸血等机制。
"""
from __future__ import annotations

import copy
import hashlib
import itertools
import math
import json
from pathlib import Path

from bonds_104 import _scale_skill, extend_action_metadata
from hero_iteration_103 import _render_base_info
from yone_105 import AID, CAPTAIN, NORMAL

PLAN = Path(__file__).resolve().parents[1] / "config/reconstruction/yone-bonds-1.0.5.json"
SLOTS = ((10, "skill"), (11, "leader_skill"))


def _variant_id(aid, key, slot):
    return "S_7" + str(int(hashlib.sha256(f"{aid}:{key}:{slot}".encode()).hexdigest()[:12], 16)) + "_" + aid.rsplit("_", 1)[1]


def _twists(bonds, family):
    """汇总本家族在该羁绊组合下的纯数值改写：真伤段与队长准备回合。"""
    normal_true, captain_true, prep_zero, lines = set(), set(), False, []
    for bond in bonds:
        spec = (bond.get("numeric") or {}).get(family) or {}
        normal_true.update(int(i) for i in spec.get("normal_true_actions", ()))
        captain_true.update(int(i) for i in spec.get("captain_true_actions", ()))
        prep_zero = prep_zero or bool(spec.get("prep_zero"))
    for bond in bonds:
        info = (bond.get("numeric") or {}).get("info")
        if info:
            lines.append(info)
    return {"skill": normal_true, "leader_skill": captain_true,
            "prep_zero": prep_zero, "info": lines}


def _to_true_damage(row, indexes):
    """把指定的 damage 动作改成 true_damage，系数与特效保持不变。"""
    changed = False
    for index in sorted(indexes):
        if index >= len(row.get("skill", [])):
            continue
        action = row["skill"][index]
        if action and action[0] == "damage":
            row["skill"][index] = ["true_damage", action[1], action[3]]
            changed = True
    return changed


def _annotate(row, lines):
    if not lines:
        return
    note = "\n".join(lines)
    row["info"] = (row.get("info", "") + "\n" + note).strip("\n")
    if row.get("rankInfoTemplate"):
        row["rankInfoTemplate"] = row["rankInfoTemplate"] + "\n" + note


def _build_variants(cfg, aid, hero, key, yone_bonds, existing):
    family = aid.rsplit("_", 1)[0]
    factor = math.prod(1 + bond["benefits"][family].get("skill_rate", 0) for bond in yone_bonds)
    twists = _twists(yone_bonds, family)
    replacements = dict(existing)
    for slot, field in SLOTS:
        source_id = existing.get(field, hero["pl"][slot])
        source = cfg["skill"].get(source_id)
        if not source:
            continue
        manual = any(action and action[0] == "manual_ability" for action in source.get("skill", []))
        row = copy.deepcopy(source)
        changed = False
        if not manual and factor != 1:
            row = _scale_skill(row, factor)
            changed = True
        if not manual:
            changed = _to_true_damage(row, twists[field]) or changed
        if twists["prep_zero"] and field == "leader_skill":
            row["pl"][0] = 0
            changed = True
        if not changed:
            continue
        _annotate(row, twists["info"])
        if aid == AID:
            _render_base_info(row)
        sid = _variant_id(aid, key, slot)
        if sid in cfg["skill"]:
            raise ValueError("Yone bond skill ID collision: " + sid)
        extend_action_metadata(row)
        row["id"] = sid
        row["equipment_source_skill_104"] = source.get("equipment_source_skill_104") or hero["pl"][slot]
        row["bond_power_rate_104"] = source.get("bond_power_rate_104", 1) * factor
        cfg["skill"][sid] = row
        replacements[field] = sid
    return replacements


def apply_yone_bonds_105(document):
    cfg = document.get("cfg", document)
    simple = cfg["system_simple"]
    if simple.get("yone_bonds_105"):
        return document
    plan = json.loads(PLAN.read_text("utf-8"))
    definitions = simple.setdefault("bonds_104", [])
    existing = {row["id"] for row in definitions}
    for bond in plan["bonds"]:
        if bond["id"] in existing:
            raise ValueError("Duplicate Yone bond ID: " + bond["id"])
        if set(bond["families"]) != set(bond["benefits"]):
            raise ValueError("Yone bond membership mismatch: " + bond["id"])
        for family in bond["families"]:
            if f"{family}_6" not in cfg["avatar"]:
                raise ValueError("Yone bond requires six-star identity: " + family)
        bond["minimum_quality"] = {family: 6 for family in bond["families"]}
        definitions.append(copy.deepcopy(bond))

    variants = simple.setdefault("bond_skill_variants_104", {})
    sources = simple.setdefault("bond_skill_sources_104", {})
    families = sorted({family for bond in plan["bonds"] for family in bond["families"]})
    for family in families:
        aid = f"{family}_6"
        hero = cfg["avatar"][aid]
        prior = variants.setdefault(aid, {})
        hero_sources = sources.setdefault(aid, {})
        for slot, field in SLOTS:
            hero_sources.setdefault(field, hero["pl"][slot])
        related = [bond for bond in plan["bonds"] if family in bond["families"]]
        # Keep existing skill changes (including passive changes) when a team
        # satisfies an old bond as well as one of Yone's.
        base_variants = {"": {}, **prior}
        for count in range(1, len(related) + 1):
            for selected in itertools.combinations(related, count):
                additions = {bond["id"] for bond in selected}
                for base_key, existing in base_variants.items():
                    ids = set(base_key.split("|")) - {""}
                    key = "|".join(sorted(ids | additions))
                    replacements = _build_variants(cfg, aid, hero, key, selected, existing)
                    if replacements:
                        prior[key] = replacements
    for sid in (NORMAL, CAPTAIN):
        _render_base_info(cfg["skill"][sid])
    simple["yone_bonds_105"] = plan["schema"]
    return document
