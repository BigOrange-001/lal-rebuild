"""Six-star balance endpoints and equipment rebinds for Batch B (5 General-Purpose Tanks)."""

from six_star_balance_105 import HEAL, SHIELD, STEEL, compound
from skill_output_104 import RATE, output_paths

FTB_IDS = ('A_1049_6', 'A_1074_6', 'A_1077_6', 'A_1085_6', 'A_1106_6')

PASSIVE_NAMES = {
    1049: '极寒冰甲',
    1074: '诅咒之触',
    1077: '花岗岩护盾',
    1085: '凯旋怒吼',
    1106: '欢乐时光',
}

DEFAULT_TANK_PL8 = [
    22381.9528494, 913.5490958939,
    1106.362944, 45.1576711837,
    1202.0172402, 49.0619281714,
    1366.8192204, 55.7885396082,
]


def action(row, name, warmup, cooldown, reach, effect, values, description, fixed=()):
    compound(row, 'ftb_' + name, warmup, cooldown, reach, effect, values, description)
    act = row['skill'][0]
    scaled = output_paths(act)
    for idx in range(4, len(act)):
        if (idx,) in scaled:
            act[idx] = round(act[idx] / RATE, 10)
    if fixed:
        row['rankFixedPaths105'] = [[0, index] for index in fixed]


def apply_ftb(cfg_or_avatars, normal, captain, passive):
    avatars = cfg_or_avatars['avatar'] if 'avatar' in cfg_or_avatars else cfg_or_avatars

    # 1. A_1049_6 瑟庄妮 (Sejuani)
    sej_fx = 'FX_A_1049_MAGIC'
    row = normal(1049)
    row['name'] = '极寒突袭'
    action(row, 'sejuani_n', 0, 2, 1500, sej_fx, [1.6, .06, 2, .16],
           '突进至本路前排敌人面前，对其及周围300范围最多3名敌人造成{rank:0:4}攻击＋{rank:0:5}自身最大生命的魔法伤害（生命部分不暴击），各叠加{flat:0:6}层霜冻，自身获得{rank:0:7}最大生命护盾2回合。',
           (6,))
    row = captain(1049)
    row['name'] = '极冰寒狱'
    action(row, 'sejuani_c', 1, 3, 3000, sej_fx, [2.6, .14, 3.5],
           '投出极冰套索，对本路最多3名敌人造成{rank:0:4}攻击魔法伤害并眩晕1回合；命中前已眩晕的目标触发碎冰，额外受到其{rank:0:5}最大生命魔法伤害（不暴击，上限为自身{rank:0:6}攻击）。')
    action(passive(1049), 'sejuani_p', 0, 0, 0, STEEL, [.65],
           '开战及每3回合获得2回合冰甲，提高{rank:0:4}双抗并免疫衰弱。自身与本路友军普攻命中敌人叠加1层霜冻，满4层立即消耗并眩晕目标1回合（同一目标每3回合最多触发1次）。',
           (4,))

    # 2. A_1074_6 阿木木 (Amumu)
    amumu_fx = 'FX_A_1074_MAGIC'
    row = normal(1074)
    row['name'] = '阿木木的愤怒'
    action(row, 'amumu_n', 0, 3, 1500, amumu_fx, [1.8, .25, .05],
           '突进至本路前排敌人面前，对周围300范围敌人造成{rank:0:4}攻击魔法伤害并施加{rank:0:5}衰弱2回合；每命中1名敌人回复自身{rank:0:6}最大生命。',
           (5,))
    row = captain(1074)
    row['name'] = '木乃伊之咒'
    action(row, 'amumu_c', 2, 4, 3000, amumu_fx, [3.2, .10],
           '对本路所有敌人造成{rank:0:4}攻击魔法伤害，眩晕1回合并施加1层诅咒；对已带绝望的目标额外造成自身{rank:0:5}最大生命魔法伤害（不暴击）。')
    action(passive(1074), 'amumu_p', 0, 0, 0, amumu_fx, [.25],
           '每次受到敌方直接攻击，缩短小技能1回合冷却（每回合最多2次）。被自身主动技能命中的敌人附上绝望2回合，期间受到的魔法伤害提高{rank:0:4}。',
           (4,))

    # 3. A_1077_6 墨菲特 (Malphite)
    row = normal(1077)
    row['name'] = '地震碎片'
    action(row, 'malphite_n', 0, 2, 1500, 'FX_A_1077_SHARD', [1.5, 1.2, .25, 3000],
           '震击当前目标，造成{rank:0:4}攻击＋{rank:0:5}自身物防的魔法伤害。命中后降低目标{rank:0:6}攻击与{flat:0:7}闪避，自身获得{rank:0:6}力量与{flat:0:7}精准，均持续2回合。',
           (6, 7))
    row = captain(1077)
    row['name'] = '势不可挡'
    action(row, 'malphite_c', 1, 3, 1500, 'FX_A_1077_MAGIC', [3.0, 1.2, .30],
           '猛冲至本路敌方最前排面前，对前方450范围最多3名敌人造成{rank:0:4}攻击＋当前护盾值{rank:0:5}的魔法伤害，眩晕2回合并施加{rank:0:6}破甲2回合。',
           (6,))
    action(passive(1077), 'malphite_p', 0, 0, 0, SHIELD, [.22, .80, .35],
           '开战及每3回合获得{rank:0:4}最大生命护盾2回合；持有任何护盾期间，自身物防提高{rank:0:5}且受到的暴击伤害降低{rank:0:6}。',
           (5, 6))

    # 4. A_1085_6 阿里斯塔 (Alistar) — Panel calibration from legacy 800-range mage to 350-range melee tank
    alistar = avatars['A_1085_6']
    alistar.update(role='双抗坦克', ranged_skill=False)
    tank_pl8 = list(avatars['A_1108_6']['pl'][:8]) if 'A_1108_6' in avatars else list(DEFAULT_TANK_PL8)
    alistar['pl'][:10] = [*tank_pl8, 250, 350]

    alistar_fx = 'FX_A_1085_MAGIC'
    row = normal(1085)
    row['name'] = '大地粉碎'
    action(row, 'alistar_n', 0, 2, 1500, alistar_fx, [1.6, .08, .60],
           '冲撞本路前排目标将其击退150，对周围300范围最多3名敌人造成{rank:0:4}攻击＋{rank:0:5}自身最大生命的魔法伤害（生命部分不暴击）并眩晕1回合；自身获得嘲讽与{rank:0:6}双抗2回合。',
           (6,))
    row = captain(1085)
    row['name'] = '坚定意志'
    action(row, 'alistar_c', 1, 4, 3001, alistar_fx, [.65, .40, .08],
           '获得2层净化，2回合内获得{rank:0:4}直接伤害减免与{rank:0:5}力量；期间普攻变为范围践踏，对面前300范围敌人额外造成{rank:0:6}自身最大生命的魔法伤害（不暴击）。',
           (4, 5))
    action(passive(1085), 'alistar_p', 0, 0, 0, HEAL, [.07, .60],
           '自身回合开始时若处于眩晕或沉默，立即解除这两种控制并触发1次凯旋怒吼（冷却3回合）。每承受3次敌方直接攻击也触发1次凯旋怒吼：为本路全体友军回复自身{rank:0:4}最大生命＋{rank:0:5}攻击的生命（每回合最多触发2次）。')

    # 5. A_1106_6 古拉加斯 (Gragas)
    gragas_fx = 'FX_A_1106_MAGIC'
    row = normal(1106)
    row['name'] = '肉弹冲击'
    action(row, 'gragas_n', 0, 2, 1500, gragas_fx, [2, .30],
           '突进至本路前排，对周围250范围最多3名敌人造成{rank:0:4}攻击魔伤，击退150并施加{rank:0:5}衰弱2回合。主目标被推至底线或落点200范围内有其身后的敌人时，眩晕主目标1回合。',
           (5,))
    row = captain(1106)
    row['name'] = '爆破酒桶'
    action(row, 'gragas_c', 1, 3, 3000, gragas_fx, [3.5, .30, 3000],
           '将本路最远的最多2名敌人炸近350，对其及落点250范围内的敌人造成{rank:0:4}攻击魔伤，降低{flat:0:6}精准与{rank:0:5}双防2回合。命中至少2人时，肉弹冲击冷却缩短1回合。',
           (5, 6))
    action(passive(1106), 'gragas_p', 0, 0, 0, HEAL, [.10, .25, .08],
           '每次释放主动技能后饮酒，回复自身{rank:0:4}最大生命并获得{rank:0:5}直接伤害减免1回合；同时使下一次普攻强化为醉拳，额外造成目标{rank:0:6}当前生命的魔法伤害（不暴击）。',
           (5,))


EQUIP_CHANGES_FTB = {
    'A_1049_6': [None, None],
    'A_1074_6': [None, None],
    'A_1077_6': [None, None],
    'A_1085_6': [None, None],
    'A_1106_6': [None, None],
}

# (hero, equipment, slot, component, action index, expected action, path, output share)
SIX_STAR_REDESIGNS_FTB = (
    ('A_1049_6', 'E_1505_5', 'normal', '极寒突袭的攻击魔法伤害', 0, 'six_ftb_sejuani_n', (4,), 1),
    ('A_1049_6', 'E_5011_6', 'captain', '极冰寒狱的魔法伤害', 0, 'six_ftb_sejuani_c', (4,), 1),
    ('A_1074_6', 'E_1028_6', 'normal', '阿木木的愤怒的魔法伤害', 0, 'six_ftb_amumu_n', (4,), 1),
    ('A_1074_6', 'E_3010_6', 'captain', '木乃伊之咒的魔法伤害', 0, 'six_ftb_amumu_c', (4,), 1),
    ('A_1077_6', 'E_1505_6', 'normal', '地震碎片的物防伤害系数', 0, 'six_ftb_malphite_n', (5,), 1),
    ('A_1077_6', 'E_3999_5', 'passive', '花岗岩护盾的生命值护盾', 0, 'six_ftb_malphite_p', (4,), 1),
    ('A_1085_6', 'E_1504_5', 'normal', '大地粉碎的攻击魔法伤害', 0, 'six_ftb_alistar_n', (4,), 1),
    ('A_1085_6', 'E_3004_5', 'passive', '凯旋怒吼的最大生命回复系数', 0, 'six_ftb_alistar_p', (4,), 1),
    ('A_1106_6', 'E_1002_5', 'normal', '肉弹冲击的魔法伤害', 0, 'six_ftb_gragas_n', (4,), 1),
    ('A_1106_6', 'E_4009_6', 'captain', '爆破酒桶的魔法伤害', 0, 'six_ftb_gragas_c', (4,), 1),
)

EQUIP_REBINDS_FTB = SIX_STAR_REDESIGNS_FTB
