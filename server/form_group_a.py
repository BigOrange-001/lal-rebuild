"""Guardian and role-change forms. Only the selected skill copy is edited.

Normal-skill magnitudes in the proposal are the level-ten values. Keep the
ordinary linear rank path (including item upgrades) in both combat engines.
"""
from copy import deepcopy
from battle_forms import form_skill


def magnitude(row, index, maximum, action=0):
    parts = row['skill'][action]
    if len(parts) == index:
        parts.append(maximum / 2)
    else:
        parts[index] = maximum / 2
    growth = row.setdefault('skillUp', [])
    growth[:] = [g for g in growth if g[:2] != [action, index]]
    growth.append([action, index, maximum / 18])
    ranks = row.setdefault('rankGrowth104', {'schema': 'hero-linear-rank-104-v1', 'slot': 10})
    fields = ranks.setdefault('magnitudes', [])
    fields[:] = [g for g in fields if g[:2] != [action, [index]]]
    fields.append([action, [index], maximum / 2, maximum])


def sequence(row, *indices):
    """Project normal action order and its parallel target/rank/equipment arrays."""
    for key in ('skill', 'actionTargetPolicies', 'actionTargetLocks', 'actionTargetGroups',
                'actionTargetPolicyArgs', 'actionTargetMaxTargets'):
        if row.get(key):
            row[key] = [deepcopy(row[key][i]) for i in indices]
    for key in ('skillUp', 'skillUpPaths'):
        row[key] = [[j, *up[1:]] for j, i in enumerate(indices) for up in row.get(key, []) if up[0] == i]
    row.pop('rankGrowth104', None)
    row['formActionIndices'] = list(indices)
    return row


def configure(cfg, hero, forms):
    family = int(hero['id'].split('_')[1])

    def edit(spec, slot=10, *, prep=None, cd=None, values=None, fixed=None,
             replace=(), info=None):
        row = form_skill(cfg, hero, forms[spec], slot)
        if prep is not None:
            row['pl'][0] = prep
        if cd is not None:
            row['pl'][1] = cd
        for field, value in (values or {}).items():
            a, i = field if isinstance(field, tuple) else (0, field)
            magnitude(row, i, value, a)
        for i, value in (fixed or {}).items():
            row['skill'][0][i] = value
            row['skillUp'] = [g for g in (row.get('skillUp') or []) if g[:2] != [0, i]]
        description = info or row.get('rankInfoTemplate') or row['info']
        for old, new in replace:
            if old not in description:
                raise ValueError((family, row['name'], old, description))
            description = description.replace(old, new)
        row['formInfo'] = description.replace('\n', '')
        return row

    def normal(spec, kind, rates, text, **kwargs):
        row = edit(spec, info=text, **kwargs)
        row.update(skill=[['manual_ability', 'guard_' + kind, 1, 'FX60_MAGIC']],
                   skillUp=[], skillUpPaths=[], actionTargetPolicies=['ally_self'],
                   actionTargetMaxTargets=[1], actionTargetLocks=[None],
                   actionTargetGroups=[None], actionTargetPolicyArgs=[None])
        row.pop('rankGrowth104', None)
        for i, rate in enumerate(rates, 4):
            magnitude(row, i, rate)
        return row

    if family == 1201:
        forms[1]['stats'] = {'hp': .5}
        edit(1, replace=[('，并使首个目标沉默1回合', '')])
        edit(1, 13, fixed={4: .9}, replace=[('分摊70%', '分摊90%'),
             ('的直接伤害，', '的直接伤害，分摊伤害额外降低40%，')])
        edit(2, values={4: 4}, replace=[('自身和誓约友军获得', '仅誓约友军获得')])
    elif family == 1228:
        edit(1, prep=0, cd=0, replace=[('依次演奏已激活的旋律', '仅演奏开战时最高副属性对应的旋律'),
              ('90%至180%', '{rank:0:4}')])
        edit(2, 13, replace=[('普攻号令攻击范围内的本路友军集火目标一次。', ''), ('50%', '70%')])
    elif family == 1202:
        edit(1, 13, fixed={1: .5}, replace=[('75%', '{rank:0:1}'), ('n初始0', 'n开战时为上限')])
        edit(2, values={6: .5}, replace=[('本路所有敌人', '当前目标')])['manualDamageMultiplier'] = 1
        edit(2, 13, fixed={1: 1.5}, replace=[('本路随机一名存活敌人', '普攻目标'), ('75%', '{rank:0:1}')])
    elif family == 1208:
        edit(1, 13, fixed={1: 1.8, 2: 0}, info='受到治疗时，对本路攻击力最高的敌人造成有效治疗量{rank:0:1}的真实伤害。该伤害可被闪避。')
        edit(2, 13, fixed={1: .25, 2: .2}, info='受到治疗时，对本路全体敌人造成有效治疗量的{rank:0:1}加溢出治疗量的{rank:0:2}的真实伤害。敌人可以闪避这次伤害。')
        emergency = edit(2, prep=0, values={4: 3, 5: .25}, info='净化全队所有存活友军并分别恢复{rank:0:4}攻击力的生命。全队存活英雄另获得护士最大生命{rank:0:5}的护盾，持续2回合。')
        emergency['manualEffectMultiplier'] = 1
    elif family == 1221:
        edit(1, 13, info='自身受到异常状态时，清除全体友军的通用减益并使其免疫有害状态1回合。全队存活英雄各回复安妮最大生命25%的生命并获得等量护盾，持续2回合。每次异常连锁只触发一次。')
        edit(2, prep=0, cd=0, values={4: 3}, replace=[('、最近另一敌人造成{rank:0:5}', '并眩晕1回合')])
    elif family == 1204:
        edit(1, replace=[('将本路最远敌人拉到前排，造成', '对本路最远敌人造成')])
        edit(1, 13, fixed={4: 3}, replace=[('受击友军先提供{rank:0:4}', '本路所有友军先提供300%')])
        edit(2, values={4: 4.5}, fixed={5: .5}, replace=[('并眩晕1回合', ''), ('{rank:0:5}', '50%')])['skillUp'][:] = [[0, 4, .25]]
    elif family == 1207:
        edit(1, 13, info='响应本路集火时无视攻击距离，对目标连续造成3次250%攻击力的魔法伤害。')
        edit(2, replace=[('驱散其至多2个通用正面效果，', ''), ('然后号令', '提高本路所有友军60%力量1回合，然后号令')])
        edit(2, 13, replace=[('66%', '90%')])
    elif family == 1216:
        edit(1, replace=[('随后无视', '首轮命中的目标眩晕1回合。随后无视')])
        follow = '其他友军命中眩晕敌人时，无视距离追射150%攻击魔伤，每个全局回合最多4次。'
        edit(1, 13, info=follow)
        row = edit(2, values={6: .35})
        row['formInfo'] += '为全场生命比例最低的两名友方各提供施法者最大生命{rank:0:6}的护盾，持续2回合。'
        edit(2, 13, replace=[(follow, '')])
    elif family == 1808:
        edit(1, values={4: .08})
        edit(1, 13, fixed={10: .20}, replace=[('11.2%', '20%')])
        edit(2, values={4: .20})
        stock = edit(2, 13, fixed={7: .05, 8: .07, 13: .05}, replace=[
            ('7%最大生命转为攻击力，彻底上市后提至9.8%。', '5%最大生命转为攻击力，彻底上市后提至7%。'), ('10%当前生命', '5%当前生命')])
        stock['skill'][0].append(.2)
        stock['formInfo'] += '心之钢每次提高最大生命时，本路其他友方英雄的生命与最大生命各提高该增量的20%。彻底上市后扩大至全队。'
    elif family == 1809:
        edit(1, values={10: 4, 11: 1.5, 12: .35}, fixed={5: .25, 6: 1.5},
             replace=[('10%（最高60%）', '25%（最高150%）'), ('同时触发闪电链并叠加', '叠加')])
        edit(2, replace=[('命中已带创伤的目标时，额外造成{rank:0:10}攻击力＋{rank:0:11}双抗之和＋{rank:0:12}目标最大生命物理伤害（双抗与生命部分不暴击）并刷新创伤。', '')])
        edit(2, 13, fixed={14: 1, 15: 1}, replace=[('40%', '100%')])
    elif family == 1805:
        edit(1, values={7: 6.5, 8: .35}, replace=[('对其和落点300范围内同路最多3名敌人，各', '仅对其')])
        edit(2, values={13: .35}, replace=[('全场攻击力最高', '本路攻击力最高'),
             ('再造成{rank:0:7}攻击力＋{rank:0:8}目标最大生命的真实伤害', '再为本路所有友军提供卡密尔最大生命{rank:0:13}的护盾，持续2回合')])
    elif family == 1810:
        row = edit(1, values={4: 5, 15: .30})
        row['formInfo'] = row['formInfo'].split('滑回')[0].replace('{rank:0:4}攻击魔伤', '{rank:0:4}攻击加{rank:0:15}自身最大生命的魔法伤害')
        edit(2, info='飞向本路生命比例最低的队友，使自身和该队友受到的直接伤害降低60%，持续1回合。')
    elif family == 1225:
        for spec, damage, tick, replacement in [
            (1, 0, .45, '对累计输出最高的存活敌方英雄施加可叠加的中毒、灼烧，持续3回合，每回合各造成记录量45%的真实伤害。'),
            (2, 1, 0, '对累计输出最高的两名存活敌方英雄各造成记录量100%的真实伤害，施加50%虚弱1回合。'),
        ]:
            row = edit(spec, 13, fixed={7: damage, 8: 0, 10: tick})
            row['formInfo'] = row['formInfo'].split('对累计输出')[0] + replacement + '穿戴小丑面具时，护盾提高至30%最大生命。'
    elif family == 1001:
        normal(1, 'spin', [2, .3236617383], '突进至本路最前方敌人，旋转3次，每次对周围400范围内的敌人造成{rank:0:4}物理伤害。沉默首个目标1回合，自身获得最大生命{rank:0:5}的护盾2回合。')
        row = edit(2, values={(2, 1): .55, (5, 1): 1.3, (7, 1): 1.3},
                   info='对前排造成{rank:0:1}物理伤害，自身获得最大生命{rank:1:1}的护盾2回合。为全队生命比例最低的英雄净化并治疗2次，每次回复恢复基数的{rank:3:1}。')
        sequence(row, 1, 2, 4, 5, 6, 7)
        row['actionTargetLocks'][0] = None
        row['actionTargetPolicies'][0] = 'enemy_lane_frontmost'
    elif family == 1002:
        for spec, mode, limit, target, damage in [(1, 'enemy_lane_highest_attack_hero', 1, '攻击最高的敌人', 5),
                                                  (2, 'enemy_lane_all', -1, '所有敌人', 1.5)]:
            row = edit(spec, values={1: damage}, replace=[('最多3名敌人', target)])
            row['actionTargetPolicies'] = [mode, mode]
            row['actionTargetMaxTargets'] = [limit, limit]
            row['pl'][4] = 0 if spec == 1 else -1
            if spec == 1:
                row['pl'][0] = 0
            else:
                row['formInfo'] = row['formInfo'].replace('普攻与寒冰箭命中叠加霜寒', '普攻叠加1层霜寒，寒冰箭命中叠加2层')
                edit(2, 13, info='寒冰箭命中叠加2层霜寒，不再对眩晕目标追加伤害。')['modEffectSequence'] = 0
    elif family == 1004:
        normal(1, 'guide', [1], '为本路攻击最高的队友回复恢复基数{rank:0:4}的生命，净化1层，并提高其10000命中和60%力量，持续1回合。')
        normal(2, 'rain', [1.75], '为本路生命比例最低的两名友方英雄各回复恢复基数{rank:0:4}的生命，仅第一名获得净化和垂星救赎的额外低血治疗。')
    elif family == 1006:
        row = sequence(edit(1, prep=0, info='为本路所有友军提高{rank:0:1}力量，持续1回合。'), 2)
        row.update(actionTargetPolicies=['ally_lane_all'], actionTargetPolicyArgs=[None], skillUp=[])
        row['skill'][0][1] = 1
        sequence(edit(2, values={1: 1.5, (1, 1): 2}, info='为本路所有友军回复{rank:0:1}攻击力的生命，并提供{rank:1:1}攻击力的护盾1回合。'), 0, 1)
    elif family == 1013:
        normal(1, 'repel', [.2800653069, .3734204086], '将本路最近的敌人击退700距离并眩晕2回合，施加{rank:0:4}虚弱与{rank:0:5}破甲1回合，并附加导电2回合。期间目标每次被本路友军命中，额外承受布里茨最大生命6%的魔法伤害，不可暴击。')
        normal(2, 'conduct', [.2800653069, .3734204086, .15], '对本路最前方敌人施加{rank:0:4}虚弱与{rank:0:5}破甲1回合，并附加导电2回合。期间目标每次被本路友军命中，额外承受布里茨最大生命{rank:0:6}的魔法伤害，不可暴击。')
    elif family == 1015:
        row = edit(1, cd=1, values={(4, 1): 4.5}, replace=[('、{rank:4:1}', '魔法伤害，最后对本路攻击最高的敌人造成{rank:4:1}')])
        row['actionTargetPolicies'][4] = 'enemy_lane_highest_attack_hero'
        row['actionTargetLocks'][4] = None
        edit(1, 13, fixed={5: 2.5})
        edit(2, replace=[('与5000闪避1回合', '，本路所有友军获得20000闪避1回合')])
        edit(2, 13, fixed={5: 3.5})
    elif family == 1020:
        row = edit(1, prep=0, values={(3, 1): 5}, info='突进至本路前排敌人面前并造成{rank:1:1}魔法伤害。自身双抗提高{rank:3:1}，并获得最大生命{rank:2:1}的护盾，持续2回合。')
        row['skill'][2] = ['hp_shield', .2, 2, 'FX60_SHIELD']
        row['actionTargetLocks'][2] = None
        row['actionTargetPolicies'][2] = 'ally_self'
        magnitude(row, 1, .4, 2)
        normal(2, 'sun', [4, 3], '突进至本路前排敌人面前，对目标和周围400范围的敌人造成{rank:0:4}魔法伤害并眩晕1回合。自身双抗提高{rank:0:5}，持续2回合。')
        edit(2, 13, info='被自身施加眩晕的敌人在本路受击时，额外承受蕾欧娜6%最大生命的魔伤，不可暴击。')['modEffectSequence'] = 0
    elif family == 1022:
        sequence(edit(1, values={(1, 1): 3.3}, info='对本路1200范围所有敌人造成{rank:0:1}魔法伤害，回程造成{rank:1:1}真实伤害。'), 0, 1)
        row = edit(2, values={1: 2.5}, info='对本路1200范围所有敌人造成{rank:0:1}魔法伤害，为本路所有友方各回复实际伤害总量{rank:1:1}的生命，为其中生命比例最低者净化1层。')
        row.update(skill=[row['skill'][0], ['heal_damage_sum', .9, [0], 'FX60_HEAL'], ['purify', 1, 'FX60_PURIFY']],
                   actionTargetPolicies=['enemy_lane_all_in_radius','ally_lane_all','ally_all_lowest_hp_ratio'],
                   actionTargetPolicyArgs=[{'radius': 1200}, {'effectRange': 3000}, {'effectRange': 3000, 'laneFilter': 'same_as_caster'}],
                   actionTargetMaxTargets=[-1, -1, 1], actionTargetGroups=[None]*3,
                   skillUp=[[0,1,2.5/18]], formActionIndices=[0,2,2])
    elif family == 1029:
        row = edit(1, values={2: 2}, replace=[('全图', '本路')])
        row['actionTargetPolicyArgs'][0] = None
        edit(1, 13, info='灼烧持续至自然结束，不再引爆。')
        row = sequence(edit(2, values={2: 1.5}, info='对全场攻击最高的敌方英雄施加2层灼烧，各持续5次目标行动，每层每次造成{rank:0:2}攻击力的真实伤害。施放后永久增加{flat:2:2}点闪避，最多99层。灼烧期间受疗降低40%。'), 0, 0, 1)
        row['actionTargetPolicies'][:2] = ['enemy_global_highest_attack_hero'] * 2
        row['actionTargetMaxTargets'][:2] = [1, 1]
    elif family == 1030:
        row = edit(1, values={7: 7.5-2.5224905776}, replace=[('192%', '375%至750%')])
        row['skill'][0][2][0] = 2.25
        row['skillUpPaths'][0][2] = .25
        edit(1, 13, fixed={4: .35})
        normal(2, 'double', [1.4], '对当前目标连续射击4次，每次造成{rank:0:4}物理伤害。')
    elif family == 1032:
        normal(1, 'lantern', [5], '为本路生命比例最低的友方提供2层净化，并施加锤石双抗之和{rank:0:4}的护盾，持续2回合。', cd=1)
        hook = normal(2, 'judgement', [3.5, .20],
               '将本路攻击最高的敌方英雄拉至近战范围，造成{rank:0:4}魔法伤害并眩晕1回合。命中英雄时自身双抗永久提高{rank:0:5}，可叠加。目标有净化或被禁锢时，先驱散其增益，眩晕延长至3回合，且3回合内无法获得净化。', cd=2)
        hook['name'] = '收魂镰'
        hook['pl'][2] = 3001
        for item in cfg['system_simple']['equipment_bonds_104'].get(hero['id'], ()):
            if item.get('slot') == 'normal' and item.get('operator') == 'battle_stack':
                item.setdefault('reworks', {})[hook['name']] = dict(
                    signature=['manual_ability'], index=0, path=[5],
                    expected_action=['manual_ability', 'guard_judgement'],
                    info=item['info'].replace('厄运钟摆', hook['name']))
    elif family == 1060:
        normal(1, 'lens', [4], '对本路当前生命最低的敌人连续造成2次{rank:0:4}魔法伤害。首段命中移除护盾，次段命中眩晕1回合。')
        sequence(edit(2, info='对本路前排造成{rank:0:1}魔法伤害并眩晕1回合。'), 0, 1)
        edit(2, 13, fixed={4: 6}, replace=[('3次', '2次')])
    elif family == 1078:
        edit(1, values={1: 2.2, (1,1): 3}, info='对本路前排敌人依次造成{rank:0:1}和{rank:1:1}物理伤害，本路内不受距离限制。')
        row = sequence(edit(2, info='对本路前排敌人造成{rank:0:1}物理伤害。回程为本路所有友方提供{rank:1:1}攻击护盾及40%力量，持续1回合。'), 0, 1, 1)
        row['skill'][1:] = [['caster_ap_shield',1.25,1,'FX60_SHIELD'],['strong',.4,1,'FX60_STRONG']]
        row['actionTargetGroups'] = [None]*3
        row['actionTargetPolicies'][1:] = ['ally_lane_all','ally_lane_all']
        row['actionTargetMaxTargets'][1:] = [-1, -1]
        row['actionTargetPolicyArgs'][1:] = [None, None]
        row['skillUp'] = [g for g in row['skillUp'] if g[0] == 0]
        magnitude(row, 1, 2.5, 1)
    elif family == 1212:
        edit(1, values={12: 4}, fixed={14: 1})
        edit(2, values={12: 1})
        row = edit(2, 13, fixed={5: 2}, replace=[('本路友军', '全队存活英雄')])
        for action in row['skill']:
            action[2] = 'all_heroes'
    elif family == 1804:
        row = sequence(edit(1, info='为本路所有友方各回复{rank:0:5}攻击力加自身{rank:0:6}最大生命的生命，提供2层净化并提高60%力量1回合。'), 0, 1, 2)
        row['skillUp'] = []
        row['skill'][1][7] = 2
        row['skill'][2][7] = .6
        for action in row['skill']:
            action[4] = 3000
        magnitude(row, 5, 3)
        magnitude(row, 6, .2)
        row = sequence(edit(2, info='对本路生命比例最低的敌人造成两段各{rank:0:5}攻击力的真实伤害，将其击退650距离并眩晕1回合。'), 3, 4, 5, 6)
        for action in row['skill'][1:]:
            action[3] = 0
        row['skill'][2][10] = 650
        magnitude(row, 5, 3)
        magnitude(row, 5, 3, 1)
    elif family == 1018:
        edit(1, values={4: 1}, info='强化下一次普攻，命中时对目标及身后450范围内的敌人各额外造成慎最大生命{rank:0:4}的物理伤害。')
        edit(1, 13, replace=[('，每次闪避敌方普攻为慎补充1次魂刃强化普攻', '')])
        edit(2, values={4: .2})
        edit(2, 13, replace=[('剑阵1回合', '剑阵2回合'), ('350范围', '650范围'), ('9000闪避', '25000闪避')])
    elif family == 1085:
        edit(1, values={4: 3, 5: .3}, info='将本路前排敌人击退800距离，造成{rank:0:4}攻击加自身最大生命{rank:0:5}的魔法伤害并眩晕2回合。自身双抗提高{rank:0:6}，持续2回合。')
        edit(2, info='原地嘲讽本路敌人并提高自身{rank:0:6}双抗，持续2回合。')
        edit(2, 13, fixed={4: .15, 5: 1.2}, replace=[('每承受3次', '每承受2次')])
    elif family == 1106:
        edit(1, info='突进至本路前排，对周围250范围最多3名敌人造成{rank:0:4}攻击魔法伤害，并施加{rank:0:5}衰弱2回合。')
        row = edit(1, 13, fixed={6: .3})
        row['formInfo'] += '醉拳额外伤害不超过古拉加斯最大生命的60%。'
        edit(2, values={4: 3}, fixed={5: .5}, info='投出酒桶，将本路最近的敌人击退600距离。对落点周围400范围所有敌人造成{rank:0:4}攻击魔法伤害并施加50%衰弱2回合。')
    elif family == 1108:
        edit(1, values={5: 5, 6: .2}, replace=[('250码', '600码'), ('{rank:0:5}攻击物理伤害并眩晕1', '{rank:0:5}攻击加自身{rank:0:6}最大生命的物理伤害并眩晕2')])
        row = edit(1, 13)
        row['formInfo'] = row['formInfo'].split('在场时')[0]
        edit(2, values={4: .4}, info='为自己及本路攻击最高的队友各提供波比最大生命{rank:0:4}的护盾，持续2回合。')
    elif family == 1112:
        edit(1, values={4: 0, 5: .45}, fixed={6: .15}, info='消耗15%当前生命，将本路最远敌人向前拉近700码撞向前排，对二者各造成扎克最大生命{rank:0:5}的魔法伤害。')
        edit(2, values={6: 0}, info='将本路最远敌人向前拉近300码撞向前排，对二者各造成{rank:0:4}攻击加自身{rank:0:5}最大生命的魔法伤害。')
        edit(2, 13, replace=[('每团回复{rank:0:4}最大生命', '每团回复{rank:0:4}最大生命，并为本路生命比例最低的队友回复扎克最大生命12%的生命')])
    elif family == 1205:
        edit(1, replace=[('突进至本路前排敌人旁，造成', '对本路前排敌人造成'), ('击退400并衰弱', '并衰弱')])
        edit(1, 13, fixed={4: .08}, info='每次普攻时回复自身最大生命的{rank:0:4}，并为周围500范围生命比例最低的队友回复茂凯最大生命20%的生命。')
        edit(2, 13, fixed={4: .25}, info='每次普攻对目标和周围350范围的敌人各额外造成茂凯最大生命{rank:0:4}的魔法伤害。')
    elif family == 1120:
        edit(1, cd=1, values={4: 1.8, 5: .15, 6: .35},
             info='为本路生命比例最低的友方回复凯尔{rank:0:4}攻击加{rank:0:5}最大生命的生命，净化1层，并提供凯尔最大生命{rank:0:6}的护盾，持续1回合。')
        ward = form_skill(cfg, hero, forms[1], 10)
        ward['rankSettingGrowth104'] = {}
        ward['manualFixedScale104'] = 1
        ward['manualEffectMultiplier'] = 1
        ward['manualDamageMultiplier'] = 1
        ward['actionTargetPolicies'] = ['ally_lane_lowest_hp_ratio_any']
        edit(1, 13, fixed={4: 1, 5: 1.5, 6: .75},
             info='每5回合进阶，任队长时每4回合。依次获得3000射程、普攻对本路全体造成100%攻击伤害、改为150%真实伤害并对周围敌人溅射75%真实伤害、清除并免疫常规负面效果。')
        edit(1, 11, info='使全队存活英雄无敌至本回合结束，免疫物理、魔法、真实伤害和持续伤害，仍会受到控制。')
        edit(2, 13, fixed={4: 2.1, 5: 2.25, 6: .9}, info='开战时射程变为1800，普攻对本路全体造成210%魔法伤害。第3次进阶后改为225%真实伤害并对周围敌人溅射90%真实伤害。第4次进阶清除并免疫常规负面效果。')
    elif family == 1131:
        edit(1, values={5: 5.5}, replace=[('每段造成伤害的命中都追加', '仅对首个受伤目标追加')])
        edit(1, 11, fixed={5: 5.5}, replace=[('每段命中追加', '仅对首个受伤目标追加')])
        edit(2, values={4: 2.5}, replace=[('攻击力最高的其他友军', '攻击力最高的两名队友'), ('该友军', '每名队友')])
        edit(2, 13, info='潮汐涌泉祝福两名队友，不再为队友提高移动速度。')
    elif family == 1133:
        edit(1, cd=1, values={4: .55}, info='为本路攻击最高的友方提供3层净化及莫甘娜最大生命{rank:0:4}的护盾，持续2回合。')
        edit(2, values={4: 4.5}, info='对本路前排与周围400范围的敌人各造成{rank:0:4}魔法伤害，眩晕前排1回合。为本路攻击最高的友军提供一次净化。')
    elif family == 1144:
        edit(1, values={4: 0, 5: 2, 6: 7.5}, info='对本路最远敌人造成{rank:0:6}物理伤害，对其余敌人各造成{rank:0:5}物理伤害。与最近的友军结成魂契，持续至下次施放。穿戴圣光双枪时伤害系数提高15%。')
        edit(2, values={4: 4, 5: 1.8})
        row = edit(2, 13)
        row['formInfo'] += '魂契追击为双方各回复实际伤害150%的生命。'
    elif family == 1045:
        edit(1, replace=[('与目标自身{rank:0:5}暴击。期间宿主下一次命中敌人的主动伤害技能使所有命中的敌人沉默1回合。每名敌人仅触发一次。', '。')])
        edit(1, 13, replace=[('追加宿主55%攻击＋璐璐3%', '连续发射3枚，每枚造成宿主75%攻击＋璐璐5%')])
        edit(2, replace=[('最高攻其他友军', '最前排队友'), ('目标自身{rank:0:5}暴击', '200%双抗')])
        edit(2, 13, replace=[('最高攻其他友军', '最前排队友')])
    elif family == 1071:
        edit(1, fixed={5: 1}, replace=[('{rank:0:5}，移动速度提高30%', '100%，移动速度提高80%')])
        edit(1, 13, replace=[('300范围最近的敌人追加95%', '450范围所有敌人追加180%')])
        from siege_forms import configure_siege
        configure_siege(cfg, hero, forms[2], 'orianna')
    elif family == 1081:
        edit(1, cd=1, values={5: 4})
        edit(1, 13, info='本路每有敌人被施加眩晕，自身获得15%力量2回合，最多3层。不再触发霜寒涅槃。')
        edit(2, info='寒冰法球对当前目标及周围450范围的敌人各造成{rank:0:4}攻击魔法伤害并眩晕1回合，紧接着对主目标射出冰刺造成{rank:0:5}攻击魔法伤害。')
    elif family == 1093:
        edit(1, values={4: 3.5, 5: 0}, info='从自身与壁垒搭档处同时射出炫光，分别对周围450范围敌人造成塔里克双抗之和{rank:0:4}的魔法伤害并眩晕1回合。两道同时命中则眩晕2回合。')
        edit(2, values={4: 1.65, 5: .16}, info='自身和壁垒搭档分别攻击各自面前最近的敌人，造成塔里克双防之和{rank:0:4}的魔法伤害并眩晕1回合。命中同一目标时额外施加35%破甲2回合。随后为双方各回复塔里克{rank:0:5}最大生命。')
        edit(2, 11, info='解除自身和壁垒搭档的负面状态，分别获得塔里克{rank:0:4}最大生命的护盾和40%直接伤害减免，持续2回合。期间一方普攻时，另一方对同一目标协同普攻一次。')
        edit(2, 13, info='开战与本路攻击最高的其他友方英雄建立壁垒链接。双方的攻击、物防、法防、命中、闪避、暴击和韧性各取链接前双方较高的面板值。搭档阵亡或分路改变时重新链接。')
        forms[2]['termNotes'] = {'壁垒': '共享七项面板属性。生命独立，额外普攻不会相互触发。', '星界圣域': ''}
    elif family == 1094:
        edit(1, replace=[('与5000闪避2回合，盾存期间提高30%攻击', '2回合')])
        edit(1, 13, replace=[('350范围','550范围'), ('击退320并施加30%', '击退650并施加60%')])
        edit(2, replace=[('最高攻其他友军（无则自身）', '攻击最高和位置最前的两名队友（仅一名时只给该队友，无则自身）'), ('提高30%攻击', '提高60%攻击和80%移速')])
        edit(2, 13, info='本路友军移速提高30%、闪避提高3000，不再卷起旋风。')
    elif family == 1095:
        edit(1, replace=[('；同时缩短本路最高攻其他友军全部主动技能1回合冷却', '')])
        edit(1, 13, info='每回合结束时，使本路小技能剩余冷却最长的两名队友各缩短2回合小技能冷却，并赋予3000命中1回合。')
        edit(2, info='对当前目标及周围300范围内最多3名敌人造成{rank:0:4}魔法伤害并眩晕1回合，使本路小技能剩余冷却最长的其他友方英雄立即结束小技能冷却。')['name'] = '时间扭曲'
        edit(2, 11, fixed={4: 1}, info='全场存活友方英雄各回复本回合开始至今损失生命的{rank:0:4}，随后各自重复最近一次普攻或小技能。')['name'] = '昨日重现'
        from learn_forms import learn_affinity
        learn_affinity(cfg, hero, ('昨日重现', '回复量'), ('时间扭曲', '伤害'))
        edit(2, 13, info='本路攻击最高的其他友方英雄（无则自身）施放小技能后，在回合结束时额外施放一次。每回合限一次，额外施法不触发回响。')['name'] = '时光回响'
    elif family == 1136:
        edit(1, 13, info='施放主动技能后，下次普攻连射两枪，每枪各算一次普攻，造成220%攻击物理伤害并缩短全部主动技能1回合冷却。涤魂双枪激活且同路存在友方赛娜时，双枪两发均额外获得1500点暴击。')
        edit(2, replace=[('、后方300范围最多2名敌人造成{rank:0:5}攻击物伤，均', '，并')])
        edit(2, 13, replace=[('95%', '180%')])
    elif family == 1142:
        edit(1, values={4: 4, 6: .25}, replace=[('后跃200获得4500命中1回合，对本路最多3名敌人（优先含宿命猎物）', '获得4500命中1回合，对宿命猎物（无则本路前排）'), ('生命部分不暴击', '生命部分不暴击，最多为狼灵攻击的400%')])
        edit(2, info='后跃200获得4500命中1回合，对本路最多3名敌人（优先宿命猎物）造成{rank:0:4}攻击物理伤害。清除狼灵负面状态，给狼灵和本路生命比例最低的队友各回复其最大生命的35%。')


def cast(battle, owner, kind, skill):
    """Only use the custom cast path when an action list cannot express a swap."""
    v = skill['skills'][0]
    if kind in ('guard_guide', 'guard_rain', 'guard_lantern'):
        allies = battle.rework_allies(owner)
        if kind == 'guard_guide':
            allies = sorted((u for u in allies if u is not owner and battle.hero(u)),
                            key=battle._get_damage, reverse=True)[:1]
        else:
            allies = sorted((u for u in allies if kind == 'guard_lantern' or battle.hero(u)),
                            key=lambda u:u['hp']/u['hp_max'])[:2]
        if not allies:
            return False
        first = allies[0]
        if kind == 'guard_lantern':
            battle.add_purify_charges(first, 2)
            battle.ranged_shield(owner, first, v[4]*(battle._get_de_ph(owner)+battle._get_de_ma(owner)))
        else:
            for target in allies:
                withhold = target is not first
                if withhold:
                    battle.state(owner)['soraka_secondary'] = True
                try:
                    battle._injured(target, battle._heal_channel_value(owner, v[4]), 4, source=owner)
                finally:
                    battle.state(owner).pop('soraka_secondary', None)
            battle.add_purify_charges(first, 1)
            if kind == 'guard_guide':
                battle._add_buff(first, 'hitup', 1, 10000, source=owner)
                battle._add_buff(first, 'strong', 1, .6, source=owner)
        return True
    lane = battle.six_star_lane(owner, front=True)
    if not lane:
        return False
    first = lane[0]
    if kind == 'guard_judgement':
        first = battle.ranged_high(u for u in lane if battle.hero(u)) or first
        enhanced = battle._purify_layers(first) > 0 or battle._rooted(first)
        if battle.ranged_hit(owner, first, v[4]):
            if battle.hero(first):
                battle._add_manual_battle_stack(owner, 'defense', v[5], -1)
            if first['hp'] > 0:
                if enhanced:
                    first['_no_purify_until107'] = battle.round_index + 3
                    battle._remove_buff(first, 'purify')
                    battle._remove_all_good(first)
                battle._check_move(first, True, max(0, abs(owner['pos']-first['pos'])-125), forced=True)
                battle.control(owner, first, 'stun', 3 if enhanced else 1)
    elif kind in ('guard_conduct','guard_repel'):
        if kind == 'guard_repel':
            first = min(lane, key=lambda u: abs(u['pos']-owner['pos']))
            battle.ranged_push(first, 700)
            battle.control(owner, first, 'stun', 2)
        battle.ranged_status(owner, first, 'weak', 1, v[4])
        battle.ranged_status(owner, first, 'sunder', 1, v[5])
        battle.ranged_state(first, ('master_conductive', battle.state(owner)['index']), 2, debuff=True,
                            owner=owner, ratio=v[6] if kind == 'guard_conduct' else .06)
    elif kind in ('guard_sun', 'guard_spin'):
        battle.dash(owner, first)
        if battle._skill_motion_interrupted(owner):
            return True
        sun = kind == 'guard_sun'
        for _ in range(1 if sun else 3):
            for target in battle.ranged_foes(owner, first if sun else owner, 400):
                battle._native_damage(owner, target, v[4], 2 if sun else 1)
                if battle._ability_last_hit and target['hp'] > 0:
                    if sun:
                        battle.control(owner, target, 'stun', 1)
                    elif target is first and not _:
                        battle.control(owner, target, 'silence', 1)
        if sun:
            battle._add_buff(owner, 'steel', 2, v[5], source=owner)
        else:
            battle.ranged_shield(owner, owner, v[5]*owner['hp_max'])
    elif kind in ('guard_lens', 'guard_double'):
        lens = kind == 'guard_lens'
        if lens:
            first = min(lane, key=lambda u: u['hp'])
        for i in range(2 if lens else 4):
            if min(owner['hp'], first['hp']) <= 0:
                break
            battle._native_damage(owner, first, v[4], 2 if lens else 1)
            if lens and battle._ability_last_hit:
                if i:
                    battle.control(owner, first, 'stun', 1)
                else:
                    battle._remove_buff(first, 'shield')
    else:
        raise ValueError(kind)
    return True
