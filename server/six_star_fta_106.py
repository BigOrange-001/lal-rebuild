"""Six-star fighter/juggernaut reworks (Batch A: 1028, 1041, 1101, 1113, 1143)."""

from six_star_balance_105 import compound

FTA_NUMBERS = (1028, 1041, 1101, 1113, 1143)
FTA_IDS = tuple(f'A_{number}_6' for number in FTA_NUMBERS)

PASSIVE_NAMES = {
    1028: '刀锋狂热',
    1041: '海克斯电容',
    1101: '怒之领域',
    1113: '赐死剑气',
    1143: '古神先知',
}

# Placeholder entries for equipment_rebinding_105.rebind_six_star_components `changes`;
# actual component targets are wired by SIX_STAR_REDESIGNS_FTA right after.
EQUIP_CHANGES_FTA = {aid: [(), ()] for aid in FTA_IDS}

# (hero, equipment, slot, component, action index, expected action, path, output share)
SIX_STAR_REDESIGNS_FTA = (
    ('A_1028_6', 'E_1001_5', 'normal', '旋风斩的范围伤害', 0, 'six_fta_trynd_n', (4,), .65),
    ('A_1028_6', 'E_3004_5', 'captain', '无尽怒火结束时的回血比例', 0, 'six_fta_trynd_c', (6,), 1),
    ('A_1041_6', 'E_1016_6', 'normal', '锤形态突进打击的攻击伤害', 0, 'six_fta_jayce_n', (6,), .45),
    ('A_1041_6', 'E_5003_5', 'passive', '切入锤形态的生命护盾', 0, 'six_fta_jayce_p', (4,), 1),
    ('A_1101_6', 'E_3002_6', 'normal', '暴君狂击红怒强化伤害', 0, 'six_fta_renekton_n', (5,), .5),
    ('A_1101_6', 'E_5009_6', 'captain', '终极统治的最大生命提升比例', 0, 'six_fta_renekton_c', (4,), 1),
    ('A_1113_6', 'E_1051_6', 'normal', '暗裔利刃第三段重劈伤害', 0, 'six_fta_aatrox_n', (5,), .4),
    ('A_1113_6', 'E_3009_6', 'captain', '大灭的双防增益幅度', 0, 'six_fta_aatrox_c', (5,), .5),
    ('A_1143_6', 'E_1032_6', 'normal', '灵魂试炼的触手猛击伤害', 0, 'six_fta_illaoi_n', (4,), .7),
    ('A_1143_6', 'E_3003_5', 'passive', '古神先知的触手命中回复比例', 0, 'six_fta_illaoi_p', (4,), 1),
)

EQUIP_REBINDS_FTA = SIX_STAR_REDESIGNS_FTA


def action(row, name, warmup, cooldown, reach, effect, values, description, fixed=()):
    compound(row, 'fta_' + name, warmup, cooldown, reach, effect, values, description)
    if fixed:
        row['rankFixedPaths105'] = [[0, index] for index in fixed]
    else:
        row.pop('rankFixedPaths105', None)


def apply_fta(avatars, normal, captain, passive):
    # 1. A_1028_6 泰达米尔
    trynd_fx = 'FX_A_1028_PHYSICAL'
    row = normal(1028)
    row['name'] = '旋风斩'
    action(row, 'trynd_n', 0, 3, 1500, trynd_fx, [2.1, .65],
           '突进至本路敌方最前排面前，对其及周围250范围最多3名敌人造成{rank:0:4}攻击物理伤害；'
           '每对1名敌人触发暴击，回复自身{rank:0:5}攻击生命并缩短本技能1回合冷却（单次最多缩减2回合）。')
    row = captain(1028)
    row['name'] = '无尽怒火'
    action(row, 'trynd_c', 1, 4, 3001, trynd_fx, [2.4, .9, .25, .45, 4000],
           '净化自身，获得{rank:0:7}力量与{flat:0:8}暴击持续2回合，期间生命不低于1且每承受1次致死伤害记1层死斗（最多4层）；'
           '结束时对前方300范围敌人造成{rank:0:4}（每层死斗额外+{rank:0:5}）攻击物理伤害，并回复{rank:0:6}最大生命。',
           (7, 8))
    row = passive(1028)
    row['name'] = PASSIVE_NAMES[1028]
    action(row, 'trynd_p', 0, 0, 0, trynd_fx, [.006, .45, 80, 6000, .06],
           '每损失1%生命提高{rank:0:4}攻击与{flat:0:6}暴击（最多{rank:0:5}攻击、{flat:0:7}暴击）；'
           '每次普攻暴击缩短旋风斩1回合冷却并回复{rank:0:8}已损失生命。',
           (4, 5, 6, 7))

    # 2. A_1041_6 杰斯
    jayce_fx = 'FX_A_1041_PHYSICAL'
    avatars['A_1041_6']['pl'][9] = 600
    row = normal(1041)
    row['name'] = '变形打击'
    action(row, 'jayce_n', 0, 1, 3000, jayce_fx, [2.1, .25, 2.4, .08],
           '炮形态对前排及附近280范围最多3名敌人造成{rank:0:4}攻击物理伤害并施加{rank:0:5}破甲2回合；'
           '锤形态突进至前排面前，对其及周围250范围最多3名敌人造成{rank:0:6}攻击加{rank:0:7}自身最大生命物理伤害（生命部分不暴击）并击退250码。每次释放后切换形态。',
           (5,))
    row = captain(1041)
    row['name'] = '苍穹超载'
    action(row, 'jayce_c', 1, 3, 3000, jayce_fx, [2.1, .25, 2.4, .08, .5],
           '立即依次打出一次满额炮击（{rank:0:4}攻击物理伤害与{rank:0:5}破甲2回合）与一次锤击（{rank:0:6}攻击加{rank:0:7}自身最大生命物理伤害并击退250码），'
           '不改变当前形态，并分别提高下一次被动护盾和下一次加速门增益{rank:0:8}。',
           (5, 8))
    row = passive(1041)
    row['name'] = PASSIVE_NAMES[1041]
    action(row, 'jayce_p', 0, 0, 0, jayce_fx, [.16, .5, .25, 3000],
           '开战为炮形态（射程600）。切入锤形态（射程350）时获得{rank:0:4}最大生命护盾并提高{rank:0:5}双抗2回合；'
           '切入炮形态时后撤250码并架设加速门，使本路存活友军获得{rank:0:6}力量与{flat:0:7}精准2回合。',
           (5, 6, 7))

    # 3. A_1101_6 雷克顿
    renek_phys = 'FX_A_1101_PHYSICAL'
    renek_mag = 'FX_A_1101_MAGIC'
    row = normal(1101)
    row['name'] = '暴君狂击'
    action(row, 'renekton_n', 0, 2, 1500, renek_phys, [1.8, 3.0, .08, .35],
           '突进对面前250范围最多3名敌人造成{rank:0:4}攻击物理伤害、回复{rank:0:6}最大生命并眩晕命中的主目标1回合。'
           '怒气达50时消耗50怒气强化：先击碎目标全部护盾，伤害提高至{rank:0:5}，并施加2层诅咒，同时施加{rank:0:7}破甲2回合。',
           (7,))
    row = captain(1101)
    row['name'] = '终极统治'
    action(row, 'renekton_c', 1, 3, 3001, renek_mag, [.3, 1.4, .35],
           '立即获得50怒气，最大生命提高{rank:0:4}（同步回血）持续3回合，每次自身行动开始灼烧周围300范围敌人造成{rank:0:5}攻击魔法伤害并获得15怒气；'
           '期间对处于诅咒状态敌人的直接伤害提高{rank:0:6}。',
           (6,))
    row = passive(1101)
    row['name'] = PASSIVE_NAMES[1101]
    action(row, 'renekton_p', 0, 0, 0, renek_phys, [10, 15, 45, .5, 2],
           '怒气上限100，普攻或受到敌方直接伤害各获得{flat:0:4}怒气；'
           '本路每有敌人获得护盾或受到有效治疗时，雷克顿立即获得{flat:0:5}怒气（每回合最多{flat:0:6}）。'
           '自身回合开始时，若处于眩晕，解除自身全部负面状态并获得1层不可驱散的专属增益。'
           '每层使下次暴君狂击伤害提高{rank:0:7}，最多叠加{flat:0:8}层，施放暴君狂击后消耗全部层数。',
           (4, 5, 6, 7, 8))

    # 4. A_1113_6 亚托克斯
    aatrox_fx = 'FX_A_1113_PHYSICAL'
    row = normal(1113)
    row['name'] = '暗裔利刃'
    action(row, 'aatrox_n', 0, 2, 1500, aatrox_fx, [.9, 1.8, .35],
           '突进挥出三段斩击，前两段对面前300范围最多3名敌人各造成{rank:0:4}攻击物理伤害并拉近100码，'
           '第三段重劈对面前300范围内最多3名敌人各造成{rank:0:5}攻击物理伤害，命中主目标时眩晕其1回合。按总生命伤害的{rank:0:6}吸血。',
           (6,))
    row = captain(1113)
    row['name'] = '大灭'
    action(row, 'aatrox_c', 1, 3, 3001, aatrox_fx, [.55, .8, .3, .22],
           '展开暗裔双翼，进入大灭2回合。大灭是专属增益，免疫净化和诅咒，攻击力与移速提高{rank:0:4}、双抗提高{rank:0:5}、受疗提高{rank:0:6}；'
           '期间本路每有敌方英雄阵亡，延长1回合（最多2次）并立即回复{rank:0:7}最大生命。')
    row = passive(1113)
    row['name'] = PASSIVE_NAMES[1113]
    action(row, 'aatrox_p', 0, 0, 0, aatrox_fx, [.2, .1],
           '常驻受疗效果提高{rank:0:4}。每第3次普攻或施放主动技能后备好赐死剑气，'
           '下次普攻消耗并额外造成目标{rank:0:5}最大生命物理伤害（不暴击）、等额治疗自身，并缩短暗裔利刃1回合冷却。',
           (4,))

    # 5. A_1143_6 俄洛伊
    illaoi_fx = 'FX_A_1143_PHYSICAL'
    row = normal(1143)
    row['name'] = '灵魂试炼'
    action(row, 'illaoi_n', 0, 2, 1500, illaoi_fx, [1.8, .25],
           '抽取本路前排灵魂2回合并施加{rank:0:5}破甲2回合，驱动1条深海触手猛击目标及周围250范围最多3名敌人造成{rank:0:4}攻击物理伤害；'
           '灵魂持续期间，俄洛伊普攻命中该目标会额外驱动1条触手协击。',
           (5,))
    row = captain(1143)
    row['name'] = '过界信仰'
    action(row, 'illaoi_c', 1, 3, 1500, illaoi_fx, [2.6, 1.8, .5],
           '突进重砸面前300范围最多3名敌人造成{rank:0:4}攻击物理伤害，每命中1名敌方英雄临时增加1条触手2回合，'
           '随后驱动本路所有触手依次猛击一次（首条造成{rank:0:5}攻击物理伤害，同轮第2条起按{rank:0:6}结算）。',
           (6,))
    row = passive(1143)
    row['name'] = PASSIVE_NAMES[1143]
    action(row, 'illaoi_p', 0, 0, 0, illaoi_fx, [.06],
           '开战及每2回合在本路生长1条深海触手（常驻上限3条）。触手每次猛击命中敌方英雄，为俄洛伊回复{rank:0:4}已损失生命（每次行动最多计3次）。')
