"""Champion Rakan's panel, skill rows and built-in media."""

import copy
import hashlib
import json
from pathlib import Path

from skin_acquisition_104 import register_orange_skin

AID = 'A_1810_6'
NORMAL = 'S_98618100_6'
CAPTAIN = 'S_98618101_6'
PASSIVE = 'S_98618103_6'
SKILLS = (NORMAL, CAPTAIN, PASSIVE)
MEDIA = Path(__file__).resolve().parents[1] / 'config/reconstruction/champion-rakan-media'

TIP_TERMS = {'羽裳护盾': 0xFFE082, '轻舞援护': 0x9CFFB8, '魅惑': 0xFF88C2}


def apply_champion_rakan(document):
    cfg = document['cfg']
    if 'champion_rakan' in cfg:
        return
    if AID in cfg['avatar'] or set(SKILLS) & cfg['skill'].keys():
        raise ValueError('Champion Rakan identities are already in use')

    source = cfg['avatar']['A_1805_6']
    traits = list(source['tl'])
    traits[:5] = [3, 2, 1, 50, 99]
    traits[8] = []
    traits[9] = max(row['tl'][9] for aid, row in cfg['avatar'].items() if aid.startswith('A_1')) + 1
    panel = [value for start, end in ((20500, 69865), (1950, 6646), (1100, 3749), (1150, 3919))
             for value in (start, (end - start) / 59)]
    panel.extend([320, 420, NORMAL, CAPTAIN, source['pl'][12], PASSIVE])
    hero = dict(
        id=AID, name='冠军-洛', res='MOD_CHAMPION_RAKAN_6', role='功能型',
        info='中近距离功能型英雄，聚敌开团、滑步回援，以羽裳守护队友。', tl=traits, pl=panel,
        skillup=source['skillup'], love=source['love'], stat_profile=copy.deepcopy(source['stat_profile']),
        modUnitType='hero', ranged_skill=False, voiceDisabled104=True, tipTerms105=dict(TIP_TERMS),
    )
    cfg['avatar'][AID] = hero
    register_orange_skin(cfg, hero)

    def skill(sid, name, icon, warmup, cooldown, info, action, *, growth=(), notes=()):
        base_info = info
        for i in growth:
            base_info = base_info.replace(f'{{rank:0:{i}}}', f'{action[i]:.0%}')
        cfg['skill'][sid] = dict(
            id=sid, name=name, res=icon, pl=[warmup, cooldown, 3001, 0, 0, 1],
            info=base_info, rankInfoTemplate=info, skill=[action],
            skillUp=[[0, i, action[i] / 9] for i in growth] or None,
            actionTargetPolicies=['ally_self'], actionTargetMaxTargets=[1], calibration_104=True,
        )
        if notes:
            cfg['skill'][sid]['tipNotes105'] = [list(note) for note in notes]

    skill(
        NORMAL, '盛大登场', 'S_9002_6', 0, 2,
        '突进至本路敌阵前，拖拽最后方敌方英雄（优先远程），聚拢交汇点400范围内的敌人。'
        '对范围内敌人造成{rank:0:4}攻击魔伤、眩晕1回合与35%虚弱2回合，主目标再获1层诅咒。'
        '滑回本路最低血比友军身旁，为自身及周围420范围友军回复{rank:0:9}自身最大生命＋{rank:0:10}攻击，'
        '并为该友军提供{rank:0:11}自身最大生命＋{rank:0:12}攻击护盾2回合。',
        ['manual_ability', 'champion_rakan_entrance', 1, '', 1.4, 400, 1, .35, 2, .10, .85, .12, .60, 420, 1],
        growth=(4, 9, 10, 11, 12),
    )
    skill(
        CAPTAIN, '惊鸿过隙', 'S_9003_6', 1, 3,
        '本路有其他友军时跨路突进至全场战力最高敌方英雄所在路，否则在本路锁敌。'
        '最多拉近该路敌人700，拖拽主目标与最后方远程至阵前。该路敌人各受180%攻击＋10%自身最大生命魔伤与魅惑，'
        '射程≥500的敌人另受2回合沉默。滑回该路最低血比友方英雄身旁，为该路全体友军提供1层净化、'
        '14%自身最大生命＋120%攻击治疗、22%自身最大生命＋110%攻击护盾与15%闪避2回合。',
        ['manual_ability', 'champion_rakan_quickness', 1, '', 700, 1.8, .10, 2, .25, 2, 1, .14, 1.20, .22, 1.10, 15, 2],
        notes=(('魅惑', '1回合无法行动，受到的伤害提高25%、双防降低25%，持续2回合。可被净化抵消。'),),
    )
    skill(
        PASSIVE, '异色羽裳', 'S_9004_6', 0, 0,
        '开战及主动位移、换路或施放主动技能后获得羽裳护盾。'
        '自由行动时，闪避率提高25个百分点，受到的直接伤害降低25%。'
        '每回合限1次，其他友方英雄生命降至55%以下或受控时，自由行动下发动轻舞援护，'
        '飞至其身旁并为双方各提供1层净化。',
        ['manual_ability', 'champion_rakan_plumage', 1, '', .16, 1, 2, 25, .25, .55, 1, .15, .90],
        notes=(
            ('羽裳护盾', '护盾量为16%自身最大生命＋100%攻击。洛施加的护盾独立叠加，各持续2回合，先获得的先抵伤。'),
            ('轻舞援护', '优先本路。本路有其他友军时可跨路，为友军提供15%自身最大生命＋90%攻击护盾，自身再获得1层羽裳护盾。'),
        ),
    )

    media = json.loads((MEDIA / 'manifest.json').read_text(encoding='utf-8'))
    cfg['builtin_assets_104']['assets'].extend(copy.deepcopy(media['assets']))
    cfg['mod_runtime']['assets'].extend(copy.deepcopy(media['assets']))
    cfg['champion_rakan'] = {'id': AID, 'skills': list(SKILLS), 'media': media}


def builtin_asset(cfg, digest, path):
    media = cfg.get('champion_rakan', {}).get('media', {})
    if digest != media.get('digest'):
        return None
    entry = next((row for row in media['assets'] if row['path'] == path), None)
    if entry is None:
        raise ValueError('Unknown Champion Rakan asset')
    data = (MEDIA / entry['path']).read_bytes()
    if hashlib.sha256(data).hexdigest() != entry['sha256']:
        raise ValueError('Champion Rakan asset checksum mismatch')
    return data, 'image/png'
