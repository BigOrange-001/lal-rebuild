"""Built-in Champion Rakan draft and its client media."""

import copy
import hashlib
import json
from pathlib import Path

from panel_balance_106 import PANELS


AID = 'A_1810_6'
NORMAL = 'S_98618100_6'
CAPTAIN = 'S_98618101_6'
PASSIVE = 'S_98618103_6'
SKILLS = (NORMAL, CAPTAIN, PASSIVE)
MEDIA = Path(__file__).resolve().parents[1] / 'config/reconstruction/champion-rakan-media'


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
    panel = [value for stat in PANELS['support'] for value in (stat, round(stat / 24.5, 9))]
    panel.extend([245, 525, NORMAL, CAPTAIN, source['pl'][12], PASSIVE])
    cfg['avatar'][AID] = dict(
        id=AID, name='冠军-洛', res='MOD_CHAMPION_RAKAN_6', role='功能型',
        info='中距离功能型英雄。技能开发中。', tl=traits, pl=panel,
        skillup=source['skillup'], love=source['love'], stat_profile=copy.deepcopy(source['stat_profile']),
        modUnitType='hero', ranged_skill=False, hero_category_104='skin', voiceDisabled104=True,
        test_hero=True,
    )

    for sid, name, icon in zip(SKILLS, ('普通技能（占位）', '队长技能（占位）', '被动技能（占位）'),
                               ('S_9002_6', 'S_9003_6', 'S_9004_6'), strict=True):
        cfg['skill'][sid] = dict(id=sid, name=name, info='技能开发中，暂不生效。',
                                 res=icon, pl=[0, 0, 0, 0, 0, 1], skill=[], skillUp=None)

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
