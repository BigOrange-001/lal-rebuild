"""Hero mechanic names for skill detail popups.

Each hero family names its own mechanics (stacks, marks, states, resources)
with a color picked from what the mechanic does, away from the popup's
white, gray, yellow and green markup. A name is colored only for avatars
whose skill text uses it. Notes go on a skill that uses a mechanic defined
by another of the hero's skills, so the popup explains it in place.
"""

# Family number -> {mechanic name: color}.
TERMS = {
    1801: {'电浆': 0x3FE0FF},                                   # 卡莎：虚空电能
    1802: {'融入黑夜': 0x8FA8FF},                               # 黑夜亚索：夜色
    1804: {'鲸鲸': 0x55D8FF},                                   # 大肥鱼：鲸鲸召唤物
    1805: {'奖杯': 0x7FD8FF, '惩戒': 0xFFD166},                 # 冠军-卡密尔
    1120: {'登神长阶': 0x7FE3FF},                               # 凯尔：天界之光
    1115: {'罪恶快感': 0xFF5FCF},                               # 金克斯：狂热
    1054: {'怒气': 0xFF8A1E, '巨龙真身': 0xFF7043},             # 希瓦娜：龙怒与龙焰
    1036: {'盘丝': 0xFF7FA8},                                   # 伊丽丝：蛛丝
    1030: {'大步流星': 0xFF6FA8},                               # 厄运小姐
    1140: {'共振': 0x4DD8FF, '残影': 0x9DB8FF, '相位打击': 0x4DD8FF},  # 艾克：时间
    1132: {'灭魂劫印记': 0xFF829C},
    1137: {'冥界召唤印记': 0x81E0C5},
    1201: {'誓约友军': 0x74DFFF, '黄金意志': 0xFFD35A, '大反派': 0xFF795C},
    1206: {'心印': 0xFF6F91},                                   # 觅心猎手薇恩
    1215: {'声波': 0x9EC9FF, '天音': 0x9EC9FF},                 # 龙的传人李青
    1209: {'彩蛋': 0xFFB36B},                                   # 兔宝宝提莫
    1213: {'持球': 0x6FD3FF, '射门机会': 0x6FD3FF},             # 足球先生伊泽瑞尔
    1210: {'舞步': 0xFF8FD8, '兔刃觉醒': 0xFF8FD8},             # 兔女郎瑞雯
    1211: {'通缉': 0xFFA95E, '捕兽夹': 0xFFA95E},               # 沙漠治安官凯瑟琳
    1204: {'暴露': 0xFF7AA0},                                   # 苹果机器人布里茨
    1216: {'寒冷': 0x9FE8FF, '冰核': 0x9FE8FF},                 # 艾维尼亚：冰霜
    1207: {'魅惑': 0xFF8AD8},                                   # 偶像歌手阿狸
    1221: {'提伯斯': 0xFF7B3A},                                 # 新年安妮
    1029: {'提伯斯': 0xFF7B3A},                                 # 安妮
    1027: {'邪恶之力': 0xE07BFF, '超凡邪力': 0xE07BFF, '扭曲空间': 0xB89CFF},  # 维嘉
    1086: {'月光': 0xC7D4FF},                                   # 黛安娜：月光
    1105: {'狩猎标记': 0xFFAD5C, '捕猎': 0xFFAD5C},             # 奈德丽
    1025: {'瞄准标记': 0xFF9466},                               # 凯瑟琳
    1114: {'风暴电荷': 0x5CE1FF, '电荷': 0x5CE1FF},             # 敖兴：雷暴
    1011: {'火刀标记': 0xFF6A33, '橘子': 0xFFB35C},             # 普朗克
    1127: {'恶意魔印': 0xE08CFF},                               # 乐芙兰
    1103: {'虚灵': 0xC59BFF},                                   # 马尔扎哈：虚空
    1212: {'美味粽子': 0xFFC07A},                               # 粽子少女
    1138: {'灰血': 0xD9B38C},                                   # 塔姆
    1133: {'链接': 0xD6A6FF},                                   # 莫甘娜：灵魂镣铐
    1040: {'荆棘植物': 0xFF8FB1, '疗愈': 0xFF8FB1},             # 婕拉
    1228: {'命中旋律': 0x82DECE, '暴击旋律': 0xFF8A84, '韧性旋律': 0xF1CC75, '闪避旋律': 0x8DBFFF},
    1218: {'鸦群': 0xD0A8FF, '幽魂形态': 0xAFC3FF},                                   # 幽魂费德提克
    1219: {'旋风': 0x7CF2E0},                                   # 源计划亚索
    1129: {'负面抵消': 0xFF9FD0},                               # 猫女卡特琳娜
    # Promoted 6-star signature mechanics
    1002: {'霜寒': 0x8BE6FF},                                   # 艾希
    1003: {'涌动': 0x6EC6FF},                                   # 雷兹
    1006: {'断奏和弦': 0x7FD8FF},                               # 娑娜
    1009: {'决斗标记': 0xFFD166},                               # 赵信
    1013: {'导电': 0x5CE1FF},                                   # 布里茨
    1014: {'炮台': 0xFFB85C},                                   # 黑默丁格
    1016: {'天雷': 0x6FD8FF},                                   # 凯南
    1018: {'魂刃': 0x8FA8FF, '剑阵': 0x7FE3FF},                 # 慎
    1019: {'血怒': 0xFF6666},                                   # 德莱厄斯
    # Fighter & tank 6-star reworks
    1028: {'死斗': 0xFF7058},                                   # 泰达米尔
    1041: {'炮形态': 0x5CE1FF, '锤形态': 0xFFD166, '加速门': 0x7FD8FF},  # 杰斯
    1049: {'霜冻': 0x8BE6FF, '碎冰': 0x5CE1FF, '冰甲': 0x9FE8FF},        # 瑟庄妮
    1073: {'饱腹': 0x8BE6FF},                                   # 努努
    1074: {'绝望': 0x9FE8B5},                                   # 阿木木
    1085: {'凯旋怒吼': 0xFFD166},                               # 阿里斯塔
    1090: {'震荡领域': 0xFFB85C},                               # 拉莫斯
    1101: {'怒气': 0xFF8A1E},                                   # 雷克顿
    1106: {'醉拳': 0xFFB36B},                                   # 古拉加斯
    1108: {'壁咚': 0xFFD166, '坚定风采': 0xFFE082},             # 波比
    1112: {'黏液': 0x8EF29B, '凝块': 0x7CF2C2},                 # 扎克
    1113: {'暗裔双翼': 0xFF6B6B, '赐死剑气': 0xFF8585},         # 亚托克斯
    1143: {'灵魂': 0x6FE8D8, '深海触手': 0x55D8C8},             # 俄洛伊
    # Ranged, mage, assassin, marksman, support & skin 6-star reworks
    1045: {'皮克斯': 0xFF94E8, '变形': 0xB89CFF},               # 璐璐
    1052: {'鱼饵': 0x5CE1FF, '海石撕裂': 0x3FE0FF},             # 菲兹
    1063: {'缚地毒瘴': 0x8EF29B},                               # 卡西奥佩娅
    1068: {'炽热之焰': 0xFF7B3A},                               # 布兰德
    1071: {'魔偶': 0x7FE3FF},                                   # 奥利安娜
    1079: {'鸦群': 0xC89BFF},                                   # 费德提克
    1081: {'霜寒涅槃': 0x8BE6FF},                               # 艾尼维亚
    1082: {'致盲': 0xFFB85C, '剧毒蘑菇': 0x8EF29B},             # 提莫
    1083: {'爆炸火花': 0xFF945C},                               # 崔丝塔娜
    1093: {'壁垒': 0x7FD8FF, '星界圣域': 0xFFE082},             # 塔里克
    1094: {'风暴之眼': 0x8FF0E8},                               # 迦娜
    1095: {'时光沙漏': 0xFFD875},                               # 基兰
    1096: {'黄牌': 0xFFD25A, '红牌': 0xFF7676, '蓝牌': 0x6EC6FF, '灌铅骰子': 0xFFB86B},  # 崔斯特
    1097: {'孤立无援': 0xC78BFF},                               # 卡兹克
    1099: {'死亡毒液': 0x8EF29B},                               # 图奇
    1109: {'猩红冲刺': 0xFF6B7A, '血之瘟疫': 0xE85D75},         # 弗拉基米尔
    1124: {'沙兵': 0xFFD06B},                                   # 阿兹尔
    1136: {'圣光印记': 0xFFE082, '警惕': 0x7FD8FF},             # 卢锡安
    1142: {'狼灵': 0x9DB8FF, '宿命猎物': 0xE08CFF, '永猎印记': 0x7FD8FF},  # 千珏
    1222: {'超能充能': 0x5CE1FF, '超限形态': 0xFFD166},         # 超级伊泽瑞尔
    1226: {'哮天犬': 0xFFD166},                                 # 二郎真君赵信
    1227: {'青蛇': 0x7CF2C2, '覆水': 0x6EC6FF},                 # 白娘子
}

SLOTS = {'N': 10, 'C': 11, 'P': 13}
VARIANT_FIELDS = {'N': 'skill', 'C': 'leader_skill', 'P': 'skillB'}

# Family number -> {slot: [(mechanic name, one-line note)]}.
NOTES = {
    1801: {'N': [('电浆', '每发命中叠加1层，5层时引爆')]},
    1804: {'C': [('鲸鲸', '继承攻击力、最大生命、双抗、暴击、韧性、闪避和命中，可普攻并施放鲸鱼冲锋')]},
    1115: {'N': [('罪恶快感', '本路每死亡1名敌人获得1层，每层持续3回合')],
           'C': [('罪恶快感', '本路每死亡1名敌人获得1层，每层持续3回合')]},
    1120: {'C': [('登神长阶', '每5个战斗回合进阶一次，任队长时每4回合，最多4阶。进入第四阶时清除并免疫常规负面效果')]},
    1054: {'C': [('巨龙真身', '怒气达到100时永久化龙')]},
    1036: {'C': [('盘丝', '生命低于35%时净化、免疫伤害1回合并跳过下次行动')]},
    1140: {'N': [('共振', '每次命中叠1层，3层引爆')],
           'C': [('共振', '每次命中叠1层，3层引爆'), ('残影', '每次自身行动开始时记录的位置与生命')]},
    1206: {'N': [('心印', '每次命中加1枚，3枚引爆为真实伤害')],
           'C': [('心印', '每次命中加1枚，3枚引爆为真实伤害')]},
    1215: {'C': [('声波', '天音命中的目标留下声波，下次天音优先追击')]},
    1209: {'N': [('彩蛋', '经过1次自身行动成熟，本人中毒结算时引爆附近成熟彩蛋')],
           'C': [('彩蛋', '经过1次自身行动成熟，本人中毒结算时引爆附近成熟彩蛋')]},
    1213: {'C': [('射门机会', '持球友军回球后获得，持续2回合')]},
    1204: {'C': [('暴露', '使其受到的友军主动技能伤害提高，持续2回合；比例见小技能')],
           'P': [('暴露', '使其受到的友军主动技能伤害提高，持续2回合；比例见小技能')]},
    1216: {'C': [('寒冷', '缩短主动位移距离，不叠层；幅度取决于施加寒冷的技能')],
           'P': [('寒冷', '缩短主动位移距离，不叠层；幅度取决于施加寒冷的技能')]},
    1086: {'C': [('月光', '新月打击命中后施加，持续3回合')]},
    1105: {'C': [('狩猎标记', '标枪命中后施加，持续3回合')]},
    1025: {'C': [('瞄准标记', '绳网瞄准命中后施加，持续2回合')]},
    1127: {'C': [('恶意魔印', '再次命中带魔印的目标时，改为真实伤害并沉默')]},
    1207: {'P': [('魅惑', '倾城独唱眩晕生效时施加，持续1回合；友军主动伤害技能优先选择该目标')]},
    1211: {'C': [('通缉', '通缉射击施加，持续2回合；物防穿透比例见小技能')]},
    1218: {'P': [('鸦群', '大招施放时及之后两次自身行动开始，各造成一次全路魔伤')]},
    1219: {'P': [('旋风', '斩钢前两次各积1层，第三次消耗2层并击飞')]},
    1040: {'N': [('疗愈', '治疗本路所有友军100%植物攻击力，满血友军获得净化')],
           'P': [('疗愈', '治疗本路所有友军100%植物攻击力，满血友军获得净化')]},
}

# Companion notes for revised skills, shared by all cards that use them.
REWORK_NOTES = {
    1132: {'C': [('灭魂劫印记', '影刃斩命中主目标时叠加，最多15层')]},
    1003: {'N': [('涌动', '符文逆涌命中前排时施加，持续2回合')]},
    1009: {'C': [('决斗标记', '三段突刺命中时施加，持续2回合')]},
    1018: {'P': [('魂刃', '守护屏障赋予的强化普攻，命中额外附带最大生命物伤')]},
    1027: {'N': [('超凡邪力', '每层永久提高6%攻击力与180暴击，本场无叠加上限')]},
    1049: {'N': [('霜冻', '自身与本路友军普攻叠层，满4层消耗并眩晕1回合')]},
    1063: {'N': [('缚地毒瘴', '普攻与技能命中施加2回合：禁止主动位移并削减最多6000闪避')],
           'C': [('缚地毒瘴', '普攻与技能命中施加2回合：禁止主动位移并削减最多6000闪避')]},
    1068: {'N': [('炽热之焰', '每层附带40%攻击灼伤，满3层引爆目标16%最大生命范围魔伤')],
           'C': [('炽热之焰', '每层附带40%攻击灼伤，满3层引爆目标16%最大生命范围魔伤')]},
    1071: {'C': [('魔偶', '提高宿主双防，幅度见小技能。拥有发条协奏时，宿主普攻或施法会追加电弧魔伤')]},
    1073: {'C': [('饱腹', '本路敌方召唤物阵亡或护盾破裂时获得，上限4层，每层提高20%双防')]},
    1074: {'C': [('绝望', '自身主动技能命中施加2回合，期间所受魔法伤害提高25%')]},
    1082: {'C': [('剧毒蘑菇', '敌人普攻落空或向前突进时踩爆，造成175%攻击＋目标8%最大生命范围魔伤')]},
    1083: {'C': [('爆炸火花', '爆炸火花施加，普攻或技能命中叠层，满4层或到期造成范围物伤')]},
    1093: {'N': [('壁垒', '开战链接本路最高攻其他友军，共享额外双防与技能投射')],
           'C': [('壁垒', '开战链接本路最高攻其他友军，共享额外双防与技能投射')]},
    1094: {'P': [('风暴之眼', '为本路最高攻友军施加护盾，护盾存在期间提高30%攻击力')]},
    1097: {'N': [('孤立无援', '敌方英雄周围320内无其他存活敌方英雄，召唤物不解除')],
           'C': [('孤立无援', '敌方英雄周围320内无其他存活敌方英雄，召唤物不解除')]},
    1099: {'N': [('死亡毒液', '上限6层，每层每回合造成35%攻击毒伤并降低5%物防')],
           'C': [('死亡毒液', '上限6层，每层每回合造成35%攻击毒伤并降低5%物防')]},
    1101: {'N': [('怒气', '上限100；普攻或受直伤+10，本路敌方获盾或受疗+15')]},
    1105: {'P': [('捕猎', '人形态标枪命中施加2回合；狮形态撕咬消耗并增伤')]},
    1108: {'C': [('坚定风采', '拦截本路敌方主动突进或跨路切入，造成物伤、眩晕与虚弱')]},
    1112: {'C': [('黏液', '上限4团；自身回合开始时吸收全部黏液回复最大生命')]},
    1124: {'N': [('沙兵', '继承阿兹尔800%最大生命与135%双防，攻击力为0，进场嘲讽1回合，存续4次行动')],
           'C': [('沙兵', '继承阿兹尔800%最大生命与135%双防，攻击力为0，进场嘲讽1回合，存续4次行动')],
           'P': [('沙兵', '继承阿兹尔800%最大生命与135%双防，攻击力为0，进场嘲讽1回合，存续4次行动')]},
    1136: {'C': [('圣光印记', '透体圣光命中施加2回合，附带25%破甲')]},
    1142: {'N': [('狼灵', '近战伴生单位，继承千珏140%生命、125%双防与90%攻击；阵亡经2个战斗回合重召'),
                 ('宿命猎物', '开战标记本路最前排敌方英雄，阵亡后自动转标最低血比敌方英雄')],
           'C': [('狼灵', '近战伴生单位，继承千珏140%生命、125%双防与90%攻击；阵亡经2个战斗回合重召')],
           'P': [('狼灵', '近战伴生单位，继承千珏140%生命、125%双防与90%攻击；阵亡经2个战斗回合重召'),
                 ('宿命猎物', '开战标记本路最前排敌方英雄，阵亡后自动转标最低血比敌方英雄'),
                 ('永猎印记', '每层永久提高双子8%攻击力与千珏25射程，本场无叠加上限')]},
    1222: {'N': [('超限形态', '叠满5层超能充能永久开启：净化并获得1次神佑，普攻追射85%攻击真伤激光')],
           'C': [('超限形态', '叠满5层超能充能永久开启：净化并获得1次神佑，普攻追射85%攻击真伤激光')]},
}


AOXING_CHARGE_NOTES = {
    'aoxing_c': (('风暴电荷', '连锁闪电每次命中至少1名敌方英雄时获得1层，最多3层'),),
    'six_next_aoxing_c': (('电荷', '施放连锁闪电增加1层；已有5层时再施放会开启引导'),),
}


def _family(aid):
    parts = str(aid).split('_')
    return int(parts[1]) if len(parts) == 3 and parts[1].isdigit() else None


def _skill_rows(hero, skills, bond_variants, equipment_variants):
    pl = hero.get('pl') or []
    for slot, index in SLOTS.items():
        field = VARIANT_FIELDS[slot]
        sources = [pl[index]] if len(pl) > index else []
        sources.extend(replacement[field] for replacement in bond_variants.values() if field in replacement)
        ids = sources + [sid for source in sources for sid in equipment_variants.get(source, {}).values()]
        for sid in dict.fromkeys(ids):
            if sid in skills:
                yield slot, skills[sid]


def filter_hero_terms(cfg):
    """A shared skill may refer to a passive that this card hasn't unlocked."""
    simple = cfg['system_simple']
    for aid, hero in cfg['avatar'].items():
        colors = hero.get('tipTerms105')
        if not colors:
            continue
        rows = _skill_rows(hero, cfg['skill'], simple['bond_skill_variants_104'].get(aid, {}),
                           simple['equipment_skill_variants_104'].get(aid, {}))
        text = '\n'.join(row.get('info', '') for _, row in rows)
        active = {term: color for term, color in colors.items() if term in text}
        if active:
            hero['tipTerms105'] = active
        else:
            hero.pop('tipTerms105')


def apply_hero_mechanic_terms(document):
    cfg = document.get('cfg', document)
    if cfg.get('hero_mechanic_terms_105'):
        return document
    avatars, skills = cfg['avatar'], cfg['skill']
    simple = cfg.get('system_simple', {})
    bond_variants = simple.get('bond_skill_variants_104', {})
    equipment_variants = simple.get('equipment_skill_variants_104', {})
    for aid, hero in avatars.items():
        number = _family(aid)
        if number not in TERMS:
            continue
        rows = list(_skill_rows(hero, skills, bond_variants.get(aid, {}), equipment_variants.get(aid, {})))
        text = '\n'.join(str(row.get('info', '')) + '\n' + str(row.get('rankInfoTemplate', '')) for _, row in rows)
        present = {term: color for term, color in TERMS[number].items() if term in text}
        if not present:
            continue
        hero.setdefault('tipTerms105', {}).update(present)
        family_notes = NOTES.get(number, {})
        rework_notes = REWORK_NOTES.get(number, {})
        for slot, row in rows:
            notes = list(family_notes.get(slot, ()))
            if number == 1114 and slot == 'C':
                actions = row.get('skill') or []
                if actions and actions[0][:1] == ['manual_ability'] and len(actions[0]) > 1:
                    notes = list(AOXING_CHARGE_NOTES.get(actions[0][1], ()))
            notes.extend(rework_notes.get(slot, ()))
            if not notes:
                continue
            own = row.setdefault('tipNotes105', [])
            for term, note in notes:
                # Only explain names this avatar actually uses, once per skill.
                if term in present and all(existing[0] != term for existing in own):
                    own.append([term, note])
            if not own:
                row.pop('tipNotes105')
    cfg['hero_mechanic_terms_105'] = True
    return document
