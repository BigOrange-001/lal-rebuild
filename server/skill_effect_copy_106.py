"""Bind audited player-facing copy to finalized actions."""

import re

from attack_range_105 import MIN_ATTACK_RANGE
from hero_iteration_103 import _render_base_info


def _ids(prefix, stars):
    return (f'{prefix}_{star}' for star in stars)


def _copies():
    groups = {}

    def add(ids, *replacements):
        for sid in ids:
            groups.setdefault(sid, []).extend(replacements)

    add(_ids('S_621128', (5, 6)), ('本路600范围内', '本路{cast_range}范围内'),
        ('800点暴击', '{flat:1:2}点暴击'))
    add(_ids('S_631090', (4, 5)),
        ('120%双抗3回合', '{rank:1:1}双抗3回合'),
        ('反击3回合', '反击3回合，反击使攻击者受到{rank:3:1}攻击力的灼伤'),
        ('120%魔法伤害', '{rank:4:1}攻击力魔法伤害'),
        (r'[0-9.]+%衰弱', '{rank:5:3}衰弱'), ('周围300范围', '周围{effect_radius}范围'))
    # Silence first locks the group within the policy's 300 radius. The
    # damage action's larger radius does not admit targets outside that group.
    add(('S_631079_5',), ('最多3名敌人', '最多{target_cap}名敌人'),
        (r'[0-9.]+%魔法伤害5次，每段按实际伤害的[0-9.]+%治疗自身',
         '{rank:2:2}攻击力魔法伤害5次，按实际伤害的{rank:2:8}治疗自身'),
        ('五轮在一次释放内完成，阵亡目标跳过，不补选。', ''))
    add(_ids('S_621081', (3, 4, 5)), ('附近200范围', '附近{effect_radius}范围'), ('最多3名敌人', '最多{target_cap}名敌人'))
    add(('S_631082_5',), ('附近300范围', '附近{effect_radius}范围'), ('最多3名敌人', '最多{target_cap}名敌人'),
        (r'[0-9.]+%魔法伤害', '{rank:0:2}攻击力魔法伤害'),
        (r'[0-9.]+%衰弱', '{rank:1:3}衰弱'))
    add(_ids('S_631083', (3, 4, 5)), ('附近250范围', '附近{effect_radius}范围'), ('最多3名敌人', '最多{target_cap}名敌人'),
        ('800点精准', '{flat:0:2}点精准'),
        (r'[0-9.]+%魔法伤害', '{rank:2:2}攻击力魔法伤害'),
        (r'[0-9.]+%物理伤害', '{rank:3:1}攻击力物理伤害'))
    add(('S_621095_5',), ('附近250范围', '附近{effect_radius}范围'), ('最多3名敌人', '最多{target_cap}名敌人'),
        ('两次爆炸在一次释放内完成，锁定同一批目标，不补选阵亡者。', ''))
    add(_ids('S_631109', (4, 5)), ('^对本路', '自身获得{flat:0:2}点精准2回合。对本路'),
        ('当前目标及其附近300范围内最多3名敌人', '当前目标及距其最近的敌人，最多{target_cap}名'),
        (r'[0-9.]+%破甲', '{rank:1:3}破甲'),
        (r'[0-9.]+%和[0-9.]+%魔法伤害', '{rank:2:1}和{rank:4:1}攻击力魔法伤害'),
        (r'实际伤害的[0-9.]+%', '实际伤害的{rank:3:1}'),
        ('800点闪避', '{flat:6:2}点闪避'))
    add(_ids('S_631127', (5, 6)), ('附近250范围', '附近{effect_radius}范围'), ('最多3名敌人', '最多{target_cap}名敌人'),
        (r'[0-9.]+%魔法伤害2次', '{rank:1:3}攻击力魔法伤害2次'),
        (r'[0-9.]+点?闪避', '{flat:4:2}点闪避'))
    add(('S_631130_5',), ('本路600范围内', '本路{cast_range}范围内'),
        ('800点精准', '{flat:0:2}点精准'),
        (r'[0-9.]+%物理、[0-9.]+%物理、[0-9.]+%真实、[0-9.]+%真实伤害',
         '{rank:2:1}、{rank:3:1}攻击力物理伤害和{rank:4:1}、{rank:5:1}攻击力真实伤害'),
        ('四段在一次释放内完成。', ''))
    add(_ids('S_984100211', (2, 3, 4, 5)), ('精准大幅提升2回合',
        '精准提高相当于（基础精准＋{flat:0:3}点）的{rank:0:1}，持续2回合'),
        (r'[0-9.]+%魔法伤害', '{rank:1:1}攻击力魔法伤害'))
    add(('S_9001_1',), ('造成真实伤害，并按造成的伤害恢复生命',
        '造成{rank:0:1}攻击力真实伤害，并回复相当于伤害{rank:0:3}的生命'))
    add(('S_9140_6',), ('短暂提升命中与闪避', '提高其相当于自身基础精准与闪避{rank:1:1}的对应属性，持续1回合'),
        ('造成真实伤害并附加中毒', '先造成{rank:3:1}攻击力真实伤害，再造成{rank:4:1}攻击力真实伤害并施加中毒'))

    add(_ids('S_631019', (4, 5)), ('大量精准', '{flat:0:2}点精准'))
    add(_ids('S_631021', (4, 5)), ('施加精准1回合', '提高{flat:1:2}点精准，持续1回合'))
    add(('S_631028_5',), ('力量和精准', '力量和{flat:2:2}点精准'))
    add(_ids('S_631060', (4, 5)), ('为自身施加大量精准', '为自身提高{flat:0:2}点精准'),
        ('本路自身前方900范围内距离自己最近的最多4名敌人', '本路距自身最近的最多4名敌人'),
        ('大量精准和韧性', '{flat:2:2}点精准和{flat:3:2}点韧性，持续2回合'))
    add(_ids('S_631094', (4, 5)), ('600点闪避', '{flat:4:2}点闪避'))
    add(('S_631096_5',), ('800点精准', '{flat:1:2}点精准'))
    add(('S_621099_5',), ('480点暴击', '{flat:0:2}点暴击'))
    add(('S_631099_5',), ('800点精准', '{flat:1:2}点精准'))
    add(('S_631135_5',), ('800点精准', '{flat:1:2}点精准'))
    add(('S_631136_5',), ('800点精准', '{flat:0:2}点精准'))
    add(('S_621142_5',), ('720点精准', '{flat:0:2}点精准'))
    add(('S_984112311_5',), ('800点闪避', '{flat:5:2}点闪避'))
    add(('S_984112611_5',), ('800点精准', '{flat:0:2}点精准'))

    add(('S_9000_1', 'S_8193316589355160_5', 'S_8264929707065721_5', 'S_8711216124046938_5',
         'S_87234066262333974_5', 'S_87137924764860447_5', 'S_1049000_4'),
        ('释放闪电弹射攻击2个目标', '释放闪电弹射攻击最多2个目标，各造成{rank:0:1}攻击力魔法伤害'))
    add(('S_201001_2',), ('沉默一名敌人并造成物理伤害', '对一名敌人造成{rank:1:1}攻击力物理伤害并沉默{flat:1:3}回合'))
    add(('S_301001_2',), ('造成真实伤害', '造成{rank:0:1}攻击力真实伤害'))
    add(('S_621023_5',), ('两段物理伤害', '两段物理伤害，倍率依次为{rank:0:1}和{rank:1:1}攻击力'))
    add(('S_631023_5',), ('对首个目标造成物理伤害，随后在同一路最多弹射2次',
        '攻击当前目标，随后在本路最多弹射2次，每次造成{rank:1:1}攻击力物理伤害'))
    add(('S_8140192756845514_5', 'S_8756215481696912_5', 'S_87229218954656841_5',
         'S_87264407561283722_6', 'S_87163530724916656_4', 'S_87130664757231070_1',
         'S_87170046743924077_2', 'S_8770481227580921_3', 'S_1049002_4'),
        ('造成物理伤害并沉默1回合，同时为自身施加护盾',
         '造成{rank:1:1}攻击力物理伤害并沉默1回合，自身获得{rank:2:1}×（攻击力＋10%最大生命）的护盾，持续{flat:2:2}回合'))
    add(('S_8208935632590473_5', 'S_87154868902957002_5', 'S_87110448055033706_5', 'S_1049003_4'),
        ('造成大量物理伤害', '造成{rank:0:1}攻击力物理伤害'))
    add(('S_857409198208491_5', 'S_87244738830268355_5', 'S_87279232893223902_6', 'S_1049004_4',
         'S_8261599924272710_5', 'S_87201688933814088_5', 'S_8733583150330685_6', 'S_1049005_4'),
        ('造成魔法伤害', '造成{rank:0:1}攻击力魔法伤害'))
    return groups


_EDITS = _copies()
_SHACO_CAPTAIN = frozenset(_ids('S_631128', (5, 6)))
_STEEL_NORMAL = frozenset(_ids('S_201310', (5, 6)))
_STEEL_PASSIVE = frozenset(_ids('S_401310', (5, 6)))
_POLICY_RADIUS_INDEX = dict.fromkeys(_ids('S_631090', (4, 5)), 4) | dict.fromkeys(_ids('S_631127', (5, 6)), 1)


def _replace_body(text, body):
    _, boundary, extra = text.partition('\n')
    return body + boundary + extra


def _effect_radius(row, sid, scale):
    index = _POLICY_RADIUS_INDEX.get(sid)
    if index is None:
        action = next(a for a in row['skill'] if a[0] == 'locked_sequence_area')
        radius = action[4 + int(action[1])]
    else:
        radius = row['actionTargetPolicyArgs'][index]['radius']
    return int(radius * scale + .5)


def _target_cap(row, sid):
    caps = row.get('actionTargetMaxTargets') or []
    if sid in ('S_631109_4', 'S_631109_5'):
        return min(caps[i] for i in (1, 2, 4))
    for i, action in enumerate(row['skill']):
        if action[0] in ('locked_sequence_area', 'locked_combo_group'):
            cap = action[5 + int(action[1])] if action[0] == 'locked_sequence_area' else action[1]
            configured = caps[i] if i < len(caps) else None
            return min(cap, configured) if configured is not None and configured > 0 else cap
    raise ValueError(f'Missing area action for {sid}')


def _body(row, sid, text, min_space, area_scale):
    actions = row['skill']
    if sid in _SHACO_CAPTAIN:
        ratio = actions[0][1] * row.get('captainSummonMultiplier', 1)
        reach = max(row['manualSummonPolicy']['attackRange'], MIN_ATTACK_RANGE, min_space)
        clone = '，可施放欺诈突袭' if sid.endswith('_6') else '，向前移动并普攻'
        return _replace_body(text, (
            f'在本路召唤分身，其攻击力、最大生命和双防为自身的{round(ratio * 100, 2):g}%，'
            f'普攻范围{reach}{clone}，存在{{flat:0:3}}次分身行动。'
            '随后自身后退{flat:1:1}，获得{rank:2:1}力量和{flat:3:2}点闪避，持续{flat:3:3}回合。'
        ))
    if sid in _STEEL_NORMAL:
        # An equipment effect can change the third hit without changing the others.
        steps = {i: step for i, key, step in row.get('skillUp', []) if key == 1}
        ratios = {(actions[i][1], steps.get(i, 0)) for i in range(3)}
        damage = ('每段{rank:0:1}攻击力' if len(ratios) == 1 else
                  '依次为{rank:0:1}、{rank:1:1}、{rank:2:1}攻击力')
        return _replace_body(text, (
            '对本路全体敌人造成三段物理伤害，' + damage + '。'
            '自身获得{flat:3:2}点暴击，持续{flat:3:3}回合。'
        ))
    if sid in _STEEL_PASSIVE:
        return _replace_body(text, '自身回合开始时，若带有负面状态且技能已就绪，获得1层净化。')

    # Equipment and bond rows can append separate benefits below the skill.
    body, boundary, extra = text.partition('\n')
    for old, new in _EDITS.get(sid, ()):
        if '{cast_range}' in new:
            new = new.replace('{cast_range}', str(abs(row['pl'][2])))
        if '{effect_radius}' in new:
            new = new.replace('{effect_radius}', str(_effect_radius(row, sid, area_scale)))
        if '{target_cap}' in new:
            new = new.replace('{target_cap}', str(_target_cap(row, sid)))
        body = re.sub(old, lambda _: new, body, count=1)
    return body + boundary + extra


def apply_skill_effect_copy_106(cfg):
    skills = cfg.get('skill', {})
    simple = cfg.get('system_simple', {})
    battle = simple.get('battle', ())
    area_scale = simple.get('skill_effect_radius_scale', 1)
    min_space = battle[2] if len(battle) > 2 else MIN_ATTACK_RANGE
    affected = _EDITS.keys() | _SHACO_CAPTAIN | _STEEL_NORMAL | _STEEL_PASSIVE
    for sid, row in skills.items():
        source_id = row.get('equipment_source_skill_104') or sid
        if source_id not in affected:
            continue
        if source_id != sid:
            source = skills.get(source_id, {})
            source_kinds = tuple(a[0] for a in source.get('skill', ()))
            kinds = tuple(a[0] for a in row.get('skill', ()))
            if not source_kinds or kinds[:len(source_kinds)] != source_kinds:
                continue
        text = row.get('rankInfoTemplate') or row.get('info', '')
        updated = _body(row, source_id, text, min_space, area_scale)
        if updated != text:
            row['rankInfoTemplate'] = row['info'] = updated
            _render_base_info(row)
