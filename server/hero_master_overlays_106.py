"""Focused edits that keep the existing six-star action shapes and skill IDs."""

from six_star_balance_105 import endpoint, text, timing


def append_info(row, note):
    text(row, row.get('rankInfoTemplate', row.get('info', ''))+'\n'+note)


def apply_promoted_upgrades(normal, captain, passive):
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

    notes = (
        (1001, captain, '优先裁决本路生命比例最低的英雄，附加目标已损生命18%的不可暴击真伤。击败目标或命中沉默目标后刷新自身16%最大生命护盾。'),
        (1002, normal, '寒冰箭和普攻叠加霜寒，3层冰封并清空霜寒。'),
        (1003, passive, '逆涌为前排挂2回合涌动，超负荷命中时向附近最多2名敌人弹射伤害及眩晕。'),
        (1004, passive, '溢出治疗的60%转为2回合护盾。祈愿保护生命低于45%的友军，使其1回合内直接伤害减免30%。'),
        (1005, normal, '分身继承55%面板。到期或阵亡时造成140%范围物伤，本体回复10%最大生命并缩短1回合冷却。'),
        (1006, passive, '释放主动技后，下次普攻奏响断奏和弦，追加120%魔法伤害并使目标1回合内造成的伤害降低30%。'),
        (1007, captain, '每名带力量的本路友军提高本次伤害15%，并号令本路友军各协同普攻一次。'),
        (1008, normal, '施放后额外获得5000闪避1回合。护盾留存的追伤可眩晕周围敌人。'),
        (1009, captain, '不击退带决斗标记的主目标。施放后2回合免疫450码外远程普攻，并减免其55%技能伤害。'),
        (1010, passive, '击败或助攻击败英雄时触发追放，并缩短大招1回合冷却。'),
        (1011, normal, '枪击暴击时向280范围溅射100%伤害，并获得3000暴击2回合。'),
        (1012, passive, '普攻缩短1回合小技能冷却，每两次普攻追加一刀65%物伤。'),
        (1013, normal, '目标导电2回合，每次被本路友军命中时承受布里茨6%最大生命魔伤。'),
        (1014, passive, '已有1座炮台时可追加部署，上限4座。施放主动技时每座炮台同步发射75%攻击的激光。'),
        (1015, normal, '施放后获得5000闪避1回合。'),
        (1016, passive, '本路敌方至少2人眩晕，或仅剩1人且眩晕时触发天雷，暴击延长眩晕1回合。'),
        (1017, passive, '技能对生命低于35%的敌人必定暴击，护盾破裂时即触发反击。'),
        (1018, passive, '施放主动技后展开1回合剑阵，附近友军获得9000闪避。剑阵内闪避普攻为慎补1次魂刃。'),
        (1019, passive, '旋斧命中英雄叠2层流血，血怒后对新目标直接挂满5层。断头台击败英雄可继续连斩。'),
        (1020, passive, '带双抗时受近战攻击触发反晕。受蕾欧娜眩晕的目标在本路受击时承受蕾欧娜6%最大生命魔伤。'),
        (1021, passive, '秘术射击命中英雄缩短大招1回合冷却，叠满5层后每累计3击触发电涌。'),
    )
    for number, slot, note in notes:
        append_info(slot(number), note)


def apply_skin_tuning(normal, captain, passive):
    from six_star_balance_105 import compound

    row = captain(1311)
    compound(row, 'ranged_super_wukong_c', 0, 2, 3000, 'FX_S9004_ARC', (2.8,),
             '对本路敌人造成{rank:0:4}攻击魔法伤害，击退1000码，削减一半现有护盾，施加30%破甲及3000精准降低2回合。自身有神佑时额外眩晕最前排敌人1回合。')
    row['sixStarRanged106'] = True

    row = normal(1309)
    row['sixStarMasterHeroTarget106'] = 3
    append_info(row, '优先锁定敌方英雄，最多3个目标，缺额由召唤物补足。')
    row = captain(1309)
    row['skill'][0][12] = .55
    row['skill'][2][9] = 2
    append_info(row, '蘑菇继承55%面板，友军护盾持续2回合。')
    row = passive(1309)
    for key in ('modCondition', 'modPassiveTrigger'):
        trigger = row.get(key) or {}
        if isinstance(trigger, dict):
            for field in tuple(trigger):
                if 'ready' in field.lower():
                    trigger.pop(field)
    row['sixStarMasterAuto106'] = True
    timing(row, cooldown=2)

    row = normal(1134)
    for index in (0, 1, 3):
        row['skill'][index][1] *= 1.30
    captain(1134)['skill'][0][12] = .60

    row = normal(1139)
    row['sixStarMasterHeroTarget106'] = 1
    append_info(row, '优先锁定敌方英雄。')
    row = passive(1139)
    row['sixStarMasterKarma106'] = True
    append_info(row, '自身生命跌破55%时也可触发，额外触发冷却2回合。')

    timing(captain(1226), cooldown=3)
    row = passive(1226)
    row['sixStarMasterErlang106'] = True
    append_info(row, '哮天犬在场时会对五雷轰顶的目标追加140%物伤及25%破甲1回合。')

    append_info(captain(1129), '六星死亡莲华每段38%真伤，对低于35%生命的目标暴击率额外提高35%。')
    row = captain(1217)
    timing(row, cooldown=4)
    append_info(row, '六星圣诞终焉造成165%真伤。助攻击败英雄也计入飞弹成长。')

    append_info(captain(1201), '替队友抵挡技能后，下次王者裁决真伤提高30%。')
    append_info(passive(1219), '浪客盾抵消远程技能时，反斩150%攻击物伤并积1层旋风。')
    append_info(passive(1213), '持球友军普攻也能触发半效回球。')
    append_info(passive(1216), '冰核期间获得45%直接伤害减免。')
    timing(normal(1202), warmup=0)
    timing(captain(1202), warmup=2)
