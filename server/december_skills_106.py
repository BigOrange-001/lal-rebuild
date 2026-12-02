"""Six-star December skill revisions, applied to resolved hero and equipment variants."""
import re


def variants(cfg, family, slot, bonded_only=False):
    aid = f'A_{family}_6'
    hero = cfg['avatar'][aid]
    field = {10: 'skill', 11: 'leader_skill', 13: 'skillB'}[slot]
    ids = set() if bonded_only else {hero['pl'][slot]}
    simple = cfg['system_simple']
    for binding in simple['bond_skill_variants_104'].get(aid, {}).values():
        if field in binding:
            ids.add(binding[field])
    equipment = simple['equipment_skill_variants_104'].get(aid, {})
    for source in list(ids):
        ids.update(equipment.get(source, {}).values())
    return [cfg['skill'][sid] for sid in sorted(ids)]


def equipment_hit_factors(cfg, family):
    """Carry the original on-hit gear bonus onto the replacement attack."""
    result = {}
    for sid, choices in cfg['system_simple']['equipment_skill_variants_104'][f'A_{family}_6'].items():
        source = cfg['skill'][sid]['skill'][0]
        if source[0] not in ('poison', 'sunder_percent') or not source[1]:
            continue
        for variant in choices.values():
            hit = cfg['skill'][variant]['skill'][0]
            if hit[0] == source[0]:
                result[variant] = hit[1] / source[1]
    return result


def wording(row, edit):
    for key in ('info', 'rankInfoTemplate'):
        if row.get(key):
            row[key] = edit(row[key])


def manual(row, kind, name, description, prep, cooldown, coefficients=()):
    old_count = row.get('equipment_base_action_count_104', len(row['skill']))
    extras = row['skill'][old_count:]
    extra_growth = [[1+i-old_count, p, step] for i,p,step in row.get('skillUp', [])
                    if i >= old_count] if extras else []
    links = {key: [None] + value[old_count:] for key,value in row.items()
             if key.startswith('actionTarget') and isinstance(value,list) and extras}
    # Old targeting, passive conditions and rank paths refer to the replaced kit.
    for key in list(row):
        if key.startswith(('actionTarget', 'sixStar', 'modPassive', 'modCondition', 'modEffect', 'rank', 'damageShare', 'manualClonePolicy', 'manualSummonPolicy')):
            del row[key]
    action = ['manual_ability', kind, 1, 'FX60_MAGIC']
    growth = []
    for span, coefficient in coefficients:
        growth.append([0, len(action), coefficient / 9])
        action.append(coefficient)
    row.update(name=name, info=description, rankInfoTemplate=description, skill=[action]+extras,
               skillUp=growth+extra_growth, skillUpPaths=[], pl=[prep, cooldown, 3001, 0, 0, 1 if kind.endswith('_p') else 0])
    for index, (span, coefficient) in enumerate(coefficients, start=4):
        bounds = '至'.join(f'{v*100:.1f}'.rstrip('0').rstrip('.')+'%' for v in (coefficient,2*coefficient))
        row['info'] = row['info'].replace(span, bounds)
        row['rankInfoTemplate'] = row['rankInfoTemplate'].replace(span, f'{{rank:0:{index}}}')
    row.update(links)
    if extras:
        row['equipment_base_action_count_104'] = 1


def apply_december_skills(cfg):
    if not cfg.get("six_star_balance_105"):
        return
    for row in variants(cfg, 1103, 13):
        wording(row, lambda t: t + ' 普攻射程为1000，优先攻击射程内未被沉默的敌人。')
    for row in variants(cfg, 1129, 13):
        row['skill'][0][3] = -1
        wording(row, lambda t: re.sub(r'；每个全局回合最多触发\d+次', '，无次数上限', t))
    for row in variants(cfg, 1202, 13):
        # The polar on-basic hook applies the hero output factor to this coefficient.
        row['skill'][0][1] = .75 / row.get('hero_output_rate_104', .8)
        wording(row, lambda t: re.sub(r'\d+(?:\.\d+)?%×n', '75%×n', t))
    for row in variants(cfg, 1206, 10):
        wording(row, lambda t: t.replace('优先锁定本路带有自身心印的最靠后敌人，否则选择本路最靠后敌人', '锁定本路最靠后的敌人'))
    for row in variants(cfg, 1206, 13):
        wording(row, lambda t: t + ' 普攻射程为3000，优先锁定本路最靠后的敌人。')
    for row in variants(cfg, 1138, 10):
        row['pl'][2] = 10000
        wording(row, lambda t: '本路无施法距离限制。' + t)
    for row in variants(cfg, 1134, 10):
        row['pl'][2] = 10000
        for action in row['skill']:
            if action[0] == 'silence':
                action[3] = 2
        wording(row, lambda t: t.replace('600范围内', '').replace('沉默1回合', '沉默2回合') + ' 本路无施法距离限制。')
    for row in variants(cfg, 1134, 11):
        for action in row['skill']:
            if action[:2] == ['mod_step', 'summon']:
                action[12] = .85
        wording(row, lambda t: re.sub(r'继承召唤瞬间[\d.]+%', '继承召唤瞬间85%', t) + ' 随后向右切换至下一条开放分路的前排，单路时留在原路。')
    for row in variants(cfg, 1203, 11):
        wording(row, lambda t: re.sub(r'进入2回合吸血状态，技能获得70%吸血', '本技能具有70%吸血', t))
    for row in variants(cfg, 1203, 13):
        wording(row, lambda t: t + ' 对受诅咒敌人造成伤害时，夺取其当前生命上限的5%，等量增加自身生命上限与当前生命。')
    zed_factors = equipment_hit_factors(cfg, 1132)
    for row in variants(cfg, 1132, 10):
        factor = zed_factors.get(row['id'], 1)
        manual(row, 'dec_zed_n', '影刃斩', '在原地召唤影分身，继承自身50%属性和被动，持续6回合。分身只普攻。\n自身后退400距离，与本路每个影分身各投掷1枚飞镖，攻击本路所有敌人。每枚飞镖以当前生命比例最低的敌人为主目标，造成发射者80%至160%攻击力的物理伤害，命中叠加1层永久灭魂劫印记，最多15层。其余目标受到半额伤害，不叠加印记。\n目标每层印记受到的伤害提高5%；生命低于50%时，每层提高8%。', 0, 1, (('80%至160%', .8 * factor),))
    for row in variants(cfg, 1132, 11):
        manual(row, 'dec_zed_c', '影奥义·灭魂劫', '主动：引爆全场敌人的灭魂劫印记。每移除1层，对该目标造成相当于自身100%攻击力的真实伤害，不能暴击。\n队长被动：受到致命伤害时，与自身生命比例最低的存活影分身换位，清除自身负面效果，回复至50%最大生命。物防和法防提高100%，持续1回合。换位冷却1回合。', 3, 3)
    for row in variants(cfg, 1132, 13):
        manual(row, 'dec_zed_p', '影分身', '自身带有灼烧或中毒时，普通攻击与技能命中会将相同状态复制给目标。', 0, 0)
    morde_factors = equipment_hit_factors(cfg, 1137)
    for row in variants(cfg, 1137, 10, bonded_only=True):
        manual(row, 'dec_morde_n', '毁灭虹吸', '对本路所有敌人造成100%至200%攻击真实伤害，将实际造成的伤害等量转为持续2回合的自身护盾。', 0, 1, (('100%至200%', morde_factors.get(row['id'], 1)),))
    for row in variants(cfg, 1137, 11, bonded_only=True):
        manual(row, 'dec_morde_c', '死亡之子', '选取全场生命比例最低的敌方英雄，施加冥界召唤印记，持续3回合，并造成相当于自身500%攻击力的真实伤害。\n目标在印记期间阵亡时，在该路己方前排召唤永久分身。分身继承目标开战时150%的战斗属性，以及目标的养成、小技能和被动。若目标是该路最后一名敌人，分身在目标原位出现。', 1, 4)

    cfg['avatar']['A_1218_6']['pl'][8] = 0
    for row in variants(cfg, 1217, 10):
        wording(row, lambda t: re.sub(r'每累计参与击败2名敌方英雄', '每累计参与击败1个敌方单位（含召唤物，自然消散除外）', t).replace('，该增益本场最多5层', '，层数无上限'))
        for action in row['skill']:
            if action[0] == 'battle_stack_unconditional':
                action[3] = -1
    for row in variants(cfg, 1217, 13):
        wording(row, lambda t: t.replace('敌方英雄', '敌方单位（含召唤物，自然消散除外）').replace('2名', '1个') + ' 攻击增益可无限叠加。')
    for row in variants(cfg, 1217, 11):
        row['pl'][:2] = [0, 4]
    kits = {
        1207: (
            ('idol_n', '魅力主打歌', '对本路最前方敌人造成100%攻击力的真实伤害，将其向前拉近500距离，至前排停止。驱散其至多2个通用正面效果，使其破甲50%，持续1回合，然后号令本路友军集火一次。', 0, 1),
            ('idol_c', '魅力巡演', '带领本路所有非召唤友军转至本场累计输出最高的存活敌方英雄所在分路。每名转移成员在原位留下继承其当前35%属性的无技能幻象，持续2回合。将该敌人向前拉近500距离，并号令友军集火一次。', 2, 3),
            ('idol_p', '聚焦于你', '响应本路集火时无视攻击距离，对目标连续造成2次175%攻击力的魔法伤害，为本路每名友军回复实际生命伤害总量66%的生命。', 0, 0)),
        1223: (
            ('hunter_n', '恶魔审判', '锁定本路最前方敌人，连续射击3次，每次造成75%攻击力的真实伤害。每次命中均可触发猎手巨弩。', 0, 1),
            ('hunter_c', '双重猎杀', '净化自身2次，随后在左侧下一条开放分路召唤持续4回合的分身。分身继承自身110%的属性、小技能和被动。仅剩一条分路时，在自身旁边召唤。', 1, 3),
            ('hunter_p', '猎手巨弩', '普攻或小技能每次命中将目标击退150距离。撞到本路后墙时，额外造成180%攻击力的物理伤害并眩晕1回合。', 0, 0)),
        1218: (
            ('fiddle_n', '夺魂虹吸', '引导期间不移动、不普攻。每个自身回合结束时，对全场敌人造成175%攻击力的魔法伤害，并回复实际生命伤害总量的50%。阵亡或受到眩晕时中断引导并开始冷却。沉默不会中断引导。', 0, 1),
            ('fiddle_c', '幽魂降临', '解除通用负面效果，进入幽魂形态并免疫通用负面效果，持续至下次自身行动开始。形态结束时，移除全场生命比例高于50%的敌人的护盾并施加1层诅咒；对其余敌人造成120%攻击力的真实伤害并沉默2回合。', 2, 2),
            ('fiddle_p', '幽魂余泽', '自身受到过量治疗时，为本路其他友军各回复过量部分50%的生命。原已满血的友军改为获得1层净化。', 0, 0)),
        1228: (
            ('dj_n', '应援旋律', '依次演奏已激活的旋律。精准旋律：为全队各回复120%自身攻击力的生命，过量部分的50%转为护盾。暴击旋律：本路攻击最高的友军接下来两次普攻或技能必定暴击。韧性旋律：为全队生命比例最低的友军提供3层净化和神佑。闪避旋律：本路友军下次受到可闪避攻击时，闪避率加15个百分点。', 1, 1),
            ('dj_c', '舞动全场', '按副属性从高到低追加激活一种旋律，同时开启对应光环。四种旋律均已激活时，每次施放对全场敌人造成520%攻击力的真实伤害，并眩晕2回合。', 1, 4),
            ('dj_p', '现场混音', '普攻号令攻击范围内的本路友军集火目标一次。初始激活最高副属性的旋律，同值依次取精准、暴击、韧性、闪避。自身存活时，本路队友获得各已激活副属性的50%。', 0, 0))}
    for family, kit in kits.items():
        for slot, (kind, name, description, prep, cooldown) in zip((10, 11, 13), kit):
            for row in variants(cfg, family, slot):
                manual(row, 'dec_' + kind, name, description, prep, cooldown)
                row.pop('tipNotes105', None)
    for row in variants(cfg, 1221, 11):
        wording(row, lambda t: t + ' 施放后，自身和存活的提伯斯各获得相当于各自最大生命35%的护盾，持续3回合。')
