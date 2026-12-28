"""Specializations for growth, summon and composition heroes.

Use private skill rows so the original skill, ranks, cooldown clocks and
equipment binding still work for a second copy on either team. Numeric
arguments below are final at rank 10 for scaling attacks.
"""
from copy import deepcopy
from battle_forms import form_skill


def form_c(unit):
    """Only queried from the owning skill's handler, also for summoned copies."""
    value = unit.get('battle_form') if unit else None
    return 1 if value == 'spec1' else 2 if value == 'spec2' else 0


def _retain(row, keep):
    """Compact parallel targeting/level arrays along with removed actions."""
    indices = {old: new for new, old in enumerate(keep)}
    row['formActionIndices'] = list(keep)
    for key in ('skill', 'actionTargetPolicies', 'actionTargetLocks', 'actionTargetGroups',
                'actionTargetMaxTargets', 'actionTargetPolicyArgs'):
        if row.get(key):
            values = row[key]
            row[key] = [values[i] if i < len(values) else None for i in keep]
    if row.get('actionTargetLocks'):
        row['actionTargetLocks'] = [indices.get(i) for i in row['actionTargetLocks']]
    for args in row.get('actionTargetPolicyArgs', ()):
        if args and 'centerActionIndex' in args:
            args['centerActionIndex'] = indices.get(args['centerActionIndex'], 0)
    for key in ('skillUp', 'skillUpPaths'):
        if row.get(key):
            row[key] = [[indices[a], b, c] for a, b, c in row[key] if a in indices]


def _patch(row, text, values=(), *, prep=None, cd=None, reach=None, keep=None):
    for index, value in enumerate((prep, cd, reach)):
        if value is not None:
            row['pl'][index] = value
    for i, j, amount in values:
        # Keep the existing linear 50% -> 100% rank curve for scaled parts.
        growth = next((g for g in (row.get('skillUp') or ()) if g[:2] == [i, j] and g[2]), None)
        row['skill'][i][j] = amount if growth is None else amount / 2
        if growth is not None:
            growth[2] = amount / 18
    if keep is not None:
        _retain(row, keep)
    row['formInfo'] = text
    row.pop('rankGrowth104', None)  # authoring metadata describes the old operands
    return row


def _morde(cfg, hero, form):
    simple = cfg['system_simple']
    variants = simple['bond_skill_variants_104']
    templates = variants[hero['id']]['b055']
    for slot, key, text in (
        (10, 'skill', '对本路所有敌人造成{rank:0:4}攻击力的真实伤害，将实际扣除的生命总量转为自身护盾，持续2回合。'),
        (11, 'leader_skill', '对全场生命比例最低的敌方英雄施加冥界召唤印记3回合，再造成500%攻击力的真实伤害。目标在此期间阵亡时，收取继承其开战属性150%的永久亡魂。永久亡魂优先于短暂亡魂。'),
    ):
        row = form_skill(cfg, hero, form, slot)
        sid = row['id']
        row.clear()
        row.update(deepcopy(cfg['skill'][templates[key]]))
        row.update(id=sid, formInfo=text)
        row.pop('bond_power_rate_104', None)
    passive = form_skill(cfg, hero, form, 13)
    sid, res = passive['id'], passive['res']
    passive.clear()
    text = ('亲手击杀敌方英雄时，收取继承其开战属性80%的亡魂，存续3次行动，已有短暂亡魂时不会替换。'
            '亡魂保留死者原小技能与被动，不能召唤、复制、死后续战、永久夺取属性、替死、缔结守护或赋予全队无敌。')
    passive.update(id=sid, res=res, name='亡魂契约', info=text, formInfo=text,
                   pl=[0, 0, 4000, 0, -1, 1], skill=[['manual_ability', 'dec_morde_p', 1, 'FX60_MAGIC']], skillUp=[])
    bond = next(row for row in simple['bonds_104'] if row['id'] == 'b055')
    bond['benefits']['A_1137'] = {'stats': {'ap': .32, 'hp': .32}}
    bond.pop('mechanism', None)
    bond.pop('focus', None)
    for aid in ('A_1137_5', 'A_1137_6'):
        for combination in list(variants.get(aid, {})):
            if 'b055' in combination.split('|'):
                del variants[aid][combination]


def configure(cfg, hero, forms):
    def normal(n, text, values=(), **params):
        return _patch(form_skill(cfg, hero, forms[n], 10), text, values, **params)

    def passive(n, text, values=(), **params):
        row = form_skill(cfg, hero, forms[n], 13)
        # Passives are instantiated at level one, independently of the active skill.
        fixed = {(i, j) for i, j, _ in values}
        if fixed and row.get('skillUp'):
            row['skillUp'] = [g for g in row['skillUp'] if tuple(g[:2]) not in fixed]
        return _patch(row, text, values, **params)

    card = int(hero['id'].split('_')[1])
    if card == 1137:
        _morde(cfg, hero, forms[1])
        forms[2]['stats'] = {'hp': .60, 'de_ph': .80, 'de_ma': .80}
        normal(2, '诅咒本路最近的敌人，净化自身并提高自身命中和暴击各{flat:3:2}点，持续1回合。对原目标造成{rank:5:1}攻击力的魔法伤害。',
               [(6, 1, 7.5)], keep=[0, 2, 3, 4, 5, 6])
    elif card == 1103:
        normal(1, '灼烧本路所有敌人2回合，每回合造成施加时{rank:0:1}攻击力的真实伤害。同时对最前方敌人造成{rank:1:1}魔法伤害并沉默1回合。', [(0, 1, 2), (0, 2, 2)])
        normal(2, '灼烧本路所有敌人8回合，每回合造成施加时{rank:0:1}攻击力的真实伤害。', [(0, 1, 1.5), (0, 2, 8)], keep=[0])
    elif card == 1132:
        normal(1, '原地召唤继承50%属性和被动的影分身，持续2回合。本人与本路每个分身各投一镖，攻击本路生命比例最低的敌人，造成发射者{rank:0:4}攻击力的物理伤害并叠加2层灭魂劫，上限15层。每层使目标所受伤害提高5%，生命低于50%时提高8%。', [(0, 4, 3.5)])
        normal(2, '原地召唤继承100%属性和被动的影分身，持续8回合，自身后退400。本人与本路每个分身各向本路全敌投一镖，对生命比例最低者造成发射者{rank:0:4}攻击力的物理伤害并叠加1层灭魂劫，其余敌人受到半额伤害。印记最多15层，每层使目标所受伤害提高5%，生命低于50%时提高8%。', [(0, 4, .90)])
    elif card == 1138:
        row = normal(1, '对本路当前目标造成{rank:0:1}魔法伤害并施加70%破甲1回合，触发同路集火，再将其拉近900。', [(0, 1, 4.5), (2, 3, 900)])
        row['skill'][0] = ['sunder_percent', row['skill'][0][1], 2, .70, 1, 'FX60_WEAK']
        from link_forms import install_carrier
        install_carrier(cfg, hero, forms[2])
    elif card == 1139:
        row = normal(1, '驱散全场生命比例最低的敌方英雄的全部增益，造成{rank:1:1}魔法伤害并眩晕2回合，附加中毒1回合，每回合造成{rank:2:3}攻击力的毒伤。', [(1, 1, 8)])
        row.update(sixStarMasterHeroTarget106=1, actionTargetMaxTargets=[1]*3)
        normal(2, '锁定全场生命比例最低的3名敌方英雄，不足时由召唤物补足，各造成{rank:0:1}魔法伤害并眩晕1回合，附加中毒1回合，每回合造成{rank:1:3}攻击力的毒伤。', [(1, 3, 1)], keep=[1, 2])
        row = passive(2, '受到弱化时净化本路友军，回复100%攻击力的生命，附加150%攻击力的护盾并提高45%力量，持续1回合。同时对敌人施加中毒1回合，每跳造成{rank:4:3}攻击力加目标5%最大生命的伤害，中毒期间所受伤害提高29.9%。', [(0, 1, 1), (2, 1, 1.5), (3, 1, .45)])
        row['sixStarExactHeal105'] = True
        row['actionTargetPolicies'] = ['ally_lane_all'] * 4 + [None]
        row['actionTargetMaxTargets'] = [-1] * 4 + [9]
        row['skill'][0].insert(2, 0)
        row['skill'][2][0] = 'caster_ap_shield'
    elif card == 1310:
        for n, damage, pierce, desc in ((1, 1.7, 0, ''), (2, .7, 9/7, '每穿过一人，三段分别追加{wave:0}、{wave:1}、{wave:2}攻击的物理伤害。')):
            row = normal(n, '对本路全体敌人发动3次冲击，分别造成{rank:0:1}、{rank:1:1}、{rank:2:1}物理伤害。'+desc, [(i, 1, damage) for i in range(3)])
            row['steelWavePierce107'] = pierce
    elif card == 1082:
        normal(1, '向本路攻击力最高的敌人射出吹箭，造成{rank:0:4}魔法伤害。')
        normal(2, '向本路攻击力最高的敌人射出吹箭，造成{rank:0:4}魔法伤害，附加中毒3回合，每回合造成{rank:0:5}攻击力的毒伤，并致盲2回合。', [(0, 5, 1.5)], cd=1)
        for n, desc in ((1, '400范围敌人造成350%攻击力加目标15%最大生命的魔法伤害，生命部分不暴击。'), (2, '250范围敌人造成100%攻击力的魔法伤害。')):
            passive(n, '开战及每回合在本路布下1枚剧毒蘑菇，上限6枚。每第3次普攻附加致盲1回合。本路敌人普攻落空或向前突进时踩爆1枚蘑菇，对其及周围'+desc)
    elif card == 1209:
        passive(1, '本路友军闪避或敌方攻击落空时，对攻击者发射1枚必中飞镖，造成100%攻击力的魔法伤害，为该友军回复220%攻击力的生命。每回合最多触发3次。', [(0, 4, 1), (0, 5, 2.2)])
        passive(2, '本路友军或自身主动位移至少300距离后，下次普攻多射2枚飞镖，最多储存6枚。每镖造成150%攻击力的魔法伤害。', [(0, 4, 1.5)])
    elif card == 1309:
        row = normal(1, '优先锁定全场生命比例最低的1名敌方英雄，施加1层诅咒与{rank:1:3}虚弱3回合，再造成{rank:2:1}真实伤害。', [(2, 1, 5)])
        row.update(sixStarMasterHeroTarget106=1, actionTargetMaxTargets=[1]*3)
        normal(2, '优先锁定全场生命比例最低的3名敌方英雄，施加{rank:0:3}虚弱3回合，再造成{rank:1:1}真实伤害。', [(2, 1, .8)], keep=[1, 2])
        row = passive(2, '自身回合开始时若带有控制或负面状态，为全队施加2层净化，并提高20000韧性与1936闪避，持续2回合。', [(1, 2, 20000)], cd=1)
        for key in ('skill','actionTargetGroups','actionTargetLocks','actionTargetMaxTargets','actionTargetPolicies','actionTargetPolicyArgs'):
            row[key].append(deepcopy(row[key][0]))
    elif card == 1003:
        normal(1, '对本路当前目标造成{rank:0:1}魔法伤害并眩晕1回合。目标带有涌动时，向周围500范围最多4名其他敌人弹射同额伤害与眩晕。', [(0, 1, 3)], prep=0, keep=[0, 1])
        normal(2, '对本路当前目标造成{rank:0:1}魔法伤害，自身获得{rank:1:1}最大生命的护盾，持续2回合。', [(0, 1, 9.5), (2, 1, .35)], keep=[0, 2])
    elif card == 1005:
        shared = '对本路当前目标造成{linear:90}物理伤害并施加{scale:0.0:19.095016799}破甲2回合，原地留下'
        end = '分身到期或阵亡时，本体回复10%最大生命并缩短本技能1回合冷却。'
        normal(1, shared+'继承110%属性的分身，存续4次行动，本体后退200。'+end)
        normal(2, shared+'继承150%属性的分身，进场嘲讽2回合，存续2次行动，本体不后退。'+end+'同时对分身周围400范围敌人造成350%物理伤害。')
        passive(2, '本体释放队长技能时，存活的分身也会释放队长技能。')
    elif card == 1011:
        row = normal(1, '对本路当前目标造成{linear:275}物理伤害。暴击时对周围450范围其他敌人溅射等额伤害，并获得3000暴击2回合。')
        row['rankSettingGrowth104']['manualFixedScale104'] = [2.75/1.9, 2.75/1.9/9]
        normal(2, '对本路当前目标造成{linear:180}物理伤害，暴击时获得3000暴击2回合。施放前生命低于75%时，吃下橘子清除负面状态，并回复{part:orange_heal_ap:150}攻击力加15%最大生命。', cd=0)
    elif card == 1014:
        from siege_forms import configure_siege
        configure_siege(cfg, hero, forms[1], 'heimer')
        normal(2, '部署1座继承自身{rank:0:1}属性的炮台，存续4次行动，上限4座。对当前目标造成{rank:1:1}魔法伤害，随后本路己方炮台协同发射180%炮台攻击力的激光。', [(0, 1, 1), (0, 3, 4)], keep=[0, 1])
        passive(2, '施放主动技能后，若场上己方炮台至少1座且未满4座，额外部署1座继承100%属性的炮台，存续4次行动，射程1000，不移动，每回合回复30%最大生命。', [(0, 12, 1), (0, 13, 4), (0, 14, 4)])
    elif card == 1027:
        normal(1, '打击本路最前排及后方最近共最多2名敌人，各造成{rank:0:4}魔法伤害。每命中一名敌方英雄获得1层超凡邪力，直接击败敌人额外获得2层。', [(0, 4, 4.5)])
        passive(1, '每层超凡邪力永久提高3%攻击力与180暴击，参与击败敌方英雄额外获得3层。开战及每过2个自身回合降下扭曲空间，对敌方前中排320范围敌人造成400%魔法伤害并眩晕1回合。')
        passive(2, '每层超凡邪力永久提高10%攻击力与260暴击，参与击败敌方英雄额外获得3层。开战及每过2个自身回合降下扭曲空间，对敌方前中排320范围敌人造成115%魔法伤害并眩晕1回合。')
    elif card == 1036:
        normal(1, '对当前目标造成{linear:200}魔法伤害，外加目标当前生命{part:current_hp:35}的魔法伤害，额外伤害上限为自身攻击力的900%。两项合成一次攻击。')
        row = normal(2, '对当前目标造成{scale:0.0:197.1463647151}魔法伤害，命中后眩晕2回合并施加60%虚弱2回合。')
        row['manualEffectMultiplier'] = 1
        row['rankSettingGrowth104'].pop('manualEffectMultiplier', None)
        passive(2, '受到伤害损失生命且生命低于35%时，获得净化并免疫伤害1回合，跳过下次行动。', cd=3)
    elif card == 1040:
        row = normal(1, '对当前目标造成{rank:0:1}魔法伤害，召唤1株攻击继承160%、生命与双抗继承{rank:1:1}的植物，射程850，不能疗愈。普通技能与队长技能合计上限3株，超出时替换最早的植物。', keep=[0, 2])
        row['captainSummonMultiplier'] = 1
        row = normal(2, '眩晕当前目标1回合，召唤1株攻击继承{rank:1:1}、生命与双抗继承160%的植物，射程550，疗愈回复量翻倍。普通技能与队长技能合计上限3株，超出时替换最早的植物。', keep=[1, 2])
        row['captainSummonMultiplier'] = 1
        for n in (1, 2):
            captain = form_skill(cfg, hero, forms[n], 11)
            captain['captainSummonMultiplier'] = 1
            for action in captain['skill']:
                if action[0]=='summon': action[1] = .8
            captain['formInfo'] = ('对当前目标及其周围450范围最多3名敌人连续造成180%和260%魔法伤害，第二段命中后眩晕1回合，在主目标位置召唤2株荆棘植物，与普通技能共用3株上限。'
                                   + ('攻击继承160%，射程850，不能疗愈。' if n==1 else '生命与双抗继承160%，疗愈回复量翻倍。'))
    elif card == 1049:
        shared = '突进至本路前排敌人面前，对其及周围300范围最多'
        tail = '。自身获得{rank:0:7}最大生命护盾2回合。'
        for n, count, effect, basic, duration in ((1, 5, '叠加4层霜冻', '仅自身', 1), (2, 3, '施加65%破甲2回合', '自身与本路友军', 2)):
            normal(n, shared+str(count)+'名敌人造成{rank:0:4}攻击力加{rank:0:5}自身最大生命的魔法伤害，生命部分不暴击，并'+effect+tail, [(0, 6, 4 if n == 1 else 0)])
            passive(n, '开战及每3回合获得2回合冰甲，提高65%双抗并免疫衰弱。'+basic+'普攻命中叠加2层霜冻，满4层消耗并眩晕目标'+str(duration)+'回合，同一目标每3回合最多触发1次。')
    elif card == 1063:
        normal(1, '双牙共造成{rank:0:4}魔法伤害，附加中毒4回合，每回合造成{rank:0:5}攻击力的毒伤。目标被缚地或眩晕时，直伤翻倍、必中，并按实际伤害的45%治疗自身。', [(0, 5, 1.8)])
        passive(1, '命中不再施加缚地毒瘴。当敌方主动位移被已有的缚地毒瘴阻断时，仍可追射双生毒牙。')
        normal(2, '向500范围内当前目标连刺两记毒牙，共造成{rank:0:4}魔法伤害。目标被缚地或眩晕时，直伤提高到5倍、必中，并按实际伤害的65%治疗自身。', [(0, 5, 0)], reach=500)['fixedCastRange107'] = True
    elif card == 1068:
        normal(1, '对当前目标造成{rank:0:4}魔法伤害，叠加3层炽热之焰。', [(0, 4, 5.5)])
        passive(1, '技能命中叠加炽热之焰3回合，每层每回合造成40%攻击力的灼伤。满3层立即消耗并引发烈焰新星，对目标造成其25%最大生命的魔法伤害，至多为自身攻击力的800%，不暴击。')
        normal(2, '对当前目标及周围500范围最多3名敌人各造成{rank:0:4}魔法伤害并叠加1层炽热之焰。施放前已有灼烧或炽热之焰的敌人被命中时直接叠满3层。', [(0, 4, 1.6)])
    elif card == 1073:
        normal(1, '突进撕咬本路当前目标，回复{rank:0:5}最大生命并造成{rank:0:4}魔法伤害。对召唤物改为造成{rank:0:6}真实伤害。', [(0, 6, 15)])
        passive(1, '本路敌方召唤物阵亡时获得3层饱腹，敌方护盾被击破时获得1层饱腹，每次回复8%最大生命。饱腹上限4层，每层提高20%双防。')
        normal(2, '突进撕咬本路当前目标，回复{rank:0:5}最大生命并造成{rank:0:4}魔法伤害。若目标有盾，吞碎其全部护盾，额外造成碎盾量150%的真实伤害并获得等额护盾2回合。', [(0, 5, .30), (0, 7, 1.5)])
    elif card == 1074:
        normal(1, '突进至本路前排敌人面前，对周围300范围敌人造成{rank:0:4}魔法伤害，每命中1名敌人回复{rank:0:6}自身最大生命。', [(0, 5, 0), (0, 6, .1)])
        passive(1, '每次受到敌方直接攻击，缩短小技能1回合冷却，每回合最多2次。被自身主动技能命中的敌人陷入绝望2回合，受到的魔法伤害提高60%。', [(0, 4, .6)])
        normal(2, '对自身周围250范围敌人造成{rank:0:4}魔法伤害并施加25%衰弱2回合。每命中1名敌人回复{rank:0:6}自身最大生命。', [(0, 4, 4)], cd=0, reach=250)['fixedCastRange107'] = True
    elif card == 1077:
        normal(1, '震击当前目标，造成{rank:0:4}攻击力加{rank:0:5}当前物防的魔法伤害。命中后提高自身25%力量和3000命中，持续2回合。', [(0, 5, 4.5)])
        passive(1, '开战及每3回合获得22%最大生命护盾2回合。持盾期间提高80%物防。', [(0, 6, 0)])
        passive(2, '开战及每3回合获得{rank:0:4}最大生命护盾2回合。持盾期间受到的暴击伤害降低35%。', [(0, 4, .55), (0, 5, 0)])
    elif card == 1079:
        normal(1, '链接前方550范围生命比例最低的一名敌方英雄，造成{rank:0:4}魔法伤害并按实际生命伤害的{rank:0:5}治疗自身。若目标生命低于50%，额外造成其{rank:0:6}已损生命的魔法伤害并沉默1回合。', [(0, 4, 6), (0, 6, .35)])
        normal(2, '链接本路750范围最多5名敌人，各造成{rank:0:4}魔法伤害并按实际生命伤害总量的{rank:0:5}治疗自身。', [(0, 4, 2.8), (0, 5, 1.2), (0, 6, 0)], reach=750)
    elif card == 1090:
        normal(1, '突进撞击本路最前排，造成自身当前物防{rank:0:4}的魔法伤害，嘲讽本路最前方最多2名敌人，并提高自身90%物防，持续2回合。', [(0, 4, 2.6)])
        passive(1, '物防提高35%，将当前物防的65%转化为额外攻击力。受到普攻或物理技能直接命中时，反弹当前物防40%的魔法伤害，暴击时改为80%。', [(0, 5, .65), (0, 6, .4), (0, 7, .8)])
        passive(2, '物防提高35%，将当前物防的25%转化为额外攻击力。被敌方普攻或物理技能直接命中时，反弹当前物防125%的魔法伤害，暴击时改为275%。', [(0, 6, 1.25), (0, 7, 2.75)])
    elif card == 1096:
        red = '红牌对目标及周围300范围敌人造成{rank:0:5}魔法伤害并施加30%破甲2回合。'
        blue = '蓝牌造成{rank:0:6}魔法伤害并缩短命运降临1回合冷却。'
        normal(1, '按红、蓝、黄循环切牌。'+red+blue+'黄牌造成{rank:0:4}魔法伤害并眩晕1回合。', [(0, 4, 1), (0, 5, 5)])
        normal(2, '按黄、红、蓝循环切牌。黄牌造成{rank:0:4}魔法伤害并眩晕1回合。'+red+
               '蓝牌造成{rank:0:6}魔法伤害并缩短本路友方英雄1回合小技能冷却。')
        row = form_skill(cfg, hero, forms[2], 11)
        row['name'] = '命运抽选'
        from learn_forms import learn_affinity
        learn_affinity(cfg, hero, ('命运抽选', '首张王牌伤害'))
        _patch(row, '随机使一名其他友方英雄立即施放自己的队长技，优先本路。所有存活队友均被选过前不会重复。'
               '随后向全场敌人各打出三张王牌，首张造成{rank:0:4}魔法伤害，另两张各造成{rank:0:5}魔法伤害。',
               [(0, 4, 1.4), (0, 5, .85)])
        passive(2, '开战、换路或参与击败敌方英雄时掷出3至6点骰子，参与击败固定6点。每点提供7%力量和700暴击，持续2回合。掷出6点时，本路攻击最高的其他友方英雄（无则自身）立即额外施放一次小技能。')
    elif card == 1098:
        normal(1, '对本路主目标造成{rank:0:4}魔法伤害。其周围100范围内没有其他敌人时伤害提高到3倍。', [(0, 4, 3.5)])
        normal(2, '对本路主目标及其周围450范围内最多5名敌人各造成{rank:0:4}魔法伤害。')
        passive(2, '每场首次受到致死伤害时，若己方还有其他存活英雄，保留1点生命，立即连续施放3次荒芜，随后阵亡。')
    elif card == 1099:
        for n, rate, dot in ((1, .3, '每层每回合造成85%攻击力的毒伤'), (2, 1.5, '每层降低5%物防')):
            normal(n, '对当前目标及周围300范围敌人造成{rank:0:4}物理伤害并各叠2层死亡毒液。随后引爆本路所有带毒敌人的毒液，每层造成{rank:0:5}物理伤害，不消耗层数。满6层目标额外受到自身{rank:0:6}最大生命的真实伤害。', [(0, 5, rate)])
            passive(n, '普攻与技能命中叠加1层死亡毒液3回合，上限6层，'+dot+'。本路带毒敌方英雄阵亡时，获得5000闪避1回合并重置毒性爆发冷却。')
    elif card == 1109:
        normal(1, '对当前目标造成{rank:0:4}魔法伤害。每第2次施放进入猩红冲刺，伤害提高50%且无视目标30%魔防。', [(0, 4, 6), (0, 5, 0), (0, 6, 0)])
        normal(2, '对本路生命比例最高的敌方英雄造成{rank:0:4}魔法伤害，回复自身{rank:0:5}攻击力加{rank:0:6}已损生命。自身满血时改为治疗本路生命比例最低的友方英雄。', [(0,4,3.8),(0,5,2.5),(0,6,.18)])
        _patch(form_skill(cfg,hero,forms[2],11), '对本路所有敌人造成{rank:0:4}攻击力加目标{rank:0:5}当前生命的魔法伤害（生命附伤不暴击，最多计自身500%攻击力）。将实际扣血总量的50%用于治疗自身，随后按最大生命比例重新分配全队存活英雄的当前生命。', [(0,4,3.8),(0,5,.22)], reach=3001)
        passive(2, '最大生命的5%转化为额外攻击力，额外攻击力的180%转化为额外最大生命。每回合结束时，按最大生命比例重新分配本路存活友方英雄的当前生命。')
        forms[2]['termNotes']={'猩红冲刺':'','血之瘟疫':''}
    elif card == 1114:
        shared = '从最近的敌人开始跨路弹射，最多命中5名，场上仅1名敌人时造成3倍伤害。首个目标受到{rank:0:4}魔法伤害，后续各受到{rank:0:5}魔法伤害。'
        end = '引导中不能移动、普攻或施放小技能。受到眩晕、沉默或死亡时中止并清空电荷。'
        normal(1, shared+'施放增加1层电荷，已有5层时改为站定引导，每次自身行动开始释放1道同样的闪电。'+end, [(0, 4, 5), (0, 5, 2.5)])
        normal(2, shared+'普通施放只造成上述伤害的60%，增加1层电荷。已有2层时改为站定引导，每次自身行动开始释放6道全额闪电。'+end)
        captain = form_skill(cfg, hero, forms[2], 11)
        captain['formInfo'] = '电荷少于2层时获得1层电荷，已达2层时立即释放3次全额连锁闪电。'
    elif card == 1117:
        normal(1, '对本路当前目标造成{rank:0:1}魔法伤害，对其周围200范围最近的2名其他敌人各造成{rank:1:1}魔法伤害。', [(1, 1, 1)], keep=[0, 1])
        row = normal(2, '对本路当前目标造成{rank:0:1}魔法伤害并眩晕1回合，施加65%衰弱2回合。', keep=[0, 2])
        row['skill'][1] = ['weak_percent', 0, 2, .65, 2, 'FX60_WEAK']
        row['skillUp'] = [v for v in row['skillUp'] if v[0] == 0]
        row['skill'].append(['stun', 0, 2, 1, 'FX60_STUN'])
        for key in ('actionTargetPolicies','actionTargetLocks','actionTargetGroups','actionTargetMaxTargets','actionTargetPolicyArgs'):
            row[key].append(deepcopy(row[key][1]))
        for n, radius, ratio in ((1, 600, 5.5), (2, 300, 1.5)):
            passive(n, f'本路每死亡1个敌方单位，对其周围{radius}范围的所有存活敌人造成{int(ratio*100)}%攻击力的魔法伤害。', [(0, 4, ratio)])
    elif card == 1124:
        normal(1, '在本路前排召唤2名沙兵，上限2名。已有2名时，改为回满全体沙兵生命、刷新存续并赋予1回合嘲讽，随后横扫前方350范围敌人，造成{rank:0:4}魔法伤害，施加30%破甲与25%虚弱2回合。')
        passive(1, '沙兵每累计承受2次敌方直接攻击，缩短自身剩余冷却最长的主动技能1回合冷却，并为本路最低血比友军回复自身12%最大生命。')
        passive(2, '每次普攻号令本路存活沙兵向前方600范围协刺，每名造成阿兹尔220%攻击力的魔法伤害并降低目标2000命中1回合。', [(0, 4, 2.2)])
    elif card == 1125:
        normal(1, '对本路当前目标造成{rank:0:4}魔法伤害，施加{rank:0:6}衰弱和{rank:0:7}破甲，持续2回合。', [(0, 4, 3.5), (0, 5, 0), (0, 6, .45), (0, 7, .45)])
        from siege_forms import configure_siege
        configure_siege(cfg, hero, forms[2], 'ziggs')
    elif card == 1126:
        shared = '对本路当前目标造成{rank:0:1}魔法伤害，对其周围250范围最近的2名其他敌人各造成{rank:1:1}魔法伤害。'
        normal(1, shared, [(0, 1, 9), (1, 1, 4.5)], keep=[0, 1])
        normal(2, shared+'将幸存者击退400码，主目标额外眩晕1回合。', [(0, 1, 3.25)])
        passive(2, '每经过5个战斗回合，永久提高自身造成的伤害55%，可叠加且不可驱散。', [(0, 4, .55)])
    elif card == 1127:
        shared = '对当前目标造成{rank:0:4}魔法伤害并施加恶意魔印。若已有该魔印，消耗魔印，改为造成{rank:0:5}真实伤害'
        normal(1, shared+'并沉默1回合。', [(0, 4, 3.5), (0, 5, 5.5)])
        passive(1, '自身闪避时召唤一个可施放小技能的分身，继承本体65%属性，存活3次行动。分身不再召唤分身，场上最多8个分身。', [(0, 4, .65), (0, 6, 1)])
        normal(2, shared+'。')
        passive(2, '自身或分身闪避时，召唤一个能施放小技能的分身，继承本体130%属性，存活4次行动。第2代分身不再召唤分身。每个本体的所有分身合计最多8个，超出时替换最早召唤的分身。', [(0, 4, 1.3), (0, 6, 2)])
    elif card == 1128:
        shared = '突进至本路敌方前排面前，提高自身{flat:1:2}暴击1回合，向本路1500范围内攻击力最高的敌方英雄投掷毒刃，造成{rank:2:1}物理伤害。没有合法英雄时选择最前排敌人。'
        normal(1, '在原地留下继承{rank:3:4}属性的魔盒，存在5次行动，首次攻击命中施加1层诅咒。'+shared, [(2, 1, 1), (3, 4, 1.6)], prep=0)
        row = normal(2, shared, [(2, 1, 8.5)], keep=[0, 1, 2])
        row['adjustedActionCount107'] = 3
        row.pop('sixStarBatchShacoBox105', None)
    elif card == 1134:
        normal(1, '对本路当前敌人造成{rank:0:1}魔法伤害并沉默2回合。自身获得{rank:1:1}攻击力的护盾，持续2回合。', [(1, 1, 6)], keep=[0, 1])
        row = normal(2, '对本路当前敌人造成{rank:0:1}魔法伤害，自身获得{rank:1:1}攻击力的护盾2回合。随后突进并对本路生命比例最低的敌人造成{rank:3:1}魔法伤害。', [(3, 1, 6)])
        row['skill'][0] = ['damage', row['skill'][0][1], 2, 'FX60_MAGIC']
    elif card == 1140:
        normal(1, '向本路最前方敌人掷出卷曲器，去程与回程各造成{rank:0:4}魔法伤害并叠加1层共振。', [(0, 4, 2.5)])
        shared = '普攻、卷曲器与相位打击命中叠1层共振。满3层时引爆，'
        end = '每引爆3次缩短时空断裂冷却1回合。每次行动开始记录生命和位置。'
        passive(1, shared+'造成450%魔法伤害、15%虚弱1回合，自身获得125%攻击力护盾2回合和2500闪避1回合。'+end, [(0, 4, 4.5)])
        passive(2, shared+'造成100%魔法伤害、50%虚弱1回合，自身获得400%攻击力护盾2回合和15000闪避1回合，并后撤350距离，同次行动最多后撤1次。'+end, [(0, 4, 1), (0, 5, 4)])
    elif card == 1143:
        shared = '驱动1条触手猛击目标及周围250范围最多3名敌人，造成{rank:0:4}物理伤害。抽魂期间，俄洛伊普攻命中该目标会额外驱动1条触手协击，造成'
        normal(1, '抽取本路前排灵魂并施加40%破甲，持续4回合。'+shared+'265%物理伤害。', [(0, 5, .4)])
        normal(2, '抽取本路前排灵魂2回合。'+shared+'450%物理伤害。', [(0, 4, 4.5), (0, 5, 0)])
        passive(2, '开战及每2回合在本路生长1条深海触手，常驻上限1条。触手每次猛击命中敌方英雄时，回复自身{rank:0:4}已损生命，每次行动最多3次。', [(0, 4, .15)])
    elif card == 1203:
        normal(1, '诅咒本路最大生命最高的一名敌方英雄并造成{rank:0:4}魔法伤害。若目标施放前已被自己诅咒，恢复{rank:0:5}攻击力的生命。', [(0, 4, 5.5)])
        passive(1, '对受诅咒的敌人造成伤害时，夺取其当前生命上限的10%，等量增加自身生命上限与当前生命。', [(0, 4, 0)])
        passive(2, '每次自身行动开始，本路每有一名受诅咒的敌人，永久提高自身入场生命、攻击和双抗各12%，层数无上限。', [(0, 4, .12)])
    elif card == 1214:
        normal(1, '向全场1名敌人投出1张牌，造成{rank:0:4}魔法伤害并施加{rank:0:5}衰弱2回合。', [(0, 4, 8.5)])
        passive(1, '每第2次伤害命中同一敌人时，窃取一种属性增益或神佑，保留剩余时间。若无可窃取增益，诅咒该敌人并造成170%真实伤害。')
        normal(2, '向全场最多4名不同敌人各投出1张牌，造成{rank:0:4}魔法伤害并施加{rank:0:5}衰弱2回合。', [(0, 4, 1.5), (0, 5, .7)], cd=1)
        passive(2, '每第4次伤害命中同一敌人时，若其没有可窃取的增益，诅咒该敌人并造成170%真实伤害。不再窃取增益。')
    elif card == 1217:
        shared = '每次造成{rank:0:4}魔法伤害并获得1层永久攻击增益。每次施放另获得1层{rank:1:2}攻击增益。'
        normal(1, '随机攻击本路敌人3次。'+shared, [(0, 4, 4)])
        normal(2, '优先攻击本路生命比例最低的敌方英雄，每参与击败一名敌方英雄，后续每次施放多攻击3次。'+shared, [(0, 4, 3.5)])
        for n in (1, 2):
            passive(n, '每次参与击败敌方单位，获得2层永久{rank:0:3}攻击增益。自然消散不计，层数无上限。'+('' if n == 1 else '参与击败敌方英雄时额外增加3次攻击。'))
    elif card == 1218:
        end = '阵亡或受到眩晕时中断并开始冷却，沉默不会中断引导。'
        for n, target, damage, heal in ((1, '全场生命比例最低的敌方英雄', 9, .8), (2, '全场所有敌人', 1.5, 1)):
            normal(n, '引导期间不移动、不普攻。每次自身回合结束，对'+target+'造成{rank:0:4}魔法伤害，回复实际生命伤害总量的{rank:0:5}。'+end, [(0, 4, damage), (0, 5, heal)])
        passive(2, '自身受到过量治疗时，为本路其他友军各回复过量部分90%的生命。原已满血的友军改为获得1层净化。')
    elif card == 1227:
        normal(1, '召唤1条继承自身160%属性的青蛇，存活7次行动，同时最多1条。随后诅咒本路最靠前的敌人。', [(0, 12, 1.6), (0, 13, 7)], keep=[0, 1])
        normal(2, '召唤1条继承自身50%属性的青蛇，存活2次行动，同时最多1条。随后诅咒本路最靠前的敌人并造成{rank:2:5}魔法伤害。', [(0, 12, .5), (0, 13, 2)])
        passive(2, '自身回合开始时，若本路有受诅咒的敌人且普通技能已就绪，对本路生命比例最低的受诅咒敌人造成900%魔法伤害。', [(0, 5, 9)])
    elif card == 1311:
        row = normal(1, '净化自身并获得神佑，提高{flat:2:2}命中和120%力量，持续2回合。', [(2, 2, 20000)], keep=[0, 1, 2, 3])
        row['skill'][3] = ['strong', 1.2, 2, 'FX60_STRONG']
        row['skillUp'] = [v for v in row['skillUp'] if v[0] == 2]
        normal(2, '净化自身并获得神佑2回合，回复自身{rank:2:1}最大生命。', keep=[0, 1, 5])
        passive(2, '自身行动前持有负面状态时，为全队净化，附加{rank:1:1}攻击力的护盾，提高75%力量和150%双防，并赋予神佑，持续1回合。', [(1, 1, 3.5), (2, 1, .75), (3, 1, 1.5)])
    elif card == 1998:
        for n, ratio in ((1, 2), (2, 1.4)):
            normal(n, '连续攻击本路敌人5次，每次重新选择目标，造成{rank:0:1}真实伤害。', [(i, 1, ratio) for i in range(5)], prep=0 if n == 1 else 3, cd=5 if n == 1 else 4)
        passive(1, '同路友军不再缩短真-幻影连打的冷却。', [(0, 4, 0)])
        passive(2, '施放小技能时，本路每有1名其他存活友军，含召唤物，缩短下次小技能的等待2回合，冷却最低为0。', [(0, 4, 2)])
    else:
        raise ValueError(f'Unknown growth hero {hero["id"]}')
