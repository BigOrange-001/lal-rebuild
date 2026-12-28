"""Player-facing descriptions, applied after the final skill and form overrides.

Only edit text. A position below is an action and field, never a percentage
inferred from rounded endpoints. Reuse the client's ranked action array.
"""
import re
from functools import lru_cache

from hero_iteration_103 import _render_base_info


_SPAN = re.compile(r'\d+(?:\.\d+)?%至\d+(?:\.\d+)?%|\d+至\d+(?=点暴击)')
# Order follows the sentence, which can differ from execution order.
_BINDINGS = {
    '生命宝珠': ((0, 1), (1, 1), (2, 1)),
    '旋风斩': ((0, 4), (0, 5)),
    '暗影突袭': ((1, 3), (2, 1), (3, 1), (4, 1)),
    '快速拔枪': ((0, 4), (0, 5)),
    '回旋刃': ((0, 1), (1, 1)),
    '疾风斩': ((1, 1), (2, 1), (3, 3)),
    '欺诈突袭': ((3, 4), (1, 2), (2, 1)),
    '狩猎连击': ((1, 1), (2, 1), (3, 1), (4, 1)),
    '苍白之瀑': ((0, 4), (0, 5)),
    '咒术青蛇': ((2, 5),),
    '狩猎之刃': ((1, 1), (2, 1), (3, 1), (5, 1), (7, 1)),
    '荒芜': ((0, 4),),
    '魅力主打歌': ((0, 4),),
    '夺魂虹吸': ((0, 4), (1, 3)),  # optional armor reduction from equipment
    '应援旋律': ((0, 4), (1, 1)),  # optional equipment heal
    '恶魔审判': ((0, 4),),
    '胡萝卜急射': ((0, 4), (0, 5)),
    '通缉射击': ((0, 4),),
    '天音回响': ((0, 4), (0, 5)),
    '折翼舞步': ((0, 6), (0, 7), (0, 4), (0, 5)),
    '品尝恐惧': ((0, 4), (0, 5)),
    '寒霜棱羽': ((0, 4), (0, 5)),
    '时光交错刃': ((0, 4),),
}


def _ranked(row, text):
    actions = row['skill']
    if not actions:
        return text
    first = actions[0]
    if first[0] == 'damage_chain' and len(first) > 7 and first[6] == 'enemy_lane_behind_primary':
        # The second hit adds the kill bonus to its own (possibly equipped) damage.
        text = re.sub(r'若第一击击败目标，弹射倍率提高至[\d.]+%(?:至[\d.]+%)?。'
                      r'仅弹射一次，没有合法弹射目标时结束，不回打原目标。',
                      '若首击击杀目标，弹射伤害提高至{rankSum:0:2.1:7}。', text)
    if row['name'] == '冥界收割' and first[0] == 'sunder_percent':
        text = text.replace('对本路2名敌人造成280%攻击魔伤并削弱25%双防2回合，自身恢复本次累计伤害的25%。',
                            '对本路2名敌人造成{rank:0:1}魔法伤害，使其双防降低{rank:0:3}，持续2回合。'
                            '回复相当于本次总伤害{rank:1:1}的生命。')
    if row['name'] == '沙兵召唤' and len(actions) > 1 and actions[1][0] == 'rally_soldiers':
        text = text.replace('沙兵整备：小技能召唤后整备自己的沙兵，延续存活时间并恢复生命。',
                            '为自己的沙兵各回复{rank:1:5}最大生命，力量提高{rank:1:6}，持续2回合。'
                            '沙兵剩余存活时间不足3回合时延长至3回合。')
    if row['name'] == '潮汐涌泉' and first[0] == 'cure':
        text = text.replace('敌人造成{rank:0:1}魔法伤害', '敌人造成{rank:1:1}魔法伤害')
    if row['name'] == '横扫回复' and first[0] == 'move_to_target_lane':
        text = re.sub(r'连续造成\{rank:1:1\}、\{rank:1:1\}、[\d.]+%物理伤害',
                      '依次造成{rank:1:1}、{rank:2:1}、{rank:3:1}物理伤害', text)
        text = text.replace('随后回复自身攻击力{rank:1:1}的生命', '随后回复自身攻击力{rank:4:1}的生命')
    if row['name'] == '真-幻影连打' and len(actions) >= 5 and first[1] != actions[1][1]:
        text = text.replace('每次造成{rank:0:1}攻击力真实伤害',
                            '首次造成{rank:0:1}真实伤害，后4次各造成{rank:1:1}真实伤害')
    if row['name'] == '飞叶联动' and first[1] == 'six_talon_n' and first[4] != first[5]:
        text = text.replace('去程和回程各造成{rank:0:4}物理伤害', '依次造成{rank:0:4}和{rank:0:5}物理伤害')
    if row['name'] == '贯日长矛':
        text = text.replace('随后跃至最前排敌人面前造成{rank:0:1}', '随后突进至最前方敌人面前造成{rank:2:1}')
    if row['name'] == '生命宝珠':
        text = text.replace('宝珠返回时再造成{rank:0:1}', '再造成{rank:1:1}')
    if row['name'] == '圣锤猛击':
        text = text.replace('再造成{rank:1:1}魔法伤害', '再造成{rank:2:1}魔法伤害')
    # Some relic copies predate the balance overlay. Their main action
    # can be fixed even when the equipment action in the same row levels.
    if row.get('relic_source_skill') and first[0] == 'manual_ability' and first[1] in (
            'dec_fiddle_n', 'dec_dj_n', 'dec_hunter_n', 'dec_idol_n'):
        text = re.sub(r'(?<![\d.])\d+(?:\.\d+)?%(?=(?:自身)?攻击力)', '{rank:0:4}', text, count=1)
    if not _SPAN.search(text):
        return text
    name = row['name']
    if name == '飞叶联动' and first[1] == 'six_talon_n':
        # The return hit can have a separate equipment bonus. Path damage is
        # half the outgoing hit, once, regardless of the return bonus.
        _, newline, extra = text.partition('\n')
        return ('对本路1200范围内攻击力最高的敌方英雄依次造成{rank:0:4}和{rank:0:5}物理伤害。'
                '范围内没有敌方英雄时，改为攻击最前方的敌人。'
                '对路径上的其他敌人造成{half:0:4}物理伤害。' + newline + extra)
    if name == '钢铁冲击':
        text = re.sub(r'对本路全体敌人连续发动3次冲击，[^。]+。每次冲击从前向后穿透，',
                      '对本路全体敌人依次造成{rank:0:1}、{rank:1:1}、{rank:2:1}物理伤害。每段从前向后，', text)
        return text
    if name not in _BINDINGS:
        return text
    fields = iter(_BINDINGS[name])

    def replace(match):
        i, j = next(fields)
        kind = 'rank' if '%' in match[0] else 'flat'
        return f'{{{kind}:{i}:{j}}}'

    return _SPAN.sub(replace, text)


# Older cards and NPCs share simple native actions with no damage template.
_HIT = re.compile(r'(造成|受到)(?:高额|大量)?(物理|魔法|真实)伤害')
_DAMAGE = {'damage', 'silence', 'stun', 'suck', 'weak', 'push', 'pull', 'poison', 'burn', 'combo'}


def _legacy(row, text):
    actions = row['skill']
    if not actions:
        return text
    first = actions[0]
    if row['name'] in ('坚守技能', '坚守队长技') and first[0] == 'damage' and not text:
        return '对目标造成{rank:0:1}物理伤害。'
    if text.startswith('释放闪电弹射攻击') and '{' not in text and first[0] == 'damage':
        return text.replace('释放闪电弹射攻击2个目标。', '对最多2名敌人各造成{rank:0:1}魔法伤害。')
    if first[0] in ('locked_combo_weak', 'combo') and not re.search(r'\d+%|\{', text):
        damage = '物理伤害' if first[2] == 1 else '魔法伤害'
        hit = f'每次造成{{rank:0:1}}{damage}。'
        if first[0] == 'locked_combo_weak':
            return f'对本路一名敌人连续攻击{first[3]}次，' + hit + f'若目标存活，使其攻击力降低{{rank:0:4}}，持续{first[5]}回合。'
        if '每次选择' in text:
            return f'连续攻击{first[3]}次，每次选择一名存活的敌人，造成{{rank:0:1}}{damage}。'
        if '连续投掷匕首' in text:
            return f'对本路一名敌人连续造成{first[3]}次{{rank:0:1}}{damage}。'
    if not _HIT.search(text):
        return text
    hits = [i for i, action in enumerate(actions) if action[0] in _DAMAGE and action[1] > 0]
    if row['name'] == '毒影迷踪' and hits == [3, 4]:
        return text.replace('造成真实伤害并附加中毒', '依次造成{rank:3:1}和{rank:4:1}真实伤害并施加中毒')
    if len(hits) == 1:
        i = hits[0]
        text = _HIT.sub(rf'\1{{rank:{i}:1}}\2伤害', text, count=1)
        if actions[i][0] == 'suck':
            text = re.sub(r'并(?:按(?:所造成伤害的一部分|造成的伤害|实际伤害|伤害))?恢复(?:自身|部分)?生命',
                          f'并回复相当于本次伤害{{rank:{i}:3}}的生命', text)
    return text


# Keep movement, targeting, hit order, summons and named mechanics. Strip
# animation directions only in their original phrases, never from skill names.
_PHRASES = (
    ('人形态后跃200投出标枪，按距离造成{rank:0:4}至{rank:0:5}魔法伤害（600达上限）并施加捕猎2回合',
     '人形态后退200距离，造成{rank:0:4}魔法伤害并施加捕猎2回合。距离越远伤害越高，达到600距离时提高至{rank:0:5}'),
    ('人形态后跃200投出标枪，按距离造成{rank:0:4}至{rank:0:5}魔法伤害，600达上限，并施加捕猎2回合',
     '人形态后退200距离，造成{rank:0:4}魔法伤害并施加捕猎2回合。距离越远伤害越高，达到600距离时提高至{rank:0:5}'),
    ('对本路所有敌人造成{rank:0:4}至{rank:0:5}物理伤害，目标生命比例越低伤害越高',
     '对本路所有敌人造成{rank:0:4}物理伤害。目标生命比例越低，伤害越高，最高为{rank:0:5}'),
    ('人形态后跃200投出标枪，造成', '人形态后退200距离，造成'),
    ('沙兵横扫的魔法伤害', '沙兵的魔法伤害'),
    ('每回合发射五道天雷，对全场', '每回合对全场'),
    ('每2次自身行动投出圆盾对', '每行动2次，对'),
    ('从自身与壁垒搭档处同时射出炫光，分别对周围', '同时对自身和壁垒搭档周围'),
    ('向全体存活敌人发射弹体，命中时施加', '对全体敌人施加'),
    ('向全图最多4名不同敌人各投出1张牌，造成', '对全场最多4名不同的敌人各造成'),
    ('向其他路攻击最高的敌方英雄发射必中光矛，造成', '对其他路攻击力最高的敌方英雄造成必中伤害，数值为'),
    ('向最近的敌人发射连锁闪电，首个目标', '对最近的敌人造成'),
    ('向最近的敌人投出锁链，造成', '对最近的敌人造成'),
    ('投出暗影飞刃，优先锁定', '优先对'), ('随后飞刃在本路敌人间', '随后在本路敌人间'),
    ('向本路1500范围内攻击力最高的敌方英雄投掷毒刃，造成', '对本路1500范围内攻击力最高的敌方英雄造成'),
    ('向本路最前方敌人掷出卷曲器，去程与回程各造成', '对本路最前方的敌人连续造成2次'),
    ('对本路前排掷出卷曲器，去程', '对本路前排造成'), ('同次施放返回时再造成', '随后再次造成'),
    ('返程原目标死亡时', '若原目标阵亡，第二次攻击'),
    ('向本路生命比例最低的敌人连续射击6次，每镖造成', '对本路生命比例最低的敌人连续造成6次'),
    ('同一目标每命中3镖', '每命中同一目标3次'), ('每镖', '每次'),
    ('对其齐甩三张王牌共造成', '对其共造成'), ('对攻击者发射1枚必中飞镖，造成', '对攻击者必定命中，造成'),
    ('连续投出6颗法球，每颗造成', '连续造成6次'), ('，全部锁定该目标', ''),
    ('后撤700距离并发射风刃', '后撤700距离'), ('后跃200发射重炮', '后退200距离'),
    ('分别投出一张牌：', '依次施加以下效果。'), ('投出酒桶，将', '将'),
    ('投掷匕首，造成', '对其造成'), ('合计最多3次斩击', '最多造成3段伤害'),
    ('无视距离向攻击者发射2镖，每次必中并造成', '无视距离，必定命中攻击者，连续造成2次'),
    ('每次施放后，之后的每次施放永久增加2发弹体，战斗内无叠加上限', '每次施放后，攻击次数永久增加2次，无上限'),
    ('每次施放后永久增加2枚弹体', '每次施放后攻击次数永久增加2次'),
    ('分身继承同等级的小技能和被动，导弹数独立叠加', '分身继承同等级的小技能和被动，攻击次数独立叠加'),
    ('发射3发弹体，按前排到后排轮流分配给本路所有敌方单位，每发造成', '从前到后轮流攻击本路敌人3次，每次造成'),
    ('发射贯穿黑雷打击本路最前排及后方最近共最多2名敌人，各造成', '对本路最前方及其身后最近的敌人各造成'),
    ('连续射击本路当前目标三次，每次造成', '对本路当前目标连续造成3次'),
    ('向全场最多2名眩晕的敌人追射，每发必中且必暴，造成', '对全场最多2名眩晕的敌人造成必定命中且必定暴击的'),
    ('施放时立即连射3轮贯通弩箭，每轮穿透本路所有敌人造成', '施放时立即对本路所有敌人连续造成3次'),
    ('蘑菇每回合对本路生命比例最低的敌人连续发射5发飞弹，每发造成', '蘑菇每回合对本路生命比例最低的敌人连续造成5次'),
    ('皮克斯协同齐射飞弹，连续发射3枚，每枚造成', '皮克斯连续造成3次'), ('皮克斯协同齐射飞弹，追加', '皮克斯额外造成'),
    ('连续造成3次打击', '连续攻击3次'), ('必中射击全场生命比例最低的通缉目标', '优先选择全场生命比例最低的通缉目标，本次攻击必中'),
    ('对本路前排连射3箭，每箭造成', '对本路前排连续造成3次'), ('对本路生命比例最低的敌人连射3箭，每箭造成', '对本路生命比例最低的敌人连续造成3次'),
    ('依次施展折翼之舞三式，突进并打击主目标及附近敌人，分别造成', '突进后对主目标及附近敌人依次造成'),
    ('依次施展折翼之舞三式，突进打击主目标及附近敌人，分别造成', '突进后对主目标及附近敌人依次造成'),
    ('自身后退400距离，与本路每个影分身各投掷1枚飞镖，攻击本路所有敌人。每枚飞镖以', '自身后退400距离，与本路每个影分身各攻击本路所有敌人1次。每次以'),
    ('造成发射者{rank:0:4}物理伤害', '造成{rank:0:4}物理伤害'), ('撕咬造成', '并造成'), ('对本路前排射出两箭，每箭', '对本路前排连续造成2次'),
    ('对心印最多的敌人射出三箭，每箭', '对心印最多的敌人连续造成3次'),
    ('每发独立索敌并结算死亡', '每次重新选择目标'), ('每第3次施放本技能时', '每施放3次'),
    ('在其位置引爆炸弹：对主目标造成', '对其造成'), ('相当于自身100%攻击力的真实伤害', '100%真实伤害'),
    ('普攻造成200%物理伤害。每点怒气使暴击率提高0.4%；暴击属性带来的暴击伤害提高30%。每损失1%生命，攻击力提高0.8%，最多60%。受到致死伤害时进入无尽怒火。',
     '普攻造成200%物理伤害。每点怒气提高0.4%暴击率，暴击属性提供的暴击伤害提高30%。每损失1%生命，攻击力提高0.8%，最多60%。受到致死伤害时进入无尽怒火。'),
    ('穿戴无尽之刃时，普攻伤害系数提高至256%攻击力。凛冬怒火激活时，怒气获取量和各来源的获取限额提高80%，总上限仍为100。',
     '装备无尽之刃时，普攻伤害提高至256%。凛冬怒火使怒气获取量和各来源获取上限提高80%，怒气上限仍为100。'),
    ('上限100，开战20。普攻命中+5，暴击再+5；技能每命中1名敌人+5，每次最多15；受到敌方直接伤害+2，每次行动间隔最多8；自身行动未造成伤害-10。',
     '开战20，上限100。普攻命中+5，暴击再+5。技能每命中1人+5，每次最多15。受敌方直接伤害+2，两次行动间最多8。行动未造成伤害时-10。'),
    ('生命保留1点，获得60怒气，攻击力独立提高60%，免疫诅咒，期间生命不低于1；任队长持续3回合，否则2回合。结束时清空怒气、解除自身减益并回复35%最大生命。冷却12回合，每场最多2次；先于神佑结算且不消耗神佑；沉默不影响触发，虚弱、击退和控制仍生效。',
     '保留1点生命，获得60怒气。2回合内生命不低于1，攻击力独立提高60%，免疫诅咒。任队长时持续3回合。结束时清空怒气，解除减益并回复35%最大生命。冷却12回合，每场限2次。优先于神佑且不消耗神佑。沉默不阻止触发，虚弱、击退和控制仍生效。'),
    ('每发命中额外施加', '每次命中额外施加'),
    ('轰出光波造成', '造成'), ('余晖跨路追击其他路最低血比的1名敌方英雄造成', '再对其他路生命比例最低的敌方英雄造成'),
    ('依次演奏已激活的旋律', '依次触发已激活的旋律'), ('仅演奏开战时最高副属性对应的旋律', '仅触发开战时最高副属性对应的旋律'),
    ('护盾值为盖伦最大生命值的', '护盾值为盖伦最大生命的'),
    ('每层黄金意志额外提供', '每层黄金意志再加'),
    ('顺劈本路最前方的敌人及其身后400范围内的所有敌人，造成', '对本路最前方敌人及其身后400范围内的敌人造成'),
    ('裁决本路当前生命值最低的敌方英雄，造成', '对本路当前生命值最低的敌方英雄造成'),
    ('优先裁决本路', '优先选择本路'),
    ('随后双兵横扫前方350范围敌人造成', '随后两名沙兵对前方350范围内的敌人造成'),
    ('随后横扫前方350范围敌人，造成', '随后对前方350范围内的敌人造成'),
    ('连续斩击三次，分别造成', '依次造成'), ('连续挥爪造成', '依次造成'),
    ('向前挥出旋风使命中的敌人', '使命中的敌人'), ('最后重击造成', '最后造成'),
    ('斩击最前方敌人及其后方450范围内的敌人三次', '对最前方敌人及其后方450范围内的敌人造成3段伤害'),
    ('斩击本路前排，造成', '对本路前排造成'), ('斩击本路前排造成', '对本路前排造成'),
    ('先斩击目标造成', '先对目标造成'), ('额外斩击前方420范围内敌人，造成', '对前方420范围内的敌人额外造成'),
    ('期间折翼舞步斩击覆盖全路', '期间折翼舞步影响本路所有敌人'),
    ('突进挥出三段斩击', '突进后造成3段伤害'), ('第三段重劈对', '第三段对'),
    ('突进挥出三剑，每剑攻击', '突进后连续攻击3次，每次选择'), ('突进挥出两剑，每剑对', '突进后连续攻击2次，每次对'),
    ('前两剑各造成', '前两次各造成'), ('第三剑造成', '第三次造成'),
    ('突进斩击本路当前目标', '突进至本路当前目标面前'), ('继续连斩', '再次施放'),
    ('该次斩击结算前', '命中前'), ('连续斩击3次，每次', '连续造成3次'),
    ('空中连斩结束后', '队长技结束后'), ('额外斩击本路最高攻击英雄', '额外攻击本路攻击力最高的英雄'),
    ('第一段斩击转为', '第一段伤害转为'), ('第三段斩击转为', '第三段伤害转为'),
    ('第二斩波及', '第二段伤害波及'), ('合计最多5次斩击', '最多造成5段伤害'),
    ('召唤暗影尖刺锁定', '选择'), ('发射风刃对本路最多3名敌人追加', '对本路最多3名敌人额外造成'),
    ('音波对本路最前方敌人造成', '对本路最前方敌人造成'), ('随后突进追击造成', '随后突进并造成'),
    ('向本路最前方敌人及后方600范围内另一名敌人掷出卷曲器，去程与回程分别造成',
     '对本路最前方敌人及其后方600范围内另一名敌人造成2段伤害，每段造成'),
    ('挥出暗影鞭刃锁定', '对'), ('射击本路攻击最高的敌人，造成', '对本路攻击力最高的敌人造成'),
    ('对本路攻击最高的敌人连射3镖，每镖造成', '对本路攻击力最高的敌人连续造成3次'),
    ('第3镖命中', '第3次命中'), ('投出极冰套索，', ''), ('投掷毒桶对', '对'),
    ('发射寒冰法球对', '对'), ('射出冰刺造成', '造成'), ('射出一箭造成', '造成'),
    ('射出重箭造成', '造成'), ('发射灵弹将', '将'), ('投出套索将', '将'),
    ('投掷立即爆炸的蘑菇，', ''), ('发射毁灭火球在', '在'), ('发射火球，连续弹射', '连续弹射'),
    ('向本路最高攻敌人射出吹箭，造成', '对本路攻击力最高的敌人造成'),
    ('向本路攻击力最高的敌人射出吹箭，造成', '对本路攻击力最高的敌人造成'),
    ('向本路最高攻敌方英雄投出鱼饵造成', '对本路攻击力最高的敌方英雄造成'),
    ('从自身与壁垒搭档处同时射出炫光，对各自周围', '同时对自身和壁垒搭档周围'),
    ('两道同时命中', '两次都命中'), ('释放闪电弹射攻击最多2个目标，各造成', '对最多2名敌人各造成'),
    ('向本路射出一道圣光。', ''), ('射出一箭，贯穿本路。对首个目标', '对本路首个目标'),
    ('射出一箭贯穿本路。对首个目标', '对本路首个目标'), ('下个自身回合开始时对本路', '下个自身回合开始时，对本路'),
    ('每回合对敌方单体进行五次打击，每次造成', '每回合对一名敌人连续造成5次'),
    ('按黄牌、红牌、蓝牌顺序循环切牌（开战首张为黄牌）打击当前目标', '对当前目标依次循环使用黄牌、红牌和蓝牌'),
    ('自身和本路每个分身各投一镖，攻击本路生命比例最低的敌人，造成', '自身和本路每个分身分别对本路生命比例最低的敌人造成'),
    ('所有弹射在一次释放内完成。', ''), ('两段伤害在一次释放内完成。', ''),
    ('两段在一次释放内完成并锁定同一批目标', '两段的目标相同'),
    ('六段在一次释放内完成，阵亡目标跳过，不将剩余伤害转移给其他单位', '目标阵亡后，剩余伤害不转移'),
    ('本人与本路每个分身各向本路全敌投一镖，对生命比例最低者造成', '自身和本路每个分身分别对本路生命比例最低的敌人造成'),
    ('本人与本路每个分身各投一镖，攻击本路生命比例最低的敌人，造成', '自身和本路每个分身分别对本路生命比例最低的敌人造成'),
    ('每次释放主动技能后饮酒，', '每次施放主动技能后，'),
    ('释放狂风剑气对其', '对其'), ('永恩队长技能的斩击段', '永恩队长技的第三段伤害'),
    ('本次队长技能释放期间命中额外提高30000点，释放结束后还原', '施放队长技期间，命中提高30000点'),
    ('突进重砸面前300范围最多3名敌人造成', '突进后对前方300范围内最多3名敌人造成'),
    ('随后驱动本路所有触手依次猛击一次', '随后本路所有触手依次攻击1次'),
    ('驱动1条深海触手猛击目标及周围250范围最多3名敌人造成', '1条深海触手对目标及周围250范围内最多3名敌人造成'),
    ('驱动1条触手猛击目标及周围250范围最多3名敌人，造成', '1条触手对目标及周围250范围内最多3名敌人造成'),
    ('触手每次猛击命中', '触手每次命中'), ('触手猛击不再回复生命', '触手命中时不再回复生命'),
    ('打击本路最前排及后方最近共最多2名敌人，各造成', '对本路最前方及其身后最近的敌人各造成'),
    ('下次普攻连射两枪，每枪各算一次普攻，依次造成', '下次普攻变为2次独立普攻，依次造成'),
    ('下次普攻连射两枪，每枪各算一次普攻，造成', '下次普攻变为2次独立普攻，每次造成'),
    ('每枪均缩短全部主动技能1回合冷却', '每次都使所有主动技能的冷却缩短1回合'),
    ('下次双枪连射消耗全部层数', '下次双重普攻消耗全部层数'), ('第二枪伤害提高至', '第二次普攻伤害提高至'),
    ('双枪两发均额外获得', '两次普攻均额外获得'),
    ('结束时释放一次{rank:0:5}攻击全路剑气，按目标已损生命比例最多提高', '结束时对本路敌人造成{rank:0:5}物理伤害。目标损失的生命比例越高，伤害越高，最多提高'),
    ('立即依次打出一次满额炮击（{rank:0:4}物理伤害与{rank:0:5}破甲2回合）与一次锤击（{rank:0:6}攻击加{rank:0:7}自身最大生命物理伤害并击退250码），',
     '造成{rank:0:4}物理伤害并施加{rank:0:5}破甲2回合。再造成相当于{rank:0:6}攻击力与{rank:0:7}自身最大生命之和的物理伤害，并击退250距离。'),
    ('以圣光攻击同路一名敌人，造成', '对本路一名敌人造成'),
    ('向同一路最多3名敌人投出卡牌，造成', '对本路最多3名敌人造成'),
    ('向同一路最多3名敌人掷出卡牌，造成', '对本路最多3名敌人造成'),
    ('向本路1200范围内攻击最高的敌方英雄投射刀锋', '选择本路1200范围内攻击力最高的敌方英雄'),
    ('刀锋路径上的本路其余敌人', '路径上的其他敌人'), ('第三箭后', '第三次攻击后'),
    ('本路敌方最前排面前', '本路最前方的敌人面前'), ('无合法敌方英雄时选择最前排敌人', '没有敌方英雄时选择最前方的敌人'),
    ('没有合法英雄时', '没有英雄时'), ('合法存活目标', '存活目标'),
    ('技能固定1级，', ''), ('召唤物出场时技能固定1级。', ''), ('恐惧在本作表现为无法行动', '恐惧期间无法行动'),
    ('原生保命和复生', '免死和复活'), ('各段可按原生规则暴击', '每段均可暴击'),
    ('原生治疗含自身最大生命项与治疗修正。', ''), ('提升命中与闪避；', '提升命中与闪避。'),
    ('攻击力面板的buff 持续4回合每层的持续时间独立计算也就是没被控可以叠4层', '攻击力的增益，持续4回合，每层独立计时'),
    ('本路内不受距离限制', '本路内不限距离'),
    ('每次正常释放最多追加一次，追加释放不能继续触发追加', '每次施放最多追加1次'),
    ('三次位移和攻击在一次释放中完成，每轮重新选敌', '每轮重新选择目标'),
)


@lru_cache(maxsize=8192)
def _clean(text):
    text = re.sub(r'并向(本路\d+范围内攻击力最高的敌方英雄（[^）]+）)投掷欺诈毒刃，造成', r'并对\1造成', text)
    text = re.sub(r'向(全场(?:最多)?\d+名(?:不同)?敌人)各?投出1张牌，造成', r'对\1各造成', text)
    text = re.sub(r'连续射出(\d+)箭，每箭造成|连续射击(\d+)次，每次造成', r'连续造成\1\2次', text)
    text = re.sub(r'(?:发射电能|投掷石块|投掷标枪|以圣光)攻击一名敌人，造成', '对一名敌人造成', text)
    text = re.sub(r'攻击一名敌人，?造成', '对一名敌人造成', text)
    text = re.sub(r'相当于自身([\d.]+%)攻击力的真实伤害', r'\1真实伤害', text)
    text = re.sub(r'([}%])攻击力?的?(物理|魔法|真实)伤害', r'\1\2伤害', text)
    text = re.sub(r'([}%])攻击(物伤|魔伤|真伤)', r'\1\2', text)
    text = text.replace('物伤', '物理伤害').replace('魔伤', '魔法伤害').replace('真伤', '真实伤害')
    for before, after in _PHRASES:
        text = text.replace(before, after)
    text = re.sub(r'([，；。])。+', '。', text)
    text = re.sub(r'发射(\d+)枚弹体，从前到后轮流攻击本路所有敌人，每发造成', r'从前到后轮流攻击本路敌人\1次，每次造成', text)
    text = re.sub(r'发射([\d.]+%)炮台攻击力?的激光', r'造成炮台攻击力\1的伤害', text)
    text = re.sub(r'攻击650范围内距离自己最远的敌人，造成(\{scale:[^}]+\})—(\{scale:[^}]+\})魔法伤害，倍率随施放距离从0到650线性增加；命中后施加自身专属的狩猎标记，持续目标3回合。',
                  r'对650范围内最远的敌人造成\1魔法伤害。距离越远，伤害越高，达到650距离时提高至\2。命中后施加自己的狩猎标记，持续目标3回合。', text)
    text = re.sub(r'各造成(\{linear:[^}]+\})—(\{linear:[^}]+\})物理伤害，倍率随各目标已损失生命比例线性增加。',
                  r'各造成\1物理伤害。目标生命比例越低，伤害越高，最高为\2。', text)
    text = re.sub(r'普攻追射([\d.]+%|\{rank:[^}]+\})真实伤害激光', r'普攻额外造成\1真实伤害', text)
    text = text.replace('合法', '')
    return text.strip()


# Exclusive equipment appends a separate action. Its amounts may level with
# the skill or stay fixed on a form, independently of the main effect.
_EXTRA_EFFECTS = {
    'damage': '对{target}额外造成{value}物理伤害。',
    'sunder_percent': '使{target}双防降低{value}，持续1回合。',
    'weak_percent': '使{target}攻击力降低{value}，持续1回合。',
    'steel': '自身双防提高{value}，持续1回合。',
    'caster_ap_shield': '为{target}提供施法者攻击力{value}的护盾，持续1回合。',
    'caster_hp_heal': '为{target}回复施法者最大生命{value}的生命。',
    'heal_ap': '自身回复攻击力{value}的生命。',
    'dispel_good': '驱散{target}的1个增益。',
    'purify': '净化自身。',
    'burn': '使{target}灼伤2回合，每回合造成{value}攻击力的持续伤害。',
}
_TARGETS = {
    'ally_self': '自身',
    'enemy_lane_frontmost': '本路最前方的敌人',
    'ally_all_lowest_hp_ratio': '全场生命比例最低的友军',
    'enemy_global_lowest_hp_ratio_hero': '全场生命比例最低的敌方英雄',
    'enemy_lane_highest_attack_hero_fallback_any': '本路攻击力最高的敌方英雄（没有英雄时选择其他敌人）',
}


def _extra(row, text):
    n = row.get('equipment_base_action_count_104')
    if n is None or n + 1 != len(row['skill']) or not row.get('actionTargetPolicies'):
        return text
    action = row['skill'][n]
    kind = action[0]
    target = _TARGETS.get(row['actionTargetPolicies'][n])
    if kind not in _EXTRA_EFFECTS or (not target and kind != 'heal_ap'):
        return text
    column = 3 if kind in ('weak_percent', 'sunder_percent') else 1
    clause = _EXTRA_EFFECTS[kind].format(target=target, value=f'{{rank:{n}:{column}}}')
    # Replace just the appended effect, keeping other equipment bonuses.
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.startswith('【装备·') or (line.startswith('装备·') and
                ('：小技能' in line or '施放后' in line) and line.count('·') == 1):
            lines[i] = '【装备】' + clause + ('本路内不限距离。' if '本路无施法距离限制' in line else '')
            break
    else:
        lines.append('【装备】' + clause)
    return ('' if row.get('formInfo') else '\n').join(lines)


def _decorate(row, field):
    original = row.get(field) or row.get('info') or ''
    template = _clean(_extra(row, _legacy(row, _ranked(row, original))))
    if row.get('tipNotes105'):
        notes = []
        for term, detail in row['tipNotes105']:
            if term == '沙兵' and any(a[0] in ('summon', 'rally_soldiers') and a[2] == 'A_3002_2' for a in row['skill']):
                detail = '继承阿兹尔800%最大生命和100%双防，攻击力为0'
            if term == '超限形态':
                # The extra hit differs by form. The current ratio is in the body.
                detail = '叠满5层超能充能后永久生效。净化并获得1次神佑，普攻额外造成真实伤害'
            notes.append([term, _clean(detail).replace('\n', '')])
        row['tipNotes105'] = notes
    if template != original:
        row[field] = template
    if field == 'formInfo':
        # A copied base template may still reference the pre-form action order.
        row['rankInfoTemplate'] = template
    # Non-interactive consumers without a skill level receive the rank-one
    # preview. Keep any appended relic effect on the fallback description.
    info = row.get('info') or ''
    if field == 'formInfo' or template != original or _SPAN.search(info) or '{' in info:
        preview = dict(row, rankInfoTemplate=template, info=template)
        _render_base_info(preview)
        info = preview['info']
        if '{wave:' in info:
            def wave(m):
                extra = row['skill'][int(m[1])][1] * row['steelWavePierce107']
                return f'{round(extra*100, 2):g}%'
            info = re.sub(r'\{wave:(\d+)\}', wave, info)
        if '{part:' in info:
            def part(m):
                factor = row.get('equipment_parts_104', {}).get(m[1], 1)
                return f'{round(float(m[2])*factor, 2):g}%'
            info = re.sub(r'\{part:([a-z_]+):([\d.]+)\}', part, info)
        if '{rankSum:' in info or '{half:' in info:
            def coefficient(m):
                value = row['skill'][int(m[1])]
                for key in m[2].split('.'):
                    value = value[int(key)]
                value = value + row['skill'][int(m[1])][int(m[3])] if m[3] else value / 2
                return f'{round(100 * value, 2):g}%'
            info = re.sub(r'\{(?:rankSum|half):(\d+):([\d.]+)(?::(\d+))?\}', coefficient, info)
        if row.get('abyss_relic_A'):
            from abyss_relics import main_text
            effect = main_text(row['abyss_relic_A'])
            if effect not in info and effect in row.get('info', ''):
                info += '\n' + effect
        row['info'] = info


def apply_skill_copy(cfg):
    for row in cfg['skill'].values():
        _decorate(row, 'rankInfoTemplate')
    for hero in cfg['avatar'].values():
        for form in hero.get('battleForms', ()):
            for row in form.get('skillOverrides', {}).values():
                _decorate(row, 'formInfo')
            for key, text in form.get('skillInfo', {}).items():
                form['skillInfo'][key] = _clean(text)
    _clean.cache_clear()
