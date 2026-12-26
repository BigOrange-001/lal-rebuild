"""Focused edits that keep the existing six-star action shapes and skill IDs."""

from six_star_balance_105 import compound, endpoint, text, timing


def apply_promoted_upgrades(avatars, normal, captain, passive):
    avatars['A_1005_6']['role'] = '战士'
    for hero, prepare in ((1002, 1), (1004, 0), (1009, 1), (1012, 1), (1016, 1)):
        timing(normal(hero), warmup=prepare)
    for hero, action, index, value in (
        (1002, 0, 1, 1.35), (1012, 0, 4, 1.85), (1019, 2, 1, 2.10), (1021, 1, 1, 1.45),
    ):
        endpoint(normal(hero), action, index, value)
    for hero, indices, total in ((1009, (2, 3, 4), 3.10),):
        row = normal(hero)
        series = row['skill'][0]
        initial = sum(series[i] for i in indices)
        for i in indices:
            endpoint(row, 0, i, series[i]*total/initial)
    for hero, indices, total in ((1017, (0, 2, 4), 5.20),):
        row = captain(hero)
        initial = sum(row['skill'][i][1] for i in indices)
        for i in indices:
            endpoint(row, i, 1, row['skill'][i][1]*total/initial)
    captain(1001).setdefault('actionTargetPolicies', [None, None])[1] = 'enemy_lane_lowest_hp_ratio_hero_fallback_any'
    captain(1019)['skill'][-1][2] = -1
    row = captain(1014)
    endpoint(row, 1, 3, .75)
    row = normal(1010)
    for index in (0, 2):
        row['skill'][index][1] *= 1.35
    passive(1003)['modCondition'].pop('nearbyEnemies', None)
    gate = passive(1006)['modCondition']
    gate.pop('nearbyAllies', None)
    gate.pop('nearbyRadius', None)
    gate['otherHpBelow'] = .60
    gate = passive(1014)['modCondition']
    gate.pop('nearbyEnemies', None)
    gate.pop('nearbySummons', None)
    gate['masterOwnTurret106'] = True
    for hero in (1008, 1017):
        row = passive(hero)
        row['modCondition']['maxPerRound'] = 0
        timing(row, cooldown=0)
    timing(passive(1016), warmup=0, cooldown=0)
    row = passive(1020)
    row['modCondition'].pop('nearbyEnemies', None)
    row['modCondition'].pop('nearbyRadius', None)
    row['modCondition']['masterMelee106'] = True

    # Unified, contradiction-free descriptions for all 21 promoted six-star kits.
    text(captain(1001),
         '大幅提升自身精准2回合，优先裁决本路最低血比敌方英雄，造成{rank:1:1}攻击真伤并附加目标18%已损生命真伤（不暴击）；'
         '击败目标或命中沉默目标时，获得16%自身最大生命护盾2回合。')

    text(normal(1002),
         '对本路最多3名敌人造成{rank:0:1}物理伤害，施加{rank:0:3}破甲与{rank:1:3}虚弱1回合；'
         '普攻与寒冰箭命中叠加霜寒，满3层消耗并眩晕目标1回合。')
    text(captain(1002),
         '大幅提升自身精准2回合，对全场攻击力最高的敌方英雄造成{rank:1:1}魔法伤害并眩晕2回合。')

    text(normal(1003),
         '对本路当前目标造成{rank:0:1}魔法伤害并眩晕1回合，自身获得{rank:2:1}最大生命护盾2回合；'
         '目标带有涌动时，向周围300范围最多2名其他敌人弹射同额伤害与眩晕。')
    text(captain(1003),
         '对当前目标及周围300范围最多2名其他敌人，依次造成{rank:0:2}、{rank:0:3}、{rank:0:4}、{rank:0:5}魔法伤害，'
         '并按本次伤害总量的{rank:0:7}回复生命。')
    text(passive(1003),
         '施放主动技能后，对本路前排敌人造成{rank:0:5}攻击魔伤并附加涌动2回合，同时回复自身{rank:1:5}攻击生命。')

    endpoint(normal(1004), 0, 1, 1.50)
    endpoint(captain(1004), 0, 1, 4.50)
    endpoint(captain(1004), 3, 1, .45)
    captain(1004)['skill'][3][3] = 0
    endpoint(captain(1004), 4, 1, .45)
    # Keep Soraka's accuracy independent of both her panel and skill rank.
    # Apply before bonds and relics copy the kit. Full replacements own their actions.
    for row, hit in ((normal(1004), 10000), (captain(1004), 15000)):
        row['skill'][2] = ['stat_flat', 'hit', hit, 1, 'FX60_HIT']
        row['skillUp'] = [entry for entry in row.get('skillUp') or [] if entry[0] != 2]
        row.setdefault('rankFixedPaths105', []).append([2, 2])
    text(normal(1004),
         '治疗本路生命值最低的英雄，治疗量为恢复基数的{rank:0:1}。净化目标并提高其{flat:2:2}点命中，持续1回合。')
    text(captain(1004),
         '治疗并净化全体友军，治疗量为恢复基数的{rank:0:1}。全体命中提高{flat:2:2}点，同时提高相当于索拉卡{rank:3:1}韧性的韧性并获得{rank:4:1}力量，持续1回合。')
    text(passive(1004),
         '治疗其他友方英雄后若其生命未满，额外为其回复{rank:0:5}攻击＋{rank:0:6}自身最大生命的生命。'
         '主动治疗溢出的60%转为2回合护盾；真-祈愿命中生命低于45%的友军时，赋予其30%直伤减免1回合。')

    normal(1005)['sixStarManualText106'] = 'wukong_n'

    text(passive(1006),
         '治疗其他友方英雄后若其生命不高于60%，额外为其回复{rank:0:5}攻击生命并提供{rank:1:6}自身最大生命护盾2回合。'
         '施放主动技能后，下次普攻奏响断奏和弦，追加120%攻击魔伤并使目标伤害降低30%持续1回合。')

    text(captain(1007),
         '获得{rank:0:1}最大生命护盾2回合，对当前目标及周围300范围敌人造成{rank:1:1}物理伤害并眩晕1回合；'
         '本路每名带有力量的友军使本次伤害提高15%，施放后号令本路友军各协同普攻一次。')

    text(normal(1008),
         '对当前目标造成{rank:0:1}物理伤害，净化自身并获得{rank:1:1}最大生命护盾{flat:1:2}回合与5000闪避1回合；'
         '若护盾留存至下次自身行动开始，对原目标追加{rank:1:3}魔法伤害并眩晕其周围300范围敌人1回合。')
    text(passive(1008),
         '持有护盾期间每次闪避敌方攻击，对攻击者造成{rank:0:5}攻击魔伤并回复自身{rank:1:5}攻击生命。')

    text(normal(1009),
         '对当前目标依次造成{rank:0:2}、{rank:0:3}、{rank:0:4}三段物理伤害，施加决斗标记2回合，末击眩晕1回合；'
         '自身回复{rank:2:1}攻击＋6%最大生命的生命。')
    text(captain(1009),
         '对周围400范围敌人造成{rank:1:1}物理伤害并击退400（不击退带决斗标记的目标）；净化自身，'
         '获得{rank:2:1}最大生命护盾与{rank:3:1}力量2回合，并在2回合内免疫450外远程普攻、减免其55%主动技能伤害。')

    text(normal(1010),
         '对本路最多3名敌人造成{rank:0:1}魔法伤害，随后突进至前排敌人面前造成{rank:2:1}魔法伤害，命中的敌人受疗降低40%持续2回合；'
         '自身获得{rank:3:1}双防2回合。')
    text(passive(1010),
         '参与击败敌方英雄或直接击杀任意敌人时，获得{rank:0:4}力量2回合、缩短真-死亡莲华1回合冷却，'
         '并立即追放一次瞬步斩（追放击杀不再次触发）。')

    normal(1011)['sixStarManualText106'] = 'gangplank_n'

    text(passive(1012),
         '每次普攻缩短阿尔法突袭1回合冷却，每第2次普攻追加一记65%攻击物伤并再缩短1回合冷却。'
         '击杀敌人时重置阿尔法突袭冷却，回复{rank:0:5}攻击生命并获得{rank:1:5}攻击护盾2回合。')

    text(normal(1013),
         '将本路最远敌人拉至面前，眩晕1回合，施加{rank:2:3}虚弱与{rank:3:3}破甲1回合，并附加导电2回合：'
         '期间目标每次被本路友军命中，额外承受布里茨6%最大生命的魔伤（不暴击）。')

    text(normal(1014),
         '部署1座继承自身{rank:0:1}属性的炮台（上限4座），对当前目标造成{rank:1:1}魔法伤害并沉默1回合；'
         '施放后本路己方炮台协同发射75%炮台攻击的激光。')
    text(captain(1014),
         '部署1座继承自身{rank:0:1}属性的炮台（上限4座），对本路最多3名敌人各造成3次{rank:1:3}魔法伤害并施加{rank:2:3}虚弱1回合；'
         '施放后本路己方炮台协同发射75%炮台攻击的激光。')
    text(passive(1014),
         '施放主动技能后，若场上有至少1座己方存活炮台且未满4座，额外部署1座继承自身{rank:0:12}属性的炮台'
         '（存续2次行动，射程1000，不移动，每回合回复30%最大生命）。')

    text(normal(1015),
         '对当前目标造成{rank:0:1}魔法伤害，后撤400再突进回前排，依次造成{rank:3:1}、{rank:4:1}魔法伤害；'
         '自身获得{rank:5:1}双防2回合与5000闪避1回合。')

    text(normal(1016),
         '对当前目标连续造成2次{rank:0:1}物理伤害与1次{rank:2:1}魔法伤害，眩晕1回合，并按本次伤害的100%回复生命。')
    text(passive(1016),
         '本路至少有2名敌人处于眩晕（或仅剩1名敌人且处于眩晕）时，对本路眩晕敌人降下天雷造成{rank:0:4}攻击魔伤；'
         '暴击时延长目标眩晕1回合。')

    text(captain(1017),
         '对前方700范围敌人先造成{rank:0:1}物理伤害并施加{rank:1:3}破甲2回合，'
         '再造成{rank:2:1}物理伤害并施加{rank:3:3}虚弱2回合，最后重击造成{rank:4:1}物理伤害。')
    text(passive(1017),
         '自身技能对生命低于35%的敌人必定暴击。自身护盾破裂时，立即对攻击者造成{rank:0:5}攻击物伤并眩晕1回合。')

    text(normal(1018),
         '唤起魂刃强化接下来3次普攻，每次命中额外造成{rank:0:4}自身最大生命的物理伤害。')
    text(passive(1018),
         '施放主动技能后，自身获得{rank:0:4}最大生命护盾、{rank:0:5}双防与嘲讽2回合，并展开剑阵1回合：'
         '周围350范围友军获得9000闪避，每次闪避敌方普攻为慎补充1次魂刃强化普攻。')

    text(normal(1019),
         '将前方800范围最多3名敌人拉近，先施加{rank:1:3}破甲2回合再造成{rank:2:1}物理伤害，命中敌方英雄时额外叠加1层流血；'
         '每命中1名敌方英雄回复{rank:3:1}已损生命（最多{rank:3:2}）。')
    text(captain(1019),
         '大幅提升自身精准1回合，突进至本路最低血比敌方英雄面前造成{rank:2:1}真实伤害，目标流血时倍率提高至725.1%；'
         '击败敌方英雄时获得{rank:3:2}力量2回合，并立即对本路下一名最低血比敌方英雄继续连斩。')
    text(passive(1019),
         '普攻与技能伤害命中施加流血3回合（上限5层），每层每回合造成{rank:0:4}攻击持续伤害（对护盾3倍）。'
         '任意敌人叠满5层时触发血怒，本场永久提高{rank:0:5}攻击力与双防，且后续命中新目标直接叠满5层流血。')

    text(normal(1020),
         '突进至本路前排敌人面前，造成{rank:1:1}魔法伤害并眩晕1回合；自身获得{rank:3:1}双防2回合。')
    text(captain(1020),
         '对当前目标及周围300范围最多3名敌人造成{rank:1:1}魔法伤害，主目标眩晕2回合、其余眩晕1回合；自身获得{rank:3:1}双防2回合。')
    text(passive(1020),
         '持有双防增益期间受到近战攻击时，获得{rank:0:6}最大生命护盾2回合并眩晕攻击者1回合。'
         '被自身施加眩晕的敌人在本路受击时，额外承受蕾欧娜6%最大生命的魔伤（不暴击）。')

    text(normal(1021),
         '获得精准1回合，对当前目标造成{rank:1:1}物理伤害并叠加{rank:2:2}攻击增益（最多5层）；命中敌方英雄时缩短真-精准弹幕1回合冷却。')
    text(passive(1021),
         '每累计3次命中敌方英雄，对其造成{rank:0:5}攻击魔伤（未满5层攻击增益前每回合最多1次，叠满5层后无每回合次数限制）。')


def apply_skin_tuning(normal, captain, passive):
    row = captain(1311)
    compound(row, 'ranged_super_wukong_c', 0, 2, 3000, 'FX_S9004_ARC', (2.8,),
             '对本路全体敌人造成{rank:0:4}攻击魔伤并击退1000，削减50%现有护盾，施加30%破甲与3000精准降低2回合；'
             '自身持有神佑时额外眩晕最前排敌人1回合。')
    row['sixStarRanged106'] = True

    row = normal(1309)
    row['sixStarMasterHeroTarget106'] = 3
    text(row,
         '优先锁定全场最低血比的3名敌方英雄（不足时由召唤物补足），依次施加1层诅咒、{rank:1:3}虚弱{flat:1:4}回合，'
         '并造成{rank:2:1}攻击真伤。')
    row = captain(1309)
    row['skill'][0][12] = .55
    row['skill'][2][9] = 2
    text(row,
         '在身后召唤1个继承{rank:0:12}属性的蘑菇（存续{flat:0:13}次行动，上限{flat:0:14}个）；'
         '为本路全体友军提供{flat:1:9}回合神佑，以及{rank:2:5}自身攻击护盾{flat:2:9}回合。')
    row = passive(1309)
    for key in ('modCondition', 'modPassiveTrigger'):
        trigger = row.get(key) or {}
        if isinstance(trigger, dict):
            for field in tuple(trigger):
                if 'ready' in field.lower():
                    trigger.pop(field)
    row['sixStarMasterAuto106'] = True
    timing(row, cooldown=2)
    text(row,
         '自身回合开始时若带有控制或负面状态，为全体友军施加1层净化，并提高{flat:1:2}韧性与{flat:2:2}闪避，持续{flat:1:3}回合。')

    row = normal(1134)
    for index in (0, 1, 3):
        row['skill'][index][1] *= 1.30
    captain(1134)['skill'][0][12] = .60

    row = normal(1139)
    row['sixStarMasterHeroTarget106'] = 3
    text(row,
         '优先锁定全场最低血比的3名敌方英雄（不足时由召唤物补足），对每个目标驱散全部正面增益，造成{rank:1:1}攻击魔伤并眩晕{flat:1:3}回合，'
         '同时施加中毒{flat:2:4}回合（每回合{rank:2:3}攻击毒伤）。')

    timing(captain(1226), cooldown=3)
    row = passive(1226)
    row['sixStarMasterErlang106'] = True
    erlang_base = row.get('rankInfoTemplate', row.get('info', '')).rstrip('。')
    text(row, erlang_base + '。哮天犬在场时，协同对目标追加140%攻击物伤并施加25%破甲1回合。')

    row = captain(1129)
    row['sixStarFixedManualText106'] = True
    text(row,
         '清除自身负面状态并获得2层负面抵消；对全场所有敌人连续造成6段38%攻击真伤（对生命低于35%的目标暴击率提高35%），'
         '每触发1次暴击使自身获得3%力量2回合。')

    row = normal(1217)
    old_santa_n = row.get('rankInfoTemplate', row.get('info', ''))
    text(row, old_santa_n.replace('击杀2名敌方英雄', '参与击败2名敌方英雄'))
    row = captain(1217)
    timing(row, cooldown=4)
    row['sixStarFixedManualText106'] = True
    text(row, '本次施放获得10000精准，对全场所有敌人造成165%攻击真伤并眩晕1回合。')
    text(passive(1217),
         '每次参与击败敌方英雄获得2层永久5%攻击增益；每累计参与击败2名敌方英雄，圣诞黑暗祭祀后续施放增加1次攻击。')

    text(captain(1201),
         '对本路最低血比敌人造成{rank:0:4}攻击真伤，按目标已损生命比例最多提高80%'
         '（骑士誓约替队友承伤后下次真伤额外提高30%）；击败英雄时立即净化本路友军。')

    text(passive(1219),
         '释放旋风时获得{rank:0:4}攻击护盾2回合；护盾存在时首次受到敌方远程主动技能伤害，消耗护盾抵消该段伤害，'
         '对施法者反斩150%攻击物伤并积1层旋风。超载绝息结束后，下一次斩钢直接积满2层旋风。')

    text(passive(1213),
         '持球友军下次主动伤害技能命中时回球（普攻命中触发半效回球），对其目标补射{rank:0:4}攻击魔伤并为持球者回复{rank:0:5}攻击生命，'
         '自身获得射门机会2回合（每次自身行动间隔最多1次）。独自作战时，下次传射触发半效回球（补射70%、治疗50%）并获得射门机会。')

    text(passive(1216),
         '每场首次遭受致命伤变为冰核：具有30%最大生命、获得45%直伤减免并跳过1次行动（维持已有极寒领域）；'
         '存活到下一次行动则恢复至40%最大生命，并对本路寒冷敌人造成{rank:0:4}攻击魔伤与1回合眩晕。')

    timing(normal(1202), warmup=0)
    timing(captain(1202), warmup=2)
