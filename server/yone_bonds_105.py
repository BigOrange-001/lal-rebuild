"""永恩四条 6★ 羁绊：纯数值型（攻击/生命/技能伤害），不做额外战斗机制。

- 风起双刃（永恩 + 亚索）：双方攻击 +10%、技能伤害 +10%；永恩第三段斩击转真实伤害
- 永夜双刃（永恩 + 黑夜亚索）：双方攻击 +12%；双方队长技能准备回合变 0，起手放大招
- 阴阳摄魂（永恩 + 阿狸）：永恩第一段斩击转真实伤害；双方攻击/技能伤害提升
- 三刃断罪（永恩 + 亚索 + 剑姬）：三人攻击 +12%、技能伤害 +12%；永恩队长斩击转真实伤害

数值都落在 `benefits.stats` / `skill_rate` 和技能行的系数上，
不新增动作、不挂 buff、不做破防/合击/重放/吸血等机制。
"""
from __future__ import annotations

import copy
import hashlib
import itertools
import json
import math
from pathlib import Path

from bonds_104 import _scale_skill, extend_action_metadata
from captain_strength import _update_growth, _update_text
from hero_iteration_103 import _render_base_info
from skill_balance_overlay import _get, _pct
from yone_105 import CAPTAIN, NORMAL

PLAN = Path(__file__).resolve().parents[1] / "config/reconstruction/yone-bonds-1.0.5.json"
SLOTS = ((10, "skill"), (11, "leader_skill"))
MANUAL_DAMAGE_FIELDS = {
    "six_ahri_c": (4, 5),
    "six_next_riven_n": (4, 5, 6),
    "six_next_riven_c": (4, 5),
}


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


def _scale_manual_damage(row, factor):
    """Scale the authored hit coefficients with their rank growth."""
    scaled, unchanged, changes = set(), set(), {}
    for index, action in enumerate(row["skill"]):
        damage_fields = MANUAL_DAMAGE_FIELDS.get(action[1], ()) if action[0] == "manual_ability" else ()
        for position, value in enumerate(action):
            if position in damage_fields:
                action[position] = value * factor
                changes.setdefault(_pct(value), set()).add(_pct(action[position]))
                scaled.add((index, position))
            elif type(value) in (int, float):
                unchanged.add(_pct(value))
    _update_growth(row, scaled, factor)
    _update_text(row, changes, unchanged)


def _apply_skill_bond(source, field, factor, twists):
    row = copy.deepcopy(source)
    changed = False
    if factor != 1:
        if any(action and action[0] == "manual_ability" for action in row["skill"]):
            _scale_manual_damage(row, factor)
        else:
            row = _scale_skill(source, factor)
        changed = True
    changed = _to_true_damage(row, twists[field]) or changed
    if twists["prep_zero"] and field == "leader_skill":
        row["pl"][0] = 0
        changed = True
    if not changed:
        return None
    for magnitude in row.get("rankGrowth104", {}).get("magnitudes", ()):
        index, path = magnitude[:2]
        value = _get(row["skill"][index], path)
        magnitude[2:] = [value, value * 2]
    _annotate(row, twists["info"])
    _render_base_info(row)
    row["bond_power_rate_104"] = source.get("bond_power_rate_104", 1) * factor
    return row


def _store_variant(cfg, sid, row, base_sid):
    if sid in cfg["skill"]:
        raise ValueError("Yone bond skill ID collision: " + sid)
    _bind_variant(row, sid, base_sid)
    cfg["skill"][sid] = row


def _bind_variant(row, sid, base_sid):
    extend_action_metadata(row)
    row["id"] = sid
    row["equipment_source_skill_104"] = row.get("equipment_source_skill_104") or base_sid
    for field in ("manualClonePolicy", "manualSummonPolicy"):
        if isinstance(row.get(field), dict):
            row[field]["skillId"] = sid


def compose_form_variants(cfg, hero, form):
    """Keep the chosen form when a numeric bond changes the resolved skill ID.

    Use the already specialized equipment row as the source. Applying the bond
    last matches _build_variants, including rank growth and true damage.
    """
    overrides = form.get('skillOverrides')
    if not overrides:
        return
    simple = cfg['system_simple']
    aid = hero['id']
    family = aid.rsplit('_', 1)[0]
    equipment = simple.get('equipment_skill_variants_104', {}).get(aid, {})
    variants = simple.get('bond_skill_variants_104', {}).get(aid, {})
    definitions = {b['id']: b for b in simple['bonds_104']}
    for key, replacements in variants.items():
        if not replacements:
            continue
        bonds = [definitions[bid] for bid in key.split('|')]
        factor = math.prod(1 + b['benefits'][family].get('skill_rate', 0) for b in bonds)
        twists = _twists(bonds, family)
        for slot, field in SLOTS:
            base = hero['pl'][slot]
            sid = replacements.get(field)
            if not sid or base not in overrides or sid == base:
                continue
            sources = equipment.get(base, {})
            pairs = [(base, sid)]
            pairs.extend((sources[gear], equipped)
                         for gear, equipped in equipment.get(sid, {}).items())
            for source, dest in pairs:
                private = overrides[source]
                # Removed/reordered actions must not convert an unrelated hit.
                indices = private.get('formActionIndices', range(len(private['skill'])))
                converted = {i for i, original in enumerate(indices)
                             if original in twists[field] and private['skill'][i][0] == 'damage'}
                row = _apply_skill_bond(private, field, factor, {**twists, field: converted})
                if row is None:
                    row = copy.deepcopy(private)
                if converted and row.get('formInfo'):
                    for index in converted:
                        hit = '{rank:' + str(index) + ':1}'
                        row['formInfo'] = row['formInfo'].replace(hit+'物理伤害', hit+'真实伤害')
                _bind_variant(row, dest, base)
                overrides[dest] = row


def _build_variants(cfg, aid, hero, key, yone_bonds, existing):
    family = aid.rsplit("_", 1)[0]
    factor = math.prod(1 + bond["benefits"][family].get("skill_rate", 0) for bond in yone_bonds)
    twists = _twists(yone_bonds, family)
    equipment = cfg["system_simple"].get("equipment_skill_variants_104", {}).get(aid, {})
    replacements = dict(existing)
    for slot, field in SLOTS:
        base_sid = hero["pl"][slot]
        source_id = existing.get(field, base_sid)
        source = cfg["skill"].get(source_id)
        if not source:
            continue
        row = _apply_skill_bond(source, field, factor, twists)
        if row is None:
            continue
        sid = _variant_id(aid, key, slot)
        _store_variant(cfg, sid, row, base_sid)
        replacements[field] = sid
        # Reuse the resolved equipment components of this exact source,
        # including any variant from an older bond active in the same team.
        for equipment_key, equipped_id in equipment.get(source_id, {}).items():
            equipped = _apply_skill_bond(cfg["skill"][equipped_id], field, factor, twists)
            digest = hashlib.sha256(f"{aid}:{sid}:{equipment_key}".encode()).hexdigest()
            equipped_sid = f"S_96{int(digest[:12], 16)}_6"
            _store_variant(cfg, equipped_sid, equipped, base_sid)
            equipment.setdefault(sid, {})[equipment_key] = equipped_sid
            cfg["equipment_bonds_104"]["skills"].append(equipped_sid)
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
