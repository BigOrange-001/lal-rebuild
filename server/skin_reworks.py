"""Final six-star skin skills and their native action coefficients."""
from copy import deepcopy

from hero_mechanic_terms_105 import TERMS
from skill_rank_growth_104 import SCHEMA

SLOTS = ('skill', 'leader_skill', 'skillB')
RANGES = {1209: 850, 1211: 1800, 1215: 350, 1210: 420, 1097: 350, 1216: 850, 1140: 350, 1201: 350}

# Name, initial cooldown, normal cooldown, coefficients, text.
KITS = {
    1209: (
        ('胡萝卜急射', 0, 1, (.45, .15), '550距离内有敌人时后跃450距离，获得20个百分点闪避1回合。对本路攻击最高的敌人连射3镖，每镖造成45%至90%攻击魔伤并施加中毒2回合，每回合15%至30%攻击魔伤。第3镖命中使目标下次普攻必定落空，持续1回合。'),
        ('兔影火力', 1, 3, (.95, 1.30), '本路友军获得1层净化、15个百分点闪避和20%力量，增益持续2回合。向本路生命比例最低的敌人连续射击6次，每镖造成95%攻击魔伤，同一目标每命中3镖额外造成130%攻击真伤。'),
        ('狡兔反击', 0, 0, (.95, .55), '本路友军闪避或敌方攻击落空时，无视距离向攻击者发射2镖，每镖必中并造成95%攻击魔伤，为该友军回复55%自身攻击生命。每个全局回合最多触发3次。本路友军（含提莫）每次主动位移至少300距离后，提莫下次普攻多射1镖，最多叠加3镖。'),
    ),
    1211: (
        ('通缉射击', 0, 1, (.95,), '850距离内有敌人时后跃550距离。射击本路攻击最高的敌人，造成95%至190%攻击物伤并定身1回合，通缉2回合，全场最多2个。友军攻击通缉目标时无视35%物防且暴击率提高15个百分点。随后号令本路友军集火一次。'),
        ('落日处决', 1, 3, (5.2,), '必中射击全场生命比例最低的通缉目标，无通缉时选择全场生命比例最低的敌方英雄，造成520%攻击物伤。对持盾目标提高35%伤害，对生命低于40%、定身或眩晕的目标额外提高30%。目标本回合阵亡时，全队回复90%自身攻击生命并获得20%力量2回合，本技能冷却缩短1回合。'),
        ('精准追猎', 0, 0, (2.15,), '对距离超过1000的敌人伤害提高20%。累计普攻或施放小技能3次，或通缉目标受到集火、强制位移时，无视距离追加215%攻击物伤，对通缉目标必定暴击。集火与位移每个全局回合合计最多触发2次。'),
    ),
    1215: (
        ('天音回响', 0, 1, (.65, .90), '音波对本路最前方敌人造成65%至130%攻击物伤，随后突进追击造成90%至180%攻击物伤，按目标已损生命比例最多提高40%，命中后击退300距离。'),
        ('神龙摆尾', 2, 3, (4.8, 2.2), '突进踢击本路最前方敌人，含召唤物，可被闪避。距底线不超过200距离的目标被直接移出战场，无视护盾、神佑、免死与复活，不触发受击或阵亡效果。其余目标受到480%攻击物伤、眩晕1回合并被击退800距离，沿途400范围内的其他敌人受到220%攻击物伤并眩晕1回合。命中后自身后退500距离。'),
        ('金钟护体', 0, 0, (.08, 1.30, 1.40), '开战及施放主动技能后，为自身和本路生命比例最低的另一名友军提供8%自身最大生命加130%攻击的护盾2回合。独自作战时自身护盾提高50%。施放主动技能后，下次普攻追加140%攻击物伤并获得35%吸血。'),
    ),
    1210: (
        ('折翼舞步', 0, 1, (.45, .80, .04, .85), '先获得4%至8%自身最大生命加85%至170%攻击的护盾2回合。突进至本路阵线前，斩击最前方敌人及其后方450范围内的敌人三次。前两次各造成45%至90%攻击物伤并叠加15%破甲，最多30%，持续2回合。第三次造成80%至160%攻击物伤并眩晕1回合。'),
        ('月兔终幕', 1, 3, (2.4, 3.8, .18), '净化自身，获得35%力量、3000暴击和18%自身最大生命的护盾2回合，对本路所有敌人造成240%攻击物伤。期间折翼舞步斩击覆盖全路。结束时对本路所有敌人造成380%攻击物伤，按目标已损生命比例最多提高60%。'),
        ('攻守舞步', 0, 0, (1.35,), '施放主动技能或获得护盾后，下次普攻额外斩击前方420范围内敌人，造成135%攻击物伤并获得35%吸血，最多储存2次。持盾期间自身受到的直接伤害降低20%，本路友军的暴击伤害提高18%。'),
    ),
    1097: (
        ('品尝恐惧', 0, 1, (.80, 1.60), '突进至本路最前方敌人面前，攻击450范围内一名敌人，优先孤立无援目标。造成80%至160%攻击物伤，对孤立无援目标改为160%至320%攻击物伤并无视45%物防。'),
        ('虚空突袭', 1, 3, (3.8,), '获得1层净化与6000闪避1回合，突进至敌方最前方英雄，对其造成380%攻击物伤并定身1回合，对孤立无援目标必定暴击。其周围450范围内其他敌人被震退550距离。施放后按副属性从高到低激活下一项进化。'),
        ('无形威胁', 0, 0, (.10, .85), '400距离内无其他存活敌方英雄或生命低于35%的敌方英雄视为孤立无援。开战按最高副属性进化，同值按暴击、精准、闪避、韧性排序。暴击进化使品尝恐惧对孤立目标附加其10%已损生命物伤，最多200%自身攻击，并获得35%吸血。精准进化先向本路前方900内最多3名敌人射刺，造成85%攻击物伤，施加25%破甲及50%受疗降低2回合。获得闪避或韧性进化后，虚空突袭可换至最前方英雄已孤立的开放分路。同一进化还使卡兹克参与击败敌方英雄时重置品尝恐惧并回复20%最大生命。'),
    ),
    1216: (
        ('寒霜棱羽', 0, 1, (.70, 1.15), '对本路最前方及攻击最高的敌人各造成70%至140%攻击魔伤，施加25%虚弱和25%破甲2回合。随后无视距离向全场最多2名眩晕的敌人追射，每发必中且必暴，造成115%至230%攻击魔伤。'),
        ('万羽冰暴', 1, 3, (2.8, 2., .22), '净化自身并为自身和本路生命比例最低的另一名友军提供22%自身最大生命的护盾2回合。对本路敌人及全场眩晕敌人造成280%攻击魔伤，驱散至多2个通用正面效果。命中眩晕目标时额外造成200%攻击真伤，目标持盾时该真伤提高40%。'),
        ('冰晶重生', 0, 0, (1.5, 2.4), '其他友军命中眩晕敌人时，无视距离追射150%攻击魔伤，每个全局回合最多4次。首次受到致命伤害时变为拥有45%最大生命的冰蛋，直伤减免50%并跳过1次行动。存活到下次自身行动开始时恢复至60%最大生命，获得1层净化，本路敌人受到240%攻击魔伤及35%虚弱2回合，重置寒霜棱羽。'),
    ),
    1140: (
        ('时光交错刃', 0, 0, (.72,), '向本路最前方敌人及后方600范围内另一名敌人掷出卷曲器，去程与回程分别造成72%至144%攻击魔伤并各叠1层共振，各目标独立累计。'),
        ('时空断裂', 1, 3, (3.8, 1.35, .75), '回到上一次自身行动开始的残影位置并净化。恢复该记录以来实际损失生命的75%，最多45%自身最大生命，过量恢复的50%转化为护盾2回合。对残影分路最前方及其后方600范围内敌人造成380%攻击魔伤并叠1层共振，已有共振的目标额外眩晕1回合。下一次卷曲器去程前先突进并打出135%攻击魔伤的相位打击，叠1层共振。'),
        ('Z型驱动共振', 0, 0, (1.85, 1.25), '本人普攻、卷曲器与相位打击命中叠1层共振。满3层时引爆，造成185%攻击魔伤、15%虚弱1回合，自身获得125%攻击护盾2回合和2500闪避1回合，并后撤350距离，同次行动最多后撤1次。每引爆3次缩短时空断裂冷却1回合。每次行动开始记录生命和位置。'),
    ),
    1201: (
        ('金狮突击', 0, 0, (1., .05, .01), '顺劈本路最前方的敌人及其身后400范围内的所有敌人，造成100%至200%攻击力的物理伤害，并使首个目标沉默1回合。自身和誓约友军获得护盾，持续2回合。护盾值为盖伦最大生命值的5%至10%，每层黄金意志额外提供1%至2%。'),
        ('黄金裁决', 1, 3, (6., 1., .30, .35, .25), '裁决本路当前生命值最低的敌方英雄，造成600%攻击力的真实伤害，每层黄金意志额外计入100%攻击力。优先裁决本路大反派，对其增伤30%。击杀英雄后，自身回复35%最大生命值并获得1层净化，同时为自身和誓约友军提供相当于盖伦最大生命值25%的护盾，持续2回合。'),
        ('骑士之誓', 0, 0, (.70, .06, .08, .05), '开战时，盖伦守护本路攻击力最高且未被其他盖伦守护的另一名友方英雄。誓约友军阵亡后，立即重新缔约。未被眩晕时，盖伦为誓约友军分摊70%来自敌方的直接伤害，代受除位移外的控制，按盖伦的闪避判定。每次分摊伤害获得1层黄金意志，代受控制获得2层。施控的敌方英雄成为大反派。'),
    ),
}

BOND_EFFECTS = {
    1210: ('b083', '舞会护卫激活时，第三斩后净化自身1次并获得120%攻击护盾2回合。'),
    1211: ('b088', '司法追猎激活时，射击后额外驱散目标1个通用正面效果。'),
}
# Translate the two affinity components onto the corresponding effects.
AFFINITIES = {
    1209: ({4: (4, '飞镖伤害'), 5: (5, '中毒伤害')}, {}),
    1211: ({4: (4, '通缉射击伤害')}, {4: (4, '处决伤害')}),
    1215: ({5: (5, '回响追击伤害')}, {5: (5, '沿途伤害')}),
    1210: ({5: (5, '第三斩伤害')}, {5: (5, '终幕剑气伤害')}),
    1097: ({4: (4, '突进斩击伤害'), 5: (5, '孤立斩击伤害')}, {4: (4, '突袭伤害'), 5: (4, '突袭伤害')}),
    1216: ({5: (5, '追射冰枪伤害')}, {4: (4, '冰暴魔法伤害')}),
    1140: ({4: (4, '卷曲器伤害')}, {6: (6, '回溯恢复比例')}),
    1201: ({4: (4, '顺劈伤害'), 5: (5, '誓约护盾值')}, {}),
}


def rebind_affinities(definitions, number, kit):
    for effect in definitions:
        if effect['kind'] != 'ordinary':
            continue
        slot = ('normal', 'captain').index(effect['slot'])
        mapping = AFFINITIES[number][slot]
        component, label = mapping[effect['path'][0]]
        extra = sorted({mapping[path[0]][0] for path in effect.get('extra_paths', ())} - {component})
        if number == 1201 and component == 5:
            extra = [6]  # Base shield and the bonus per stack grow together.
        name = kit[slot][0]
        effect.update(index=0, path=[component], part=label, skill_name=name, name=f'{name}·{label}',
                      info=f'{name}的{label}提高{effect["strength"]*100:.1f}%。', reworks={},
                      extra_paths=[[position] for position in extra], signature=['manual_ability'],
                      expected_action=['manual_ability', f'skin_rework_{number}_{slot}'])
        effect.pop('six_star_native_component', None)


def equipment_variant(row, effects, source):
    from bonds_104 import extend_action_metadata
    from equipment_bonds_104 import append_effect, apply_part

    generated = deepcopy(row)
    generated['equipment_base_action_count_104'] = len(row['skill'])
    changed = []
    for effect in effects:
        if effect['kind'] == 'ordinary':
            if not apply_part(generated, effect):
                continue
        else:
            append_effect(generated, effect)
        changed.append(effect)
        generated.setdefault('equipment_notes_104', []).append(f'装备·{effect["name"]}：{effect["info"]}')
    if not changed:
        return None
    extend_action_metadata(generated)
    generated.update(equipment_source_skill_104=source, equipment_output_rate_104=1,
                     equipment_bonds_104=[e['equipment'] for e in effects],
                     bond_power_rate_104=row.get('bond_power_rate_104', 1)*(1+sum(e.get('power_budget', .12) for e in changed)))
    return generated


def apply_skin_rework_ranges(document):
    for number, reach in RANGES.items():
        document['cfg']['avatar'][f'A_{number}_6']['pl'][9] = reach


def apply_skin_reworks(document):
    cfg = document['cfg']
    skills, simple = cfg['skill'], cfg['system_simple']
    next_id = 981000

    def add(row):
        nonlocal next_id
        sid = f'S_{next_id}_6'
        next_id += 1
        if sid in skills:
            raise ValueError(f'Skin rework skill ID collision: {sid}')
        skills[sid] = dict(row, id=sid)
        slot = (10, 11, 13)[int(row['skill'][0][1][-1])]
        growth = [[action, [index], row['skill'][action][index], 2*row['skill'][action][index]]
                  for action, index, _ in (row.get('skillUp') or ())]
        skills[sid]['rankGrowth104'] = {'schema': SCHEMA, 'slot': slot, 'magnitudes': growth}
        audit = cfg['skill_rank_growth_104']
        audit['skills'] += 1
        audit['audit'].append({'sid': sid, 'slot': slot, 'magnitudes': len(growth), 'settings': []})
        if 'equipment_source_skill_104' in row:
            cfg['equipment_bonds_104']['skills'].append(sid)
        return sid

    for number, kit in KITS.items():
        aid = f'A_{number}_6'
        panel = cfg['avatar'][aid]['pl']
        equipment = simple['equipment_skill_variants_104'].setdefault(aid, {})
        variants = simple['bond_skill_variants_104'].setdefault(aid, {})
        sources = simple['bond_skill_sources_104'].setdefault(aid, {})
        definitions = simple['equipment_bonds_104'][aid]
        text = '\n'.join(spec[4] for spec in kit)
        tags = {term: color for term, color in TERMS.get(number, {}).items()
                if term in text and term != '声波'}
        hero = cfg['avatar'][aid]
        if tags:
            hero['tipTerms105'] = tags
        else:
            hero.pop('tipTerms105', None)
        rebind_affinities(definitions, number, kit)
        by_item = {effect['equipment']: effect for effect in definitions}
        for slot, field, index, spec in zip(range(3), SLOTS, (10, 11, 13), kit):
            name, warmup, cooldown, coefficients, description = spec
            original = panel[index]
            art = skills[original]
            effect = art['skill'][0][3]
            if number == 1209:
                effect = 'FX_A_1082_MAGIC'
            if number == 1211:
                effect = 'FX_A_1025_ACE'
            if slot == 2:
                cast_range = 0
            elif (slot == 1 and number in (1097, 1211)) or number in (1140, 1216):
                cast_range = 3001
            else:
                cast_range = 3000
            row = dict(name=name, res=art['res'], pl=[warmup, cooldown, cast_range, 0, 0, 0],
                       skill=[['manual_ability', f'skin_rework_{number}_{slot}', 1, effect, *coefficients]],
                       skillUp=[[0, i, value / 9] for i, value in enumerate(coefficients, 4)] if slot == 0 else None,
                       info=description, rankInfoTemplate=description, calibration_104=True,
                       actionTargetPolicies=['ally_self'], actionTargetMaxTargets=[1])
            if number == 1201:
                if slot == 0:
                    row['rankInfoTemplate'] = (description.replace('100%至200%', '{rank:0:4}')
                                              .replace('5%至10%', '{rank:0:5}').replace('1%至2%', '{rank:0:6}'))
                if slot == 2:
                    row['tipNotes105'] = [['黄金意志', '最多5层，永久生效。每层减伤6%，最大生命值提高8%，受到的治疗和护盾提高5%']]
                if slot in (1, 2):
                    row.setdefault('tipNotes105', []).append(['大反派', '最近对誓约友军施加控制的敌方英雄，标记持续3回合'])
            if number == 1211 and slot in (1, 2):
                row['tipNotes105'] = [['通缉', '通缉射击施加，持续2回合；物防穿透比例见小技能']]
            if number == 1140 and slot in (0, 1):
                row['tipNotes105'] = [['共振', '每次命中叠1层，3层引爆']]
                if slot == 1:
                    row['tipNotes105'].append(['残影', '每次自身行动开始时记录的位置与生命'])
            panel[index] = sources[field] = base = add(row)
            rebuilt = {}
            equip_slot = ('normal', 'captain', 'passive')[slot]

            def bind(old_source, new_source):
                mapped = equipment[new_source] = {}
                for key in sorted(equipment.get(old_source, {})):
                    effects = [by_item[item] for item in key.split('|') if by_item[item].get('slot', 'normal') == equip_slot]
                    if updated := equipment_variant(skills[new_source], effects, new_source):
                        mapped[key] = add(updated)

            bind(original, base)
            for bond_key, variant in sorted(variants.items()):
                previous = variant.get(field)
                if not previous:
                    continue
                special, text = BOND_EFFECTS.get(number, ('', ''))
                if slot == 0 and special in bond_key.split('|'):
                    old = skills[previous]
                    key = (previous, special)
                    if key not in rebuilt:
                        rebuilt[key] = add(dict(row, name=old['name'], skinReworkBond=True,
                                                info=description + '\n' + text,
                                                rankInfoTemplate=description + '\n' + text))
                        bind(previous, rebuilt[key])
                    variant[field] = rebuilt[key]
                else:
                    variant[field] = base
    for bond in simple['bonds_104']:
        focus = bond.get('focus')
        aid = f'{focus}_6'
        if aid not in simple.get('bond_skill_variants_104', {}) or aid not in {f'A_{n}_6' for n in KITS}:
            continue
        variant = simple['bond_skill_variants_104'][aid].get(bond['id'], {})
        for label, field in zip(('normal', 'captain'), SLOTS):
            if field in variant and label in bond.get('mechanism', {}):
                bond['mechanism'][label]['info'] = skills[variant[field]]['info']
