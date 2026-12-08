"""Built-in six-star Corporate Mundo, his placeholder art, and native skills."""

import copy
import hashlib
import json
from pathlib import Path

from skin_acquisition_104 import register_orange_skin


AID = 'A_1808_6'
PANEL_SOURCE = 'A_1112_6'
BASE_STATS = (31500, 1520, 1180, 1180)  # HP, attack, physical and magic defense.
MEDIA = Path(__file__).resolve().parents[1] / 'config/reconstruction/corporate-mundo-media'
NORMAL = 'S_98618080_6'
CAPTAIN = 'S_98618081_6'
PASSIVE = 'S_98618083_6'
SKILLS = (NORMAL, CAPTAIN, PASSIVE)
TIP_TERMS = {'心之钢': 0xFF7A59, '彻底上市': 0xFFD86B}


def _render_slam_info(template, values):
    return (
        template
        .replace('{rank:0:4}', f'{values[0]:.0%}')
        .replace('{rank:0:7}', f'{values[3]:.0%}')
        .replace('{rank:0:8}', f'{100 * values[4]:g}%')
    )


def register_skills(cfg):
    slam_values = [0.08, 0.20, 5, 1.20, 0.168, 0.05, 0.40, 600, 300, 0.75]
    slam_desc = (
        '回复自身{rank:0:4}最大生命；本路每有1名存活敌人，回复量提高20%（最多计5名）。\n'
        '优先贴近重击攻击范围内可触发心之钢的敌方英雄（否则为本路最前排敌人），'
        '造成{rank:0:7}攻击力＋{rank:0:8}自身最大生命的物理伤害（生命部分不暴击）；'
        '自身每损失10%生命，伤害提高5%（最高40%）。\n'
        '进入彻底上市后将目标打飞600码，沿途及落点300码内其他本路敌人受到75%物理溅射伤害。'
    )
    ult_values = [0.50, 0.16, 0.10, 3, 0.12, 0.25, 5, 0.10, 350, 0.112, 0.084]
    ult_desc = (
        '获得相当于当前已损生命50%的临时生命上限（等额增加当前生命），并立即回复16%已损生命＋10%最大生命。\n'
        '随后3回合，每回合开始回复12%最大生命；本路每有1名存活敌人，上述回复提高25%（最多计5名）。\n'
        '持续期间体型额外放大0.10倍，每回合开始对350码内敌人造成11.2%最大生命魔法伤害，普攻附带8.4%最大生命物理伤害（均不暴击）。'
    )
    passive_values = [1.12, 0.04, 1.55, 0.07, 0.098, 4, 0.112, 0.05, 2, 0.10]
    passive_desc = (
        '开战体型1.12倍，永久免疫击退与强制位移；优先攻击射程内可触发心之钢的敌人。\n'
        '7%最大生命转为攻击力，彻底上市后提至9.8%。\n'
        '普攻或小技能命中敌方英雄触发心之钢（同目标每2回合1次），造成11.2%最大生命物理伤害（不暴击）并叠1层。\n'
        '免疫眩晕、沉默、定身与变形；彻底上市前免控扣除10%当前生命（保留至少1点，无视护盾）。'
    )

    rows = (
        (NORMAL, '给我滚出去！', 'slam', 0, 1, slam_values, slam_desc,
         [[0, 4, 0.08 / 9], [0, 7, 1.20 / 9], [0, 8, slam_values[4] / 9]]),
        (CAPTAIN, '老子根本死不掉！', 'ult', 1, 3, ult_values, ult_desc, None),
        (PASSIVE, '想去哪就去哪！', 'passive', 0, 0, passive_values, passive_desc, None),
    )
    for sid, name, kind, warmup, cooldown, values, desc, growth in rows:
        if sid in cfg['skill']:
            raise ValueError('Duplicate Corporate Mundo skill ' + sid)
        info = _render_slam_info(desc, values) if sid == NORMAL else desc
        cfg['skill'][sid] = dict(
            id=sid, name=name, res='S_9004_6', info=info, rankInfoTemplate=desc,
            pl=[warmup, cooldown, 3001, 0, 0, 1],
            skill=[['manual_ability', 'corporate_mundo_' + kind, 1, '', *values]],
            skillUp=growth, calibration_104=True,
            actionTargetPolicies=['ally_self'], actionTargetMaxTargets=[1],
        )

    steel_note = ['心之钢', '每层永久加5%初始最大生命并等额回血，体型+0.04（上限1.55倍），可无限叠加。']
    listed_note = ['彻底上市', '心之钢满4层解锁，血转攻提至9.8%，直接免疫控制，小技能将目标打飞并溅射。']
    cfg['skill'][PASSIVE]['tipNotes105'] = [steel_note, listed_note]
    cfg['skill'][NORMAL]['tipNotes105'] = [steel_note, listed_note]


def apply_corporate_mundo(document):
    cfg = document['cfg']
    if 'corporate_mundo' in cfg:
        return
    if AID in cfg['avatar']:
        raise ValueError('Duplicate Corporate Mundo hero ' + AID)
    register_skills(cfg)

    template = cfg['avatar'][PANEL_SOURCE]
    traits = list(template['tl'])
    traits[0:5] = [3, 1, 1, 45, 99]
    traits[8] = []
    traits[9] = 1 + max(row['tl'][9] for aid, row in cfg['avatar'].items() if aid.startswith('A_1'))
    panel = [value for stat in BASE_STATS for value in (stat, round(stat / 24.5, 9))]
    panel.extend([245, 350, NORMAL, CAPTAIN, 'E_008', PASSIVE])

    hero = dict(
        id=AID, name='律政大亨蒙多', res='MOD_CORPORATE_MUNDO_6', role='坦克',
        info='重装血坦。靠心之钢无限成长体型与生命上限，以高额自回和贴脸重击统治单路。',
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
    cfg['corporate_mundo'] = {'id': AID, 'panelSource': PANEL_SOURCE, 'skills': list(SKILLS), 'media': media}


def builtin_asset(cfg, content_digest, path):
    media = cfg.get('corporate_mundo', {}).get('media', {})
    if content_digest != media.get('digest'):
        return None
    entry = next((row for row in media['assets'] if row['path'] == path), None)
    if entry is None:
        raise ValueError('Unknown Corporate Mundo asset')
    data = (MEDIA / entry['path']).read_bytes()
    if hashlib.sha256(data).hexdigest() != entry['sha256']:
        raise ValueError('Corporate Mundo asset checksum mismatch')
    return data, 'image/png'
