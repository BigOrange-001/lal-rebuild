"""Late-added skins share the existing roster snapshots and equipment rules."""
from __future__ import annotations
import copy
import json
from pathlib import Path

PLAN = Path(__file__).resolve().parents[1] / 'config/reconstruction/new-skin-bonds-1.0.4.json'


def apply_new_skin_bonds_104(document):
    cfg = document.get('cfg', document)
    simple = cfg['system_simple']
    if simple.get('new_skin_bonds_104'):
        return document
    # Reconstruction builders deliberately disable the base bond passes when
    # generating their input catalogues. Do not re-enable dependent bonds there.
    if simple.get('bonds_schema') != '1.0.4' or not simple.get('equipment_bonds_schema_104'):
        return document
    plan = json.loads(PLAN.read_text('utf8'))
    skins = set(simple['skin_hero_ids'])
    definitions = simple['bonds_104']
    for bond in copy.deepcopy(plan['bonds']):
        if set(bond['families']) != set(bond['benefits']):
            raise ValueError('New skin bond membership mismatch')
        orange_ids = {family + '_6' for family in bond['families']}
        if not orange_ids <= cfg['avatar'].keys() or not orange_ids & skins:
            raise ValueError('New skin bonds require valid heroes and at least one six-star skin')
        if any(row['id'] == bond['id'] for row in definitions):
            raise ValueError('Duplicate new skin bond ID')
        bond['minimum_quality'] = {family: 6 for family in bond['families']}
        # The late overlay applies stats and battle mechanics directly. Its
        # bonds have no rows in the prebuilt skill-variant combination table.
        bond['runtime_only'] = True
        definitions.append(bond)
    equipment = simple['equipment_bonds_104']
    from equipment_rebinding_105 import rebind_new_skins, validate_bindings
    rebind_new_skins(cfg,plan['equipment'])
    for aid, rows in plan['equipment'].items():
        if equipment.get(aid) or len(rows) != 2:
            raise ValueError('New skins need exactly two new equipment affinities')
        if len({cfg['equip'][r['equipment']]['slot'] for r in rows}) != 2:
            raise ValueError('New skin equipment affinities must be wearable together')
        equipment[aid] = copy.deepcopy(rows)
    notes = {
        'S_98618010_6': '龙影夜刃羁绊激活时，每发命中额外施加52.8%破甲，持续1回合。',
        'S_98618013_6': '',
        'S_98618021_6': '异界剑盟羁绊激活时，本技能伤害提升19.2%，并且可以在被沉默时释放。',
        'S_98618023_6': '龙影夜刃羁绊激活时，暴击附加伤害提高至59%。',
        'S_98618063_6': '极境双冠激活时，每回合换路响应上限增至3次，原分路双防延长至3回合。\n穿戴影刃战靴时，猎空信标引爆的同路友军回复量提高至10%最大生命＋55%攻击。',
        'S_9863500_6': '穿戴圣光双枪时，治疗与物理伤害系数各提高15%。',
        'S_9863501_6': '涤魂双枪激活时，所需普攻次数由8次降至6次。',
        'S_9863503_6': '涤魂双枪激活时，开战即与本路最近友军结成初始魂契（优先卢锡安）。',
        'S_98612250_6': '哥谭狂宴激活时，不可驱散受疗降低持续时间延长至2回合。',
        'S_98612251_6': '哥谭狂宴激活时，自爆蝙蝠继承面板属性提高至65%。',
        'S_98612253_6': '穿戴小丑面具时，回合开始获得的护盾量提高至26%最大生命。',
        'S_98618070_6': '暗裔裂界激活时，引导开始额外获得1层净化（共2层）。\n穿戴虚空吊坠时，每层至高裁决印记引爆的已损生命真实伤害提高至15%。',
        'S_98618073_6': '暗裔裂界激活时，虹烬觉醒持续时间延长至3回合。',
        'S_98618050_6': '冠军野王激活时，奖杯存续延长至6回合，且金色的雨额外赋予友方冠军-卡密尔15%力量（1回合）。',
        'S_98618053_6': '穿戴王者战衣时，触发的护盾量提高至65%最大生命。',
        'S_98618041_6': '深海鲸宴激活时，鲸鲸行动存续次数延长至4次。',
    }
    for aid, note in (
        ('A_1136_6', '涤魂双枪激活时，第二枪伤害提高至100%攻击力；同路存在友方赛娜时，双枪两发均额外获得1500点暴击。'),
        ('A_1128_6', '哥谭狂宴激活时，匕首伤害提高至210%攻击力，触发时自身获得10%最大生命护盾（1回合，每回合最多2次）。'),
        ('A_1113_6', '暗裔裂界激活时，备好周期缩短为每第2次普攻或施放主动技能。'),
        ('A_1052_6', '深海鲸宴激活时，海石撕裂持续伤害提高至每回合80%攻击力。'),
        ('A_1138_6', '深海鲸宴激活时，灰血回复转化率提高至65%。'),
    ):
        pl = cfg['avatar'][aid]['pl']
        if len(pl) <= 13 or not pl[13]:
            continue
        sid = pl[13]
        notes[sid] = note
        for binding in simple.get('bond_skill_variants_104', {}).get(aid, {}).values():
            variant = binding.get(sid)
            if variant:
                notes[variant] = note
        for variant in simple.get('equipment_skill_variants_104', {}).get(aid, {}).get(sid, {}).values():
            notes[variant] = note
    ashe_pl = cfg['avatar']['A_1202_6']['pl']
    ashe_passive = ashe_pl[13] if len(ashe_pl) > 13 else None
    if ashe_passive:
        ashe_variants = simple['equipment_skill_variants_104'].get('A_1202_6', {}).get(ashe_passive, {})
        for sid in (ashe_passive, *ashe_variants.values()):
            notes[sid] = '凛冬怒火激活时，极地追击的叠层上限增加2层。'
    for q in (5, 6):
        notes[f'S_98618030_{q}'] = (
            '蛮易信三兄弟激活时，伤害系数提高48%，对召唤物造成2.6倍伤害。'
            '狂怒恶魔激活时，命中存活目标后施加2回合诅咒。')
        notes[f'S_98618033_{q}'] = (
            f'穿戴无尽之刃时，普攻伤害系数提高至{316 if q == 5 else 256}%攻击力。'
            '凛冬怒火激活时，怒气获取量和各来源的获取限额提高80%，总上限仍为100。')
    for sid, note in notes.items():
        if note and sid in cfg['skill']:
            row = cfg['skill'][sid]
            row['info'] += '\n' + note
            row['rankInfoTemplate'] += '\n' + note
    cfg['equipment_bonds_104']['heroes'] = len(equipment)
    cfg['equipment_bonds_104']['stats'] = sum(
        row['kind'] == 'stats' for rows in plan['equipment'].values() for row in rows)
    simple['new_skin_bonds_104'] = plan['schema']
    validate_bindings(cfg)
    return document


def mechanic_value(cfg, unit, key, default=0):
    family = str(unit.get('aid', '')).split('|')[0].rsplit('_', 1)[0]
    active = set(unit.get('bonds_104') or [])
    value = default
    for bond in cfg.get('system_simple', {}).get('bonds_104', []):
        if bond['id'] in active:
            candidate = bond['benefits'].get(family, {}).get('mechanics', {}).get(key)
            if candidate is not None:
                value = max(value, candidate)
    return value


def equipment_mechanic_value(cfg, unit, key, default=0):
    from equipment_bonds_104 import equipped_bonds
    aid = str(unit.get('aid', '')).split('|')[0]
    value = default
    for row in equipped_bonds(cfg, aid, unit.get('equipment_bonds_104') or ()):
        candidate = row.get('mechanics', {}).get(key)
        if candidate is not None:
            value = max(value, candidate)
    return value
