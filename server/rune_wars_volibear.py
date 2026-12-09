"""Built-in six-star Rune Wars Volibear (A_1809_6), his art, and native skills."""

import copy
import hashlib
import json
from pathlib import Path

from skin_acquisition_104 import register_orange_skin


FAMILY = 'A_1809'
AID = FAMILY + '_6'
PANEL_SOURCE = 'A_1112_6'
BASE_STATS = (27200, 1880, 1800, 1800)  # HP, attack, physical and magic defense.
MEDIA = Path(__file__).resolve().parents[1] / 'config/reconstruction/rune-wars-volibear-media'
NORMAL = 'S_98618090_6'
CAPTAIN = 'S_98618091_6'
PASSIVE = 'S_98618093_6'
SKILLS = (NORMAL, CAPTAIN, PASSIVE)
TIP_TERMS = {'雷涌': 0x60D5FF, '创伤': 0xFF7A59, '禁盾': 0xFFD86B}


def _render_slam_info(template, values):
    return (
        template
        .replace('{rank:0:4}', f'{values[0]:.0%}')
        .replace('{rank:0:10}', f'{values[6]:.0%}')
        .replace('{rank:0:11}', f'{values[7]:.0%}')
        .replace('{rank:0:12}', f'{values[8]:.0%}')
    )


def register_skills(cfg):
    slam_values = [1.00, 0.10, 0.60, 200, 450, 3, 1.20, 0.40, 0.12]
    slam_desc = (
        '突进扑咬本路最前排敌人，造成{rank:0:4}攻击力物理伤害并施加创伤3回合；'
        '每追击100码伤害提高10%（最高60%），追击达200码眩晕1回合，达450码眩晕2回合。\n'
        '命中已带创伤的目标时，额外造成{rank:0:10}攻击力＋{rank:0:11}双抗之和＋{rank:0:12}目标最大生命物理伤害（双抗与生命部分不暴击）并刷新创伤。\n'
        '同时触发闪电链并叠加1层雷涌。'
    )
    ult_values = [3, 1.00, 0.25, 1.30, 400, 1.80, 1.40, 500, 2, 2]
    ult_desc = (
        '获得不可驱散的100%双抗、25%直接伤害减免并放大至1.30倍，持续3回合。\n'
        '不可阻挡持续2回合，无法驱散，免疫虚弱、眩晕、沉默、定身、击退、拉拽。\n'
        '跃砸本路最前排敌人，对周围400码内敌人造成180%攻击力＋140%双抗之和魔法伤害（双抗部分不暴击）并全部击退500码；对本路所有敌人施加不可驱散的禁盾2回合。\n'
        '本回合攻击距离无限，且3回合内每次普攻命中均触发当前层数的闪电链。'
    )
    passive_values = [1.08, 1.60, 2, 0.50, 0.45, 4, 1, 300, 1, 150, 0.40, 0.40, 2.50]
    passive_desc = (
        '开战及每次施放主动技能，获得160%自身双抗之和的护盾2回合；持盾期间双抗提高50%。\n'
        '45%自身双抗之和转化为攻击力。\n'
        '每次施放普通技能叠1层雷涌（上限4层），强化所有闪电链；'
        '闪电链造成40%攻击力＋40%双抗之和魔法伤害（双抗部分不暴击），对护盾造成250%伤害。'
    )

    rows = (
        (NORMAL, '雷霆扑咬', 'S_9002_6', 'slam', 0, 1, slam_values, slam_desc,
         [[0, 4, 1.00 / 9], [0, 10, 1.20 / 9], [0, 11, 0.40 / 9], [0, 12, 0.12 / 9]]),
        (CAPTAIN, '天声震落', 'S_9003_6', 'ult', 1, 4, ult_values, ult_desc, None),
        (PASSIVE, '符文狂雷', 'S_9004_6', 'passive', 0, 0, passive_values, passive_desc, None),
    )
    for sid, name, icon, kind, warmup, cooldown, values, desc, growth in rows:
        if sid in cfg['skill']:
            raise ValueError('Rune Wars Volibear skill identity is already in use: ' + sid)
        info = _render_slam_info(desc, values) if sid == NORMAL else desc
        cfg['skill'][sid] = dict(
            id=sid, name=name, res=icon, info=info, rankInfoTemplate=desc,
            pl=[warmup, cooldown, 3001, 0, 0, 1],
            skill=[['manual_ability', 'rune_wars_volibear_' + kind, 1, '', *values]],
            skillUp=growth, calibration_104=True,
            actionTargetPolicies=['ally_self'], actionTargetMaxTargets=[1],
        )

    surge_note = ['雷涌', '初始向目标300码内弹射1名其他敌人，每层加1名目标与150码范围，满4层电击本路所有敌人。']
    wound_note = ['创伤', '持续3回合，再次受到雷霆扑咬时触发高额额外物理爆发并刷新持续时间。']
    noshield_note = ['禁盾', '不可驱散，持续期间目标无法获得护盾。']
    cfg['skill'][NORMAL]['tipNotes105'] = [wound_note, surge_note]
    cfg['skill'][CAPTAIN]['tipNotes105'] = [noshield_note]
    cfg['skill'][PASSIVE]['tipNotes105'] = [surge_note]


def apply_rune_wars_volibear(document):
    cfg = document['cfg']
    if 'rune_wars_volibear' in cfg:
        return
    if AID in cfg['avatar']:
        raise ValueError('Rune Wars Volibear hero identity is already in use: ' + AID)
    register_skills(cfg)

    template = cfg['avatar'][PANEL_SOURCE]
    traits = list(template['tl'])
    traits[0:5] = [3, 1, 1, 45, 99]
    traits[8] = []
    traits[9] = 1 + max(row['tl'][9] for aid, row in cfg['avatar'].items() if aid.startswith('A_1'))
    panel = [value for stat in BASE_STATS for value in (stat, round(stat / 24.5, 9))]
    panel.extend([265, 350, NORMAL, CAPTAIN, template['pl'][12], PASSIVE])

    hero = dict(
        id=AID, name='符文战熊沃利贝尔', res='MOD_RUNE_WARS_VOLIBEAR_6', role='坦克',
        info='前排雷霆重装坦克。高双抗配合符文护盾稳固战线，追击撕咬与闪电链强力破盾禁盾。',
        tl=traits, pl=panel, skillup=600, love=600, skill_diff=0,
        stat_profile=template['stat_profile'], ranged_skill=False,
        modUnitType='hero', voiceDisabled104=True,
        tipTerms105=dict(TIP_TERMS),
    )
    cfg['avatar'][AID] = hero
    register_orange_skin(cfg, hero)

    media = json.loads((MEDIA / 'manifest.json').read_text(encoding='utf-8'))
    cfg['builtin_assets_104']['assets'].extend(copy.deepcopy(media['assets']))
    cfg.setdefault('mod_runtime', {}).setdefault('assets', []).extend(copy.deepcopy(media['assets']))
    cfg['rune_wars_volibear'] = {'id': AID, 'panelSource': PANEL_SOURCE, 'skills': list(SKILLS), 'media': media}


def builtin_asset(cfg, content_digest, path):
    media = cfg.get('rune_wars_volibear', {}).get('media', {})
    if content_digest != media.get('digest'):
        return None
    entry = next((row for row in media['assets'] if row['path'] == path), None)
    if entry is None:
        raise ValueError('Unknown Rune Wars Volibear asset')
    data = (MEDIA / entry['path']).read_bytes()
    if hashlib.sha256(data).hexdigest() != entry['sha256']:
        raise ValueError('Rune Wars Volibear asset checksum mismatch')
    return data, 'image/png'
