"""Guardian and role-change forms. Only the selected skill copy is edited.

Normal-skill magnitudes in the proposal are the level-ten values. Keep the
ordinary linear rank path (including item upgrades) in both combat engines.
"""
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
        description = info or row.get('rankInfoTemplate') or row['info']
        for old, new in replace:
            if old not in description:
                raise ValueError((family, row['name'], old, description))
            description = description.replace(old, new)
        row['formInfo'] = description.replace('\n', '')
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
        edit(1, 13, fixed={1: .5}, replace=[('75%', '50%'), ('n初始0', 'n开战时为上限')])
        edit(2, values={6: .5}, replace=[('本路所有敌人', '当前目标')])
        edit(2, 13, fixed={1: 1.5}, replace=[('本路随机一名存活敌人', '普攻目标'), ('75%', '150%')])
    elif family == 1208:
        edit(1, 13, fixed={1: 1.8, 2: 0}, info='受到治疗时，对本路攻击力最高的敌人造成有效治疗量180%的真实伤害。该伤害可被闪避。')
        edit(2, 13, info='不再反击。全队急救同时为全队存活英雄提供护盾。')
        edit(2, prep=0, values={4: 3, 5: .25}, info='净化全队所有存活友军并分别恢复{rank:0:4}攻击力的生命。全队存活英雄另获得护士最大生命{rank:0:5}的护盾，持续2回合。')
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
        edit(1, values={4: 0}, replace=[('回复自身{rank:0:4}最大生命；本路每有1名存活敌人，回复量提高20%（最多计5名）。', '')])
        edit(1, 13, fixed={10: .30}, replace=[('11.2%', '30%')])
        edit(2, values={4: .3})
        edit(2, 13, fixed={7: 0, 8: 0, 13: .05}, replace=[
            ('7%最大生命转为攻击力，彻底上市后提至9.8%。', ''), ('10%当前生命', '5%当前生命')])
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
