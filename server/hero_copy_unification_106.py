"""Roster-wide unification of legacy hero skill descriptions (2-star to 6-star).

Runs inside apply_player_copy_104 after all numeric scaling, equipment/bond
variants, and rank growth templates have been finalized. Never alters skill
actions, timings, or {rank}/{flat}/{scale}/{linear} placeholders.
"""

import re

# Targeted structural repairs for legacy unpunctuated or garbled skill strings,
# preserving any {rank:...}/{flat:...} tokens inside rankInfoTemplate.
_TARGETED_REWRITES = (
    # 1016 凯南 (3-5★ normal & captain)
    (
        re.compile(r'对目标敌人造成(\S+?)物理2次\s+(\S+?)魔法1次\s+并眩晕一回合'),
        r'对当前目标连续造成2次\1物理伤害与1次\2魔法伤害，并眩晕1回合',
    ),
    (
        re.compile(r'对600范围内敌人造成(\S+?)\s+(\S+?)\s+(\S+?)伤害\s+并眩晕一回合\s+并为自身施加(\S+?)生命值的护盾'),
        r'对周围600范围敌人依次造成\1、\2、\3魔法伤害并眩晕1回合，自身获得\4最大生命护盾2回合。',
    ),
    # 1017 潘森 (3-5★ normal & captain)
    (
        re.compile(r'对当前(?:分)?路所有敌人造成(\S+?)物理\s+然后位移至最靠前的敌人[出处]\s+对其造成(\S+?)伤害和眩晕1回合\s+为自身添加攻击力的(\S+?)护盾。'),
        r'对本路全体敌人造成\1物理伤害，随后跃至最前排敌人面前造成\2物理伤害并眩晕1回合；自身获得\3攻击护盾2回合。',
    ),
    (
        re.compile(r'对当前(?:分)?路面前700范围内的敌人造成(\S+?)伤害\s+破甲(\S+?)\s+(\S+?)伤害\s+衰弱(\S+?)\s+(\S+?)物理伤害'),
        r'对前方700范围敌人先造成\1物理伤害并施加\2破甲2回合，再造成\3物理伤害并施加\4虚弱2回合，最后重击造成\5物理伤害。',
    ),
    # 1018 慎 (3-5★ normal & captain)
    (
        re.compile(r'提供自身攻击力(\S+?)的护盾和(\S+?)双抗\s+嘲讽2回合'),
        r'自身获得\1攻击护盾、\2双防与嘲讽，持续2回合。',
    ),
    (
        re.compile(r'传送至本(?:分)?路血量最少的友方单位（没有其他人就是自己）\s+为双方或者自己提供相当于自身最大生命值的(\S+?)的盾和(\S+?)力量\s+1次净化'),
        r'传送至本路当前生命最低的友军处（无其他友军则原地），为自身与目标提供\1自身最大生命护盾、\2力量2回合及1层净化。',
    ),
    # 1021 伊泽瑞尔 (4-5★ normal)
    (
        re.compile(r'再对当前目标造成(\S+?)(?:面板)?物理伤害\s+如果这次技能没有被闪避\s+为自身提供可叠加的(\S+?)伤害增幅。'),
        r'再对当前目标造成\1物理伤害，命中后叠加\2攻击增益。',
    ),
    # 1026 李青 (5★ normal & captain)
    (
        re.compile(r'恢复造成伤害的(\S+?)生命值\s+最后为自身施加生命上限(\S+?)的护盾。'),
        r'回复本次伤害\1的生命，并获得\2最大生命护盾2回合。',
    ),
    (
        re.compile(r'并眩晕1回合，将击退400(?:码|距离)；'),
        '并眩晕1回合、击退400；',
    ),
    # 1032 锤石 (4-6★ normal)
    (
        re.compile(r'造成(\S+?)(?:面板)?魔法伤害\s+允许所有在攻击范围内的友军对目标进行一次集火\s+并眩晕1回合。'),
        r'造成\1魔法伤害，眩晕1回合并号令射程内友军对其集火一次。',
    ),
    # 1053 格雷福斯 (5★ normal)
    (
        re.compile(r'为自身施加持续到战斗结束的(\S+?)双抗和攻击力\s+并对目标及附近小范围敌人造成(\S+?)(?:倍率的AOE|的范围)?物理伤害\s+为自身附加少量持续5回合的暴击'),
        r'本场永久提高自身\1攻击力与双防，对当前目标及周围敌人造成\2物理伤害，并提高自身暴击5回合。',
    ),
    # 1040 婕拉 (6★ normal & captain: 疗愈 is explained via tipNotes105)
    (
        re.compile(r'\s*疗愈，治疗本路所有友军100%植物攻击力，满血友军获得净化。'),
        '',
    ),
    # 1078 希维尔 (6★ captain internal A->B->A->B QA note)
    (
        re.compile(r'优先尚未命中的目标，只有两个目标时可A→B→A→B。主目标阵亡后停止后续主攻击，附近无其他目标时只停止该次弹射。'),
        '优先弹向未命中目标，仅剩2名敌人时可在二者间往返弹射。',
    ),
    # 1310 钢铁侠提莫 (5-6★ captain dangling comma)
    (
        re.compile(r'\s*召唤物等级与主人相同[，,。]?'),
        '',
    ),
)

# Legacy roster copy includes patch notes and repeats limits already stated
# in the same tooltip. Match the authored phrases so real conditions survive.
_LEGACY_EFFECT_COPY = (
    ('此技能不造成伤害。', ''),
    ('拉拽不额外造成伤害。', ''),
    ('炮台无技能，会移动并普通攻击', '炮台会移动并以普攻作战'),
    ('没有技能，会向前移动并普攻', '会向前移动并以普攻作战'),
    ('无技能，会移动和普攻', '会移动并以普攻作战'),
    ('回血每次释放只结算一次，不随命中人数重复。', '每次施放回复一次。'),
    ('不免疫控制，也不具备复活效果。', ''),
    ('并开始蓄力。本次行动不造成伤害；到下一次自身行动开始时', '并开始蓄力；到下一次自身行动开始时'),
    ('并在本击命中时消耗炸弹。被本技能消耗的炸弹，不再产生原本96%的范围爆炸。', '并在命中时直接消耗该炸弹。'),
    ('只按自身行动判断一次，敌人数量不加速，获得的成长不被大招消耗。', ''),
)

_SHARED_CLEANUPS = (
    (re.compile(r'(^|\n)(?:普通技能|队长技能|队长技|长技能)[：:]\s*(?:远程[，,]?|近战[，,]?)?'), r'\1'),
    (re.compile(r'\s*释放距离[：:]\s*\d+[。；]?'), ''),
    (re.compile(r'\s*(?:本|同)(?:分)?路内不受(?:施法)?距离限制[。；]?'), ''),
    (re.compile(r'面板属性'), '属性'),
    (re.compile(r'战斗面板'), '属性'),
    (re.compile(r'即时战斗面板'), '属性'),
    (re.compile(r'即时面板'), '属性'),
    (re.compile(r'对应面板'), '属性'),
    (re.compile(r'攻击面板'), '攻击力'),
    (re.compile(r'双抗面板'), '双防'),
    (re.compile(r'面板((?:物理|魔法|真实)伤害)'), r'\1'),
    (re.compile(r'物理、(\S+?)物理、(\S+?)真实、(\S+?)真实面板伤害'), r'物理、\1物理、\2真实、\3真实伤害'),
    (re.compile(r'毒dot持续伤害'), '中毒'),
    (re.compile(r'所有正面buff'), '全部增益'),
    (re.compile(r'正面buff'), '增益'),
    (re.compile(r'带有1级「美味粽子」'), '带有美味粽子'),
    (re.compile(r'(?:本|当前)分路内的'), '本路'),
    (re.compile(r'(?:本|当前)分路'), '本路'),
    (re.compile(r'血量百分比'), '生命比例'),
    # Redundant generic DoT rules already shown in yellow popup glossary (keep custom % like Karma's 29.9%)
    (re.compile(r'持续伤害无视物防和魔防。中毒期间受到伤害提高20%。'), ''),
    (re.compile(r'持续伤害无视物防和魔防。灼伤期间受到治疗降低40%。'), ''),
    (re.compile(r'[；。]流血对护盾造成3倍伤害，持续伤害无视物防和魔防。'), '。'),
    (re.compile(r'持续伤害无视物防和魔防。'), ''),
    (re.compile(r'[ \t]*\n[ \t]*'), '\n'),
    (re.compile(r'(?<=[\u4e00-\u9fff。；，])[ \t]+(?=[\u4e00-\u9fff\d{])'), ''),
    (re.compile(r'。{2,}'), '。'),
    (re.compile(r'[，；]\s*。'), '。'),
)

# Round 2+ decimal percentages in rendered `info` (e.g. 149.52269526% -> 149.5%)
# while leaving 1-decimal strings like 84.0% untouched for legacy exact-string tests,
# and round fractional flat stat points (e.g. 7976.84点 -> 7977点, 3478.83闪避 -> 3479闪避).
_MULTI_DECIMAL_PCT = re.compile(r'(\d+\.\d{2,})%')
_FRAC_FLAT_STAT = re.compile(r'(\d+\.\d+)(?=\s*(?:点|闪避|精准|暴击|韧性))')


def _round_pct(match):
    val = round(float(match.group(1)), 1)
    return f'{int(val)}%' if val.is_integer() else f'{val:.1f}%'


def polish_skill_text_106(text, *, is_template=False):
    if not isinstance(text, str) or not text:
        return text
    for pattern, repl in _TARGETED_REWRITES:
        text = pattern.sub(repl, text)
    for old, new in _LEGACY_EFFECT_COPY:
        text = text.replace(old, new)
    for pattern, repl in _SHARED_CLEANUPS:
        text = pattern.sub(repl, text)
    if not is_template:
        text = _MULTI_DECIMAL_PCT.sub(_round_pct, text)
        text = _FRAC_FLAT_STAT.sub(lambda m: str(round(float(m.group(1)))), text)
    lines = [line.strip() for line in text.split('\n') if line.strip()]
    return '\n'.join(lines)


def apply_hero_copy_unification_106(cfg):
    skills = cfg.get('skill', {})
    for row in skills.values():
        if isinstance(row.get('info'), str):
            row['info'] = polish_skill_text_106(row['info'], is_template=False)
        if isinstance(row.get('rankInfoTemplate'), str) and row['rankInfoTemplate']:
            row['rankInfoTemplate'] = polish_skill_text_106(row['rankInfoTemplate'], is_template=True)
