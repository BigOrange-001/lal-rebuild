"""Rebuild party bonds from the attributes each member actually uses."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'server'))
from bond_attributes_107 import rates


# A member can specialize differently in different teams. Keep the ID explicit
# so reordering entries never changes saved bond IDs or Mordekaiser's skill IDs.
GROUPS = [
    (1, '德玛西亚守护', 'region', [(1009, 'ap hp'), (1001, 'hp defense'), (1007, 'hp')]),  # 赵信、盖伦、嘉文四世
    (2, '光盾王庭', 'region', [(1007, 'hp'), (1054, 'hp defense'), (1060, 'ap'), (1130, 'crit hit')]),  # 嘉文四世、希瓦娜、拉克丝、菲奥娜
    (3, '不屈前锋', 'role', [(1001, 'hp defense'), (1019, 'hp defense')]),  # 盖伦、德莱厄斯
    (4, '光明之誓', 'region', [(1060, 'ap'), (1001, 'hp')]),  # 拉克丝、盖伦
    (5, '龙血禁卫', 'region', [(1054, 'hp'), (1009, 'ap hp')]),  # 希瓦娜、赵信
    (6, '虚空破阵', 'role', [(1097, 'crit hit'), (1008, 'flee')]),  # 卡兹克、贾克斯
    (7, '潜锋壁垒', 'role', [(1018, 'hp'), (1015, 'crit hit'), (1077, 'defense')]),  # 慎、阿卡丽、墨菲特
    (8, '忍法诡术', 'role', [(1022, 'ap'), (1018, 'flee tough')]),  # 阿狸、慎
    (9, '暗夜追猎', 'role', [(1023, 'ap'), (1010, 'crit hit'), (1136, 'crit hit'), (1033, 'hit')]),  # 泰隆、卡特琳娜、卢锡安、伊芙琳
    (10, '无声猎杀', 'role', [(1033, 'ap'), (1128, 'crit hit')]),  # 伊芙琳、萨科
    (11, '伏击双锋', 'role', [(1105, 'hit'), (1023, 'ap')]),  # 奈德丽、泰隆
    (12, '疾风剑心', 'role', [(1119, 'crit hit'), (1012, 'crit hit'), (1056, 'ap hp')]),  # 亚索、易大师、锐雯
    (13, '霜锁剑诀', 'role', [(1012, 'ap'), (1117, 'ap')]),  # 易大师、丽桑卓
    (14, '幻世灵契', 'skin', [(1139, 'ap'), (1134, 'ap hp'), (1138, 'hp'), (1227, 'ap'), (1132, 'hit')]),  # 卡尔玛、卡萨丁、塔姆肯奇、白娘子、劫
    (15, '灵境守望', 'role', [(1082, 'hit'), (1126, 'ap')]),  # 提莫、辛德拉
    (16, '雷霆武道', 'role', [(1016, 'ap'), (1026, 'ap hp'), (1005, 'ap hp')]),  # 凯南、李青、悟空
    (17, '离群之刃', 'role', [(1015, 'ap'), (1056, 'ap hp')]),  # 阿卡丽、锐雯
    (18, '意志锋芒', 'role', [(1024, 'crit hit'), (1119, 'crit')]),  # 艾瑞莉娅、亚索
    (19, '远古符文', 'region', [(1003, 'ap hp'), (1095, 'ap')]),  # 雷兹、基兰
    (20, '奥术风暴', 'role', [(1126, 'ap'), (1003, 'ap'), (1114, 'ap')]),  # 辛德拉、雷兹、敖兴
    (21, '凛冬战歌', 'role', [(1049, 'hp defense'), (1002, 'crit hit'), (1006, 'ap')]),  # 瑟庄妮、艾希、娑娜
    (22, '阿瓦罗萨', 'region', [(1002, 'ap'), (1028, 'crit')]),  # 艾希、泰达米尔
    (23, '冰原守望', 'region', [(1081, 'ap'), (1073, 'hp'), (1106, 'hp defense')]),  # 艾尼维亚、努努、古拉加斯
    (24, '寒地坚壁', 'role', [(1073, 'hp defense'), (1049, 'hp')]),  # 努努、瑟庄妮
    (25, '冰封突阵', 'role', [(1005, 'ap'), (1081, 'hit')]),  # 悟空、艾尼维亚
    (26, '狂战士', 'role', [(1028, 'crit'), (1101, 'ap hp'), (1113, 'hp')]),  # 泰达米尔、雷克顿、亚托克斯
    (27, '酒与火药', 'role', [(1106, 'hp'), (1011, 'ap')]),  # 古拉加斯、普朗克船长
    (28, '比尔吉沃特', 'region', [(1030, 'crit hit'), (1011, 'ap'), (1053, 'crit hit'), (1096, 'hit')]),  # 厄运小姐、普朗克船长、格雷福斯、崔斯特
    (29, '双枪追猎', 'role', [(1053, 'ap'), (1136, 'ap')]),  # 格雷福斯、卢锡安
    (30, '深渊守望', 'role', [(1143, 'hp'), (1052, 'crit hit'), (1205, 'hp')]),  # 俄洛伊、菲兹、茂凯
    (31, '潮汐回响', 'role', [(1131, 'ap'), (1052, 'ap')]),  # 娜美、菲兹
    (32, '雾港同行', 'role', [(1142, 'crit hit'), (1030, 'ap')]),  # 千珏、厄运小姐
    (33, '风雪庇护', 'role', [(1004, 'ap'), (1117, 'ap'), (1094, 'hp')]),  # 索拉卡、丽桑卓、迦娜
    (34, '巨神峰之光', 'region', [(1020, 'hp defense'), (1017, 'hp defense'), (1086, 'defense'), (1093, 'ap')]),  # 蕾欧娜、潘森、黛安娜、塔里克
    (35, '月下和弦', 'role', [(1086, 'defense'), (1006, 'ap')]),  # 黛安娜、娑娜
    (36, '星辰旅人', 'region', [(1004, 'ap hp'), (1093, 'ap hp')]),  # 索拉卡、塔里克
    (37, '不屈凡人', 'role', [(1017, 'ap'), (1008, 'hp')]),  # 潘森、贾克斯
    (38, '皮城守望', 'region', [(1025, 'crit hit'), (1021, 'ap'), (1041, 'ap')]),  # 凯瑟琳、伊泽瑞尔、杰斯
    (39, '明日科技', 'role', [(1041, 'ap hp'), (1071, 'ap'), (1014, 'ap'), (1125, 'ap')]),  # 杰斯、奥利安娜、黑默丁格、吉格斯
    (40, '野性铁拳', 'role', [(1123, 'hp defense'), (1013, 'hp defense')]),  # 纳尔、布里茨
    (41, '双城追逐', 'region', [(1115, 'crit hit'), (1025, 'ap')]),  # 金克斯、凯瑟琳
    (42, '爆破狂欢', 'role', [(1125, 'ap'), (1115, 'ap'), (1083, 'crit hit')]),  # 吉格斯、金克斯、崔丝塔娜
    (43, '爆裂工坊', 'role', [(1014, 'ap'), (1029, 'ap hp')]),  # 黑默丁格、安妮
    (44, '风与炼金', 'region', [(1094, 'hp'), (1112, 'hp'), (1099, 'crit hit')]),  # 迦娜、扎克、图奇
    (45, '不息生灵', 'role', [(1112, 'hp defense'), (1142, 'ap')]),  # 扎克、千珏
    (46, '班德尔远征', 'region', [(1082, 'hit'), (1083, 'crit hit'), (1045, 'hp'), (1108, 'hp defense'), (1123, 'hp defense')]),  # 提莫、崔丝塔娜、璐璐、波比、纳尔
    (47, '幻境奇术', 'role', [(1045, 'hp'), (1022, 'ap')]),  # 璐璐、阿狸
    (48, '钢心守卫', 'role', [(1108, 'hp defense'), (1071, 'hp defense')]),  # 波比、奥利安娜
    (49, '黑暗童话', 'role', [(1027, 'ap'), (1029, 'ap'), (1128, 'crit hit')]),  # 维嘉、安妮、萨科
    (50, '熔炉过载', 'role', [(1068, 'ap'), (1013, 'hp')]),  # 布兰德、布里茨
    (51, '诡术盟约', 'region', [(1127, 'flee'), (1063, 'ap'), (1109, 'hp')]),  # 乐芙兰、卡西奥佩娅、弗拉基米尔
    (52, '帝国铁壁', 'region', [(1019, 'hp'), (1127, 'ap')]),  # 德莱厄斯、乐芙兰
    (53, '猩红锁链', 'role', [(1109, 'ap hp'), (1032, 'defense')]),  # 弗拉基米尔、锤石
    (54, '毒性蔓延', 'role', [(1063, 'hit'), (1040, 'ap')]),  # 卡西奥佩娅、婕拉
    (55, '幽冥异客', 'skin', [(1137, ''), (1103, 'ap'), (1132, 'crit hit'), (1139, 'ap'), (1138, 'hp defense')]),  # 莫德凯撒、马尔扎哈、劫、卡尔玛、塔姆肯奇
    (56, '命运契约', 'role', [(1096, 'ap'), (1032, 'hp')]),  # 崔斯特、锤石
    (57, '腐毒荒林', 'role', [(1099, 'ap'), (1205, 'hp defense')]),  # 图奇、茂凯
    (58, '诡林惊惧', 'role', [(1205, 'hp'), (1036, 'ap')]),  # 茂凯、伊丽丝
    (59, '荆棘密林', 'role', [(1040, 'ap'), (1036, 'crit hit'), (1105, 'ap')]),  # 婕拉、伊丽丝、奈德丽
    (60, '猎杀双锋', 'role', [(1135, 'crit hit'), (1010, 'crit hit')]),  # 雷恩加尔、卡特琳娜
    (61, '宿命猎杀', 'region', [(1097, 'ap'), (1135, 'ap')]),  # 卡兹克、雷恩加尔
    (62, '虚空冥约', 'skin', [(1134, 'ap hp'), (1137, 'ap hp'), (1103, 'ap')]),  # 卡萨丁、莫德凯撒、马尔扎哈
    (63, '破界锋芒', 'role', [(1130, 'ap'), (1024, 'ap')]),  # 菲奥娜、艾瑞莉娅
    (64, '沙漠帝国', 'region', [(1124, 'ap'), (1101, 'hp defense'), (1078, 'crit hit'), (1090, 'defense')]),  # 阿兹尔、雷克顿、希维尔、拉莫斯
    (65, '沙海宝藏', 'region', [(1078, 'crit hit'), (1021, 'crit hit')]),  # 希维尔、伊泽瑞尔
    (66, '古墓守卫', 'role', [(1074, 'hp defense'), (1090, 'defense')]),  # 阿木木、拉莫斯
    (67, '远古守护', 'role', [(1077, 'defense'), (1085, 'hp defense'), (1095, 'ap')]),  # 墨菲特、阿里斯塔、基兰
    (68, '雷霆壁垒', 'role', [(1085, 'hp'), (1016, 'hit')]),  # 阿里斯塔、凯南
    (69, '孤独灵魂', 'role', [(1074, 'hp'), (1079, 'ap')]),  # 阿木木、费德提克
    (70, '堕落天翼', 'role', [(1120, 'ap'), (1133, 'hp')]),  # 凯尔、莫甘娜
    (71, '天界裁决', 'fan', [(1998, 'ap'), (1120, 'ap')]),  # 加百列、凯尔
    (72, '暗裔战火', 'region', [(1113, 'hp defense'), (1133, 'ap')]),  # 亚托克斯、莫甘娜
    (73, '灾厄低语', 'fan', [(1114, 'ap'), (1098, 'ap'), (1143, 'hp')]),  # 敖兴、卡尔萨斯、俄洛伊
    (74, '冥火挽歌', 'role', [(1098, 'hit'), (1068, 'hit')]),  # 卡尔萨斯、布兰德
    (75, '金甲神将', 'skin', [(1226, 'ap'), (1201, 'hp defense'), (1215, 'ap')]),  # 二郎真君赵信、黄金骑士盖伦、龙的传人李青
    (76, '神装破阵', 'skin', [(1222, 'ap'), (1226, 'hit')]),  # 超级伊泽瑞尔、二郎真君赵信
    (77, '极地救援', 'skin', [(1202, 'crit hit'), (1309, 'ap')]),  # 极地射手艾希、超人提莫
    (78, '冬夜急援', 'skin', [(1217, 'ap'), (1202, 'crit hit'), (1208, 'ap')]),  # 邪恶圣诞老人维嘉、极地射手艾希、护士阿卡丽
    (79, '节庆巡演', 'skin', [(1221, 'ap'), (1217, 'hit'), (1207, 'ap')]),  # 新年安妮、邪恶圣诞老人维嘉、偶像歌手阿狸
    (80, '新春佳节', 'skin', [(1212, 'ap'), (1221, 'ap hp')]),  # 粽子少女、新年安妮
    (81, '兔耳派对', 'skin', [(1210, 'ap hp'), (1209, 'ap')]),  # 兔女郎瑞雯、兔宝宝提莫
    (82, '假面夜行', 'skin', [(1129, 'ap'), (1209, 'hit'), (1208, 'hit')]),  # 猫女卡特琳娜、兔宝宝提莫、护士阿卡丽
    (83, '舞会护卫', 'skin', [(1210, 'ap hp'), (1201, 'flee tough'), (1206, 'crit hit')]),  # 兔女郎瑞雯、黄金骑士盖伦、觅心猎手薇恩
    (84, '羽翼追猎', 'skin', [(1216, 'ap'), (1206, 'ap')]),  # 联盟之喙艾维尼亚、觅心猎手薇恩
    (85, '夜色魅影', 'skin', [(1206, 'crit hit'), (1129, 'crit hit'), (1208, 'ap')]),  # 觅心猎手薇恩、猫女卡特琳娜、护士阿卡丽
    (86, '端午舞台', 'skin', [(1228, 'crit hit flee tough'), (1212, 'ap')]),  # DJ娑娜、粽子少女
    (87, '全明星赛', 'skin', [(1213, 'ap'), (1207, 'ap'), (1228, '')]),  # 足球先生伊泽瑞尔、偶像歌手阿狸、DJ娑娜
    (88, '司法追猎', 'skin', [(1211, 'hit'), (1214, 'hit'), (1223, 'crit hit')]),  # 沙漠治安官凯瑟琳、逆转裁判崔斯特、猎手薇恩
    (89, '夜幕追猎', 'skin', [(1223, 'ap'), (1218, 'ap hp')]),  # 猎手薇恩、幽魂费德提克
    (90, '冠军契约', 'skin', [(1214, 'ap'), (1213, 'ap')]),  # 逆转裁判崔斯特、足球先生伊泽瑞尔
    (91, '未来战线', 'skin', [(1219, 'crit hit'), (1204, 'hp defense'), (1222, 'ap'), (1310, 'ap')]),  # 源计划亚索、苹果机器人布里茨、超级伊泽瑞尔、钢铁侠提莫
    (92, '机械与气焰', 'skin', [(1204, 'hp'), (1311, 'ap')]),  # 苹果机器人布里茨、超级赛亚人孙悟空
    (93, '英雄降临', 'fan', [(1309, 'ap'), (1222, 'crit hit'), (1311, 'ap')]),  # 超人提莫、超级伊泽瑞尔、超级赛亚人孙悟空
    (94, '合金羽翼', 'skin', [(1310, 'ap'), (1216, 'ap')]),  # 钢铁侠提莫、联盟之喙艾维尼亚
    (95, '恶魔幽影', 'skin', [(1203, 'ap hp'), (1218, 'ap')]),  # 恶魔男爵瑞兹、幽魂费德提克
    (96, '夜巡执法', 'skin', [(1201, 'hp'), (1203, 'ap hp'), (1211, 'ap')]),  # 黄金骑士盖伦、恶魔男爵瑞兹、沙漠治安官凯瑟琳
    (97, '疾风龙拳', 'skin', [(1219, 'ap'), (1215, 'ap hp')]),  # 源计划亚索、龙的传人李青
    (98, '日光潮汐', 'role', [(1020, 'hp defense'), (1131, 'ap')]),  # 蕾欧娜、娜美
    (99, '帝王威仪', 'role', [(1124, 'ap'), (1027, 'ap')]),  # 阿兹尔、维嘉
    (100, '生死回响', 'fan', [(1998, 'ap'), (1098, 'ap')]),  # 加百列、卡尔萨斯
    (101, '年节乐章', 'skin', [(1221, 'ap'), (1228, 'ap hp')]),  # 新年安妮、DJ娑娜
    (102, '寒霜议会', 'region', [(1081, 'hit'), (1002, 'crit hit'), (1117, 'ap'), (1049, 'hp defense')]),  # 艾尼维亚、艾希、丽桑卓、瑟庄妮
    (103, '艾欧尼亚护法', 'role', [(1018, 'hp'), (1015, 'crit hit'), (1016, 'ap'), (1026, 'ap hp')]),  # 慎、阿卡丽、凯南、李青
    (104, '战地救援', 'role', [(1004, 'tough'), (1006, 'ap'), (1131, 'ap'), (1094, 'ap hp')]),  # 索拉卡、娑娜、娜美、迦娜
    (105, '幽冥攻防', 'role', [(1032, 'defense'), (1142, 'crit hit'), (1136, 'crit hit'), (1079, 'ap')]),  # 锤石、千珏、卢锡安、费德提克
    (106, '赏金猎团', 'role', [(1053, 'crit hit'), (1096, 'crit hit'), (1105, 'ap'), (1135, 'crit hit')]),  # 格雷福斯、崔斯特、奈德丽、雷恩加尔
    (107, '奇境夜巡', 'skin', [(1217, 'ap'), (1202, 'crit hit'), (1216, 'ap'), (1218, 'ap')]),  # 邪恶圣诞老人维嘉、极地射手艾希、联盟之喙艾维尼亚、幽魂费德提克
    (108, '符文灾变', 'role', [(1003, 'ap hp'), (1068, 'ap'), (1126, 'hit'), (1029, 'ap hp'), (1027, 'ap')]),  # 雷兹、布兰德、辛德拉、安妮、维嘉
    (109, '机械火力', 'role', [(1071, 'ap'), (1041, 'ap hp'), (1013, 'hp'), (1014, 'ap'), (1115, 'crit hit')]),  # 奥利安娜、杰斯、布里茨、黑默丁格、金克斯
    (110, '武道争锋', 'role', [(1008, 'flee'), (1012, 'crit hit'), (1005, 'ap hp'), (1056, 'ap hp'), (1130, 'crit hit')]),  # 贾克斯、易大师、悟空、锐雯、菲奥娜
    (111, '白蛇端阳', 'skin', [(1227, 'ap'), (1212, 'ap')]),  # 白娘子、粽子少女
    (131, '时空折跃', 'skin', [(1140, 'hit'), (1134, 'ap hp')]),  # 艾克、卡萨丁
    (132, '未来协同', 'skin', [(1140, 'ap'), (1310, 'hit')]),  # 艾克、钢铁侠提莫
]


def build():
    bonds = []
    for index, name, relation, members in GROUPS:
        families = [f'A_{number}' for number, _ in members]
        benefits = {}
        for number, attributes in members:
            family = f'A_{number}'
            if (index, number) == (55, 1137):
                benefits[family] = {}
            elif (index, number) == (87, 1228):
                benefits[family] = {'mechanics': {'dj_opening_melodies': 2},
                                    'info': '战斗开始时，额外激活第二高副属性对应的旋律。'}
            else:
                benefits[family] = {'stats': rates(len(members), *attributes.split())}
        bond = dict(id=f'b{index:03}', name=name, relation=relation, families=families, benefits=benefits)
        if index == 55:
            bond.update(focus='A_1137', mechanism=mordekaiser_skills())
        bonds.append(bond)
    if len({b['id'] for b in bonds}) != len(bonds):
        raise ValueError('Duplicate bond ID')
    # A full formation must not also activate a smaller bond for free.
    # Reject duplicates as well as strict subsets before publishing the plan.
    for i, bond in enumerate(bonds):
        members = set(bond['families'])
        if len(members) != len(bond['families']):
            raise ValueError(f"Duplicate member in {bond['name']}")
        for other in bonds[i+1:]:
            other_members = set(other['families'])
            if members <= other_members or other_members <= members:
                raise ValueError(f"Nested bonds: {bond['name']} / {other['name']}")
    target = ROOT / 'config/reconstruction/bonds-1.0.4.json'
    target.write_text(json.dumps({'schema':'1.0.4', 'bonds':bonds}, ensure_ascii=False, indent=2)+'\n', encoding='utf-8', newline='\n')


def mordekaiser_skills():
    # Base actions for the equipment builder. December skills bind the final
    # 毁灭虹吸 / 死亡之子 kit and its equipment-specific coefficients afterwards.
    result = {}
    def put(slot, name, actions, policies, caps, info, pl, upgrades=None):
        result[slot] = {'replace':True,'name':name,'actions':actions,'policies':policies,
                                  'caps':caps,'info':info,'pl':pl,'upgrades':upgrades}
    slash='FX60_SLASH_COMBO'; shield='FX60_SHIELD'; heal='FX60_HEAL'
    put('normal','冥界收割', [['sunder_percent',3.5,2,.25,2,'FX60_SUNDER'],['heal_damage_sum',.25,[0],heal]],
        ['enemy_lane_frontmost','ally_self'],[2,1],
        '对本路2名敌人造成350%攻击魔伤并削弱25%双防2回合，自身恢复本次累计伤害的25%。强化每级伤害+35%。',[0,2,3000,0,99,0],[[0,1,.35]])
    put('captain','不朽冥军', [['dispel_good',1,'FX60_PURIFY'],['damage',7.0,2,slash],['caster_hp_shield',.4,2,shield],['heal_damage_sum',.3,[1],heal]],
        ['enemy_global_highest_hpmax_hero','enemy_global_highest_hpmax_hero','ally_all','ally_self'],[2,2,3,1],
        '剥离跨路两名高生命英雄的增益并造成700%攻击魔伤；3名友军获得施法者40%最大生命护盾2回合，自身恢复累计伤害的30%。',[2,3,9999,0,99,1])
    return result


if __name__ == '__main__':
    build()
