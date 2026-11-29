"""Six-star fighter/tank batch C: specialist counter tanks and Zac rebirth."""

from six_star_balance_105 import compound, endpoint

PASSIVE_NAMES = {
    1073: '雪人饱餐',
    1090: '锥刺甲壳',
    1108: '坚定风采',
    1112: '细胞分裂',
}

EQUIP_CHANGES_FTC = {
    'A_1073_6': [None, None],
    'A_1090_6': [None, None],
    'A_1108_6': [None, None],
    'A_1112_6': [None, None],
}

# (hero, equipment, slot, component, action index, expected action, path, output share)
SIX_STAR_REDESIGNS_FTC = (
    ('A_1073_6', 'E_1503_5', 'captain', '绝对零度的最大生命护盾', 0, 'six_ftc_nunu_c', (4,), 1),
    ('A_1073_6', 'E_3002_5', 'normal', '吞噬的最大生命回复比例', 0, 'six_ftc_nunu_n', (5,), 1),
    ('A_1090_6', 'E_1503_5', 'normal', '尖刺防御的物防伤害系数', 0, 'six_ftc_rammus_n', (4,), 1),
    ('A_1090_6', 'E_3999_5', 'captain', '地动山崩余震的物防伤害系数', 0, 'six_ftc_rammus_c', (6,), 1),
    ('A_1108_6', 'E_1502_5', 'normal', '英勇冲锋壁咚追加伤害', 0, 'six_ftc_poppy_n', (5,), 1),
    ('A_1108_6', 'E_5003_5', 'passive', '坚定风采的最大生命护盾', 0, 'six_ftc_poppy_p', (5,), 1),
    ('A_1112_6', 'E_1503_5', 'captain', '动感弹球的生命护盾', 0, 'six_ftc_zac_c', (6,), 1),
    ('A_1112_6', 'E_3001_6', 'passive', '细胞分裂每团黏液的回复比例', 0, 'six_ftc_zac_p', (4,), 1),
)

EQUIP_REBINDS_FTC = SIX_STAR_REDESIGNS_FTC


def action(row, name, warmup, cooldown, reach, effect, values, description, fixed=()):
    compound(row, 'ftc_' + name, warmup, cooldown, reach, effect, values, description)
    for index, value in enumerate(values, 4):
        if index not in fixed:
            endpoint(row, 0, index, value)
    if fixed:
        row['rankFixedPaths105'] = [[0, index] for index in fixed]


def apply_ftc(avatars_or_cfg, normal, captain, passive):
    avatars = avatars_or_cfg['avatar'] if 'avatar' in avatars_or_cfg else avatars_or_cfg

    # 1. A_1112_6 扎克 (Zac)
    zac_fx = 'FX_A_1112_MAGIC'
    row = normal(1112)
    row['name'] = '延伸打击'
    action(row, 'zac_n', 0, 2, 3000, zac_fx, [1.4, .08, .05],
           '消耗{rank:0:6}当前生命，将本路最远敌人向前拉近300码撞向最前排敌人，对二者造成{rank:0:4}攻击加{rank:0:5}自身最大生命的魔法伤害；本路至少有2名敌人时，二者均眩晕1回合。',
           (6,))
    row = captain(1112)
    row['name'] = '动感弹球'
    action(row, 'zac_c', 1, 3, 1500, zac_fx, [1.1, .05, .28],
           '突进至本路最前排敌人面前连续弹跳3次，每次对前方350范围敌人造成{rank:0:4}攻击加{rank:0:5}自身最大生命的魔法伤害，每次弹跳凝结1团黏液；末段获得{rank:0:6}最大生命护盾2回合。')
    row = passive(1112)
    row['name'] = PASSIVE_NAMES[1112]
    action(row, 'zac_p', 0, 0, 0, zac_fx, [.07, .35, .5, .55],
           '技能命中敌方英雄时凝结黏液（上限4团），自身回合开始时吸收全部黏液，每团回复{rank:0:4}最大生命。每场首次受到致死伤害时化为凝块，保留{rank:0:5}最大生命、获得{rank:0:6}直接伤害减免并跳过1次行动；存活至下次行动开始时回复至{rank:0:7}最大生命、清除负面效果，击退250范围内敌人200码。',
           (5, 6, 7))

    # 2. A_1073_6 努努 (Nunu) — Melee AP-tank panel calibration + summon/shield counter
    nunu_hero = avatars['A_1073_6']
    nunu_hero['role'] = '双抗坦克'
    nunu_hero['ranged_skill'] = False
    nunu_hero['pl'][:10] = [
        22500.0, round(22500.0 / 24.5, 10),
        1450.0, round(1450.0 / 24.5, 10),
        1180.0, round(1180.0 / 24.5, 10),
        1180.0, round(1180.0 / 24.5, 10),
        250, 350,
    ]
    nunu_fx = 'FX_A_1073_MAGIC'
    row = normal(1073)
    row['name'] = '吞噬'
    action(row, 'nunu_n', 0, 2, 1500, nunu_fx, [1.5, .10, 4.2, .80],
           '突进撕咬本路当前目标，回复{rank:0:5}最大生命并造成{rank:0:4}攻击魔法伤害。对召唤物改为造成{rank:0:6}攻击真实伤害；若目标带有护盾，吞碎其全部护盾，额外造成碎盾量{rank:0:7}的真实伤害并获得等额护盾2回合。',
           (7,))
    row = captain(1073)
    row['name'] = '绝对零度'
    action(row, 'nunu_c', 1, 3, 3001, nunu_fx, [.20, .30, 2.4, .35],
           '获得{rank:0:4}最大生命护盾2回合，使350范围内敌人衰弱{rank:0:5}1回合。下次自身行动开始时不占行动引爆极寒，对350范围内敌人造成{rank:0:6}攻击魔法伤害，每层饱腹使伤害提高{rank:0:7}，满3层额外眩晕1回合。',
           (5, 7))
    row = passive(1073)
    row['name'] = PASSIVE_NAMES[1073]
    action(row, 'nunu_p', 0, 0, 0, nunu_fx, [.08, .20],
           '本路每有敌方召唤物阵亡或敌方护盾被击破、吞噬，回复{rank:0:4}最大生命并获得1层饱腹（上限4层），每层持续提高自身{rank:0:5}双防。',
           (5,))

    # 3. A_1090_6 拉莫斯 (Rammus) — Anti-basic-attack & anti-crit reflect tank
    rammus_fx = 'FX_A_1090_MAGIC'
    row = normal(1090)
    row['name'] = '尖刺防御'
    action(row, 'rammus_n', 0, 3, 1500, rammus_fx, [1.2, .90],
           '突进撞击本路最前排敌人造成{rank:0:4}自身物防的魔法伤害，嘲讽本路最前方最多2名敌人，并提高自身{rank:0:5}物防，持续2回合。',
           (5,))
    row = captain(1090)
    row['name'] = '地动山崩'
    action(row, 'rammus_c', 1, 3, 3001, rammus_fx, [1.8, 3000, 1.0],
           '震击350范围内敌人造成{rank:0:4}攻击魔法伤害并降低{flat:0:5}闪避2回合，开启2回合震荡领域。领域期间本路敌人每次普攻激起余震，对350范围敌人造成{rank:0:6}自身物防的魔法伤害（最多4次）。',
           (5,))
    row = passive(1090)
    row['name'] = PASSIVE_NAMES[1090]
    action(row, 'rammus_p', 0, 0, 0, rammus_fx, [.35, .25, .85, 1.70],
           '物防提高{rank:0:4}，并将当前物防的{rank:0:5}转化为额外攻击力。受到敌方普攻或物理技能直接命中时，反弹{rank:0:6}物防的魔法伤害，若该次命中暴击则翻倍为{rank:0:7}物防。',
           (4, 5))

    # 4. A_1108_6 波比 (Poppy) — Anti-dash & anti-cross-lane ward tank
    poppy_fx = 'FX_A_1108_PHYSICAL'
    row = normal(1108)
    row['name'] = '英勇冲锋'
    action(row, 'poppy_n', 0, 2, 1500, poppy_fx, [1.6, 1.6],
           '突进将本路当前目标击退250码并造成{rank:0:4}攻击物理伤害；若目标退至分路尽头，或击退落点200码内存在其后方敌人，触发壁咚追加{rank:0:5}攻击物理伤害并眩晕1回合。')
    row = captain(1108)
    row['name'] = '守护者裁决'
    action(row, 'poppy_c', 1, 3, 1500, poppy_fx, [2.4, .12],
           '重锤本路最前排最多2名敌人造成{rank:0:4}攻击物理伤害并击退800码，对落点250范围内其他敌人造成{rank:0:5}自身最大生命的物理伤害，同时重置本回合坚定风采拦截次数。')
    row = passive(1108)
    row['name'] = PASSIVE_NAMES[1108]
    action(row, 'poppy_p', 0, 0, 0, poppy_fx, [1.2, .18, .16, 1.8, .35],
           '每2次自身行动投出圆盾对本路前排敌人造成{rank:0:4}攻击物理伤害，自身获得{rank:0:5}最大生命护盾2回合。在场时敌方英雄在本路发动主动突进或从外路跨入本路，立即对其造成{rank:0:6}自身最大生命加{rank:0:7}攻击的物理伤害、眩晕1回合并施加{rank:0:8}衰弱2回合（每全局回合最多2次）。',
           (8,))
