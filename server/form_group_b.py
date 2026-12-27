"""B roster specializations. Only the selected copy of the original skill changes.

Numbers introduced by a specialization are fixed. Existing cells continue to
grow with rank. Equipment can still address the same base action indices.
"""
from battle_forms import form_skill


def _fixed(row, index, changes):
    """Freeze just the replaced cells, leaving unrelated rank paths intact."""
    action = row['skill'][index]
    for column, value in changes.items():
        action[column] = value
    row['skillUp'] = [x for x in row.get('skillUp') or [] if x[0] != index or x[1] not in changes]
    if 'rankGrowth104' in row:
        growth = row['rankGrowth104']
        growth['magnitudes'] = [x for x in growth['magnitudes'] if x[0] != index or x[1][0] not in changes]


def _truncate(row, count):
    for k in ('skill', 'actionTargetPolicies', 'actionTargetMaxTargets', 'actionTargetLocks',
              'actionTargetGroups', 'actionTargetPolicyArgs'):
        if row.get(k):
            del row[k][count:]
    row['skillUp'] = [x for x in row.get('skillUp') or [] if x[0] < count]
    if 'rankGrowth104' in row:
        growth = row['rankGrowth104']
        growth['magnitudes'] = [x for x in growth['magnitudes'] if x[0] < count]


def configure(cfg, hero, forms):
    card = int(hero['id'].split('_')[1])

    def skill(spec, text, *overrides, slot=10, prep=None, cd=None, cast=None):
        row = form_skill(cfg, hero, forms[spec], slot)
        row['formInfo'] = text
        if prep is not None:
            row['pl'][0] = prep
        if cd is not None:
            row['pl'][1] = cd
        if cast:
            row.update(adjustedCast107=cast, adjustedActionCount107=len(row['skill']))
        for index, changes in enumerate(overrides):
            if changes:
                _fixed(row, index, changes)
        return row

    def passive(spec, text, *overrides, **options):
        return skill(spec, text, *overrides, slot=13, **options)

    if card == 1026:
        first = skill(1, '对当前目标造成350%物理伤害，突进后再造成600%物理伤害。若第二段出手前目标生命低于一半，该段改为900%物理伤害。',
                      {1: 3.5}, None, {1: 6, 4: 3}, prep=0)
        _truncate(first, 3)
        skill(2, '对当前目标造成150%物理伤害，突进后再造成150%物理伤害。回复两段实际伤害的{rank:3:1}生命，自身获得{rank:4:1}最大生命的护盾2回合。',
              {1: 1.5}, None, {1: 1.5, 4: 0})
        passive(2, '释放技能后强化接下来两次普攻，每次命中对目标追加350%魔法伤害，并回复自身15%最大生命。再次施法补至两次。', {4: 3.5, 5: .15})
    elif card == 1119:
        skill(1, '突进至前排，先斩击目标造成130%物理伤害，再对附近敌人造成170%物理伤害并施加{rank:3:3}虚弱2回合。首次及此后每三次施放时，第二斩波及本路所有敌人并眩晕1回合。', None, {1: 1.3}, {1: 1.7})
        skill(2, '突进至本路最前方敌人面前，对其造成900%物理伤害。', None, {1: 9})
        passive(2, '自身暴击率翻倍。受到直接伤害时若没有护盾且风盾就绪，获得60%最大生命的护盾1回合。每次暴击缩短风盾冷却2回合。')
    elif card == 1021:
        first = skill(1, '获得命中1回合，对当前目标造成350%物理伤害。命中敌方英雄时缩短真-精准弹幕1回合冷却。', None, {1: 3.5})
        _truncate(first, 2)
        skill(2, '获得命中1回合，对当前目标造成100%物理伤害并永久增加30%攻击，最多5层。命中敌方英雄时缩短真-精准弹幕1回合冷却。', None, {1: 1}, {2: .30})
        passive(2, '每累计3次命中敌方英雄，追加350%魔法伤害。每回合最多触发一次，叠满5层攻击增益后不限次数。', {5: 3.5})
    elif card == 1007:
        skill(1, '为本路全体友军增加55%力量2回合，突进至前排敌人面前，造成{rank:1:1}物理伤害。为本路全体友方英雄提供相当于嘉文25%最大生命的护盾2回合。',
              None, None, None, {1: .55}, cast='jarvan_b')
        skill(2, '自身力量提高70%持续2回合，随后突进至本路最前方的敌人面前，造成500%物理伤害并眩晕1回合。',
              None, {1: 5}, None, {1: .70}, cast='jarvan_b')
    elif card == 1008:
        first = skill(1, '对当前目标造成{rank:0:1}物理伤害，净化自身，获得{rank:1:1}最大生命的护盾1回合并提高25000闪避2回合。', prep=0)
        first['skill'][1][1] *= .5
        for item in first['skillUp']:
            if item[:2] == [1, 1]:
                item[2] *= .5
        for item in first['rankGrowth104']['magnitudes']:
            if item[:2] == [1, [1]]:
                item[2] *= .5
                item[3] *= .5
        passive(1, '持盾时每次闪避敌方攻击，对攻击者造成550%魔法伤害并回复自身161.4%攻击的生命。', {5: 5.5})
        skill(2, '对当前目标造成{rank:0:1}物理伤害，净化自身并获得90%最大生命的护盾1回合。若护盾留存至下次自身行动开始，对目标及其周围300范围敌人造成600%魔法伤害，眩晕1回合，并回复自身30%最大生命。',
              None, {1: .9, 3: 6})
        passive(2, '反击并入反击风暴的留盾追击，闪避时不再触发反攻。')['modCondition']['event'] = 'disabled'
    elif card == 1009:
        skill(1, '对当前目标造成{rank:0:2}物理伤害，命中时施加决斗标记2回合并眩晕1回合，再对其连续造成两次100%物理伤害。',
              {3: 1, 4: 1}, prep=0, cast='xin_b')
        skill(2, '对当前目标依次造成150%、150%、400%物理伤害并施加决斗标记2回合。自身回复{rank:2:1}攻击加6%最大生命的生命。', {2: 1.5, 3: 1.5, 4: 4}, cast='xin_b')
        passive(2, '命中已眩晕的敌方英雄时，回复自身245%攻击加8.6%最大生命的生命，并获得30%最大生命的护盾2回合。每回合最多触发一次，被动不连锁触发。', None, {6: .3})
    elif card == 1226:
        first = skill(1, '对全场所有敌人连续造成{rank:1:1}和{rank:2:1}魔法伤害，并施加2层诅咒。')
        first['skill'][0] = ['select_target', 'FX60_MAGIC']
        first['skill'][2] = ['damage', first['skill'][2][1], 2, 'FX60_MAGIC']
        first['skillUp'] = [x for x in first['skillUp'] if x[:2] != [2, 3]]
        first['rankGrowth104']['magnitudes'] = [x for x in first['rankGrowth104']['magnitudes'] if x[:2] != [2, [3]]]
        skill(2, '击退全场敌人275距离，连续造成450%和300%魔法伤害，施加40%虚弱2回合和2层诅咒。', None, {1: 4.5}, {1: 3, 3: .4})
        for index, ratio in ((1, 2), (2, .4)):
            passive(index, f'每回合连续攻击全场当前生命最低的敌方英雄5次，每次造成{int(100 * ratio)}%魔法伤害，目标阵亡后停止。哮天犬在场时，协同追加140%攻击物伤并施加25%破甲1回合。', dict.fromkeys(range(2, 7), ratio))
    elif card == 1017:
        skill(1, '对本路所有敌人造成{rank:0:1}物理伤害，跳至前排，获得90%最大生命的护盾与{rank:5:1}双抗。为本路最前方的另一名友方英雄提供潘森45%最大生命的护盾。均持续2回合。', None, None, None, None, {1: .9}, cast='pantheon_b')
        skill(2, '对本路所有敌人造成350%物理伤害，再对其中生命比例最低的敌方英雄追加500%物理伤害。', {1: 3.5}, None, {1: 5}, cast='pantheon_b')
    elif card == 1019:
        first = skill(1, '拉近前方800范围内最近的敌人，施加{rank:1:3}破甲2回合并造成450%物理伤害。命中英雄时额外叠加3层流血。', None, None, {1: 4.5}, prep=0)
        _truncate(first, 3)
        first['actionTargetMaxTargets'] = [1, 1, 1]
        passive(2, '普攻与技能伤害命中施加流血3回合，最多5层，每层每回合造成280%攻击持续伤害，对护盾伤害为3倍。任意敌人叠满5层时触发血怒，本场永久提高100%双防。', {4: 2.8})
    elif card == 1010:
        skill(1, '突进至本路生命比例最低的敌方英雄面前，造成750%魔法伤害。没有敌方英雄时攻击前排。自身获得{rank:3:1}双防2回合。', None, None, {1: 7.5}, cast='katarina_b')
        skill(2, '对本路最多4名敌人各造成260%魔法伤害，命中时降低受疗75%，持续2回合。', {1: 2.6}, cast='katarina_b')
    elif card == 1033:
        skill(1, '锁定本路施法范围内生命比例最低的敌人，先造成{rank:2:1}魔法伤害，命中时施加中毒3回合，每次造成150%攻击持续真伤。随后造成{rank:3:1}魔法伤害并回复两段实际扣血的{rank:4:1}生命。击杀后最多额外释放一次。')
        passive(1, '自身对中毒敌人造成的技能伤害提高60%。')
        skill(2, '锁定本路施法范围内生命比例最低的敌人，连续造成两次130%魔法伤害。为本路生命比例最低的友方英雄回复两段实际扣血的150%生命，并给予1层净化。', None, None, {1: 1.3}, {1: 1.3}, {1: 1.5})
    elif card == 1135:
        skill(1, '突进至本路1100范围内攻击最高的敌方英雄面前，没有合法英雄时扑向前排。连续造成300%、550%物理伤害。', None, {1: 3}, {1: 5.5})
        skill(2, '突进至前排，锁定前方450范围内生命比例最低的敌方英雄，没有合法英雄时攻击前排。连续造成200%、250%物理伤害，回复自身35%最大生命，并提高300%双抗2回合。', None, {1: 2}, {1: 2.5}, {1: .35}, {1: 3})
        passive(2, '舍弃技能暴击增幅，狩猎连击改以最大生命回复并强化双抗。', {4: 1})
    elif card == 1024:
        first = skill(1, '优先突进至本路生命比例最低的敌方英雄面前，造成650%物理伤害，回复自身{rank:2:1}攻击的生命。击杀时最多再冲锋一次。', None, {1: 6.5})
        _truncate(first, 4)
        first['skill'][0][1] = first['actionTargetPolicies'][0] = 'enemy_lane_lowest_hp_ratio_hero_fallback_any'
        second = skill(2, '突进至本路最前排敌人面前，造成{rank:1:1}物理伤害，回复自身{rank:2:1}攻击的生命并获得25%最大生命的护盾2回合。')
        _truncate(second, 4)
        second['skill'][3] = ['caster_hp_shield', .25, 2, 'FX60_SHIELD']
        passive(2, '对本路敌人造成伤害时，本路存活的敌人每比己方多一名，伤害提高50%。', {4: .50})
    elif card == 1811:
        skill(1, '突进至前排，连续造成{rank:1:1}、{rank:2:1}、{rank:3:1}物理伤害，第三段眩晕1回合。获得35%最大生命的护盾2回合。', None, None, None, None, None, {1: .35})
        passive(1, '进入战斗后暴击率翻倍，每回合首次普攻额外造成350%魔法伤害。', {5: 3.5})
        skill(2, '突进至前排，连续造成三次100%物理伤害。获得{rank:5:1}最大生命的护盾2回合，后撤700距离并发射风刃，对本路所有敌人造成450%魔法伤害。', None, {1: 1}, {1: 1}, {1: 1}, None, None, None, {1: 4.5})
    elif card == 1016:
        skill(1, '对本路最前方两名敌人各造成180%魔法伤害并眩晕1回合。', None, None, {1: 1.8}, prep=0, cast='kennen_b')
        passive(1, '本路至少两名敌人眩晕或只剩一名敌人且眩晕时，对本路眩晕敌人造成333%魔法伤害。')
        skill(2, '对当前目标连续造成两次150%物理伤害和一次650%魔法伤害，回复实际扣血的40%生命。', {1: 1.5}, {1: 1.5}, {1: 6.5}, cast='kennen_b')
        passive(2, '本路至少两名敌人眩晕或只剩一名敌人且眩晕时，对本路眩晕敌人造成500%魔法伤害，暴击时延长眩晕1回合。', {4: 5})
    elif card == 1054:
        passive(1, '开战时拥有60怒气，每次造成伤害或受到直接攻击获得5怒气。达到100时永久化龙，净化并回满生命，最大生命提高45%，攻击提高60%。化龙后敌人所受灼烧伤害的50%转为自身护盾。')
        passive(2, '每次造成伤害或受到直接攻击获得5怒气，达到150时永久化龙，净化并回满生命，最大生命提高100%、攻击提高60%、双抗提高50%。化龙后每次小技能额外施放一次，灼烧伤害的80%转为自身护盾。', {4: .8})
        skill(2, '对当前目标造成两次{rank:0:1}物理伤害，对目标及附近200范围至多3名敌人施加烧伤3回合，每次造成{rank:2:2}攻击持续真伤，化龙后提高至450%。自身双抗提高{rank:3:1}，持续2回合。')
    elif card == 1123:
        first = skill(1, '对本路所有敌人造成300%攻击真实伤害，施加{rank:1:3}衰弱2回合和2层诅咒。', {1: 3}, prep=0)
        first['actionTargetPolicyArgs'] = [None, None, None]
        second = skill(2, '对全图所有敌人造成{rank:0:1}攻击真实伤害，施加{rank:1:3}衰弱2回合。')
        _truncate(second, 2)
        rage = passive(2, '就绪后受到一次敌方伤害时，立即对本路敌人造成200%物理伤害并眩晕1回合，自身双抗提高100%持续2回合。护盾承伤也能触发。', {5: 2}, None, {6: 1})
        rage['modCondition']['everyEvents'] = 1
