"""Built-in Empyrean Varus and his native portrait and card."""

import copy
import hashlib
import json
from pathlib import Path


AID = 'A_1807_6'
PANEL_SOURCE = 'A_1099_6'
BASE_STATS = (14100, 2550, 900, 990)  # HP, attack, physical and magic defense.
MEDIA = Path(__file__).resolve().parents[1] / 'config/reconstruction/empyrean-varus-media'


def apply_empyrean_varus(document):
    cfg = document['cfg']
    if 'empyrean_varus' in cfg:
        return
    avatars = cfg['avatar']
    if AID in avatars:
        raise ValueError('Empyrean Varus identity is already in use')

    template = avatars[PANEL_SOURCE]
    traits = list(template['tl'])
    traits[8] = []
    traits[9] = 1 + max(row['tl'][9] for aid, row in avatars.items() if aid.startswith('A_1'))
    # Use the standard six-star growth curve with Varus's own artillery panel.
    panel = [value for stat in BASE_STATS for value in (stat, round(stat / 24.5, 9))]
    panel.extend([330, 900, None, None, template['pl'][12], None])
    hero = dict(
        id=AID, name='至高天韦鲁斯', res='MOD_EMPYREAN_VARUS_6', role=template['role'],
        tl=traits, pl=panel, modUnitType='hero', skillup=template['skillup'],
        love=template['love'], stat_profile=template['stat_profile'],
        ranged_skill=True, hero_category_104='skin', voiceDisabled104=True,
    )
    avatars[AID] = hero

    cfg['system_simple']['skin_hero_ids'].append(AID)
    calibration = cfg['summon_calibration']
    normalization = calibration['normalization']
    normalization['skin_hero_ids'] = sorted(set(normalization['skin_hero_ids']) | {AID})
    for pool in ('advanced', 'vip'):
        cards = calibration['pools'][pool]['qualities']['orange']['cards']
        reference = next(card for card in cards if card['id'] == PANEL_SOURCE)
        cards.append(dict(reference, id=AID, name=hero['name']))
        if pool == 'vip':
            cfg['ploy_system_simple']['extract_avatar']['activity_pool'].append(
                dict(kind='avatar', aid=AID, weight=reference['weight']),
            )

    media = json.loads((MEDIA / 'manifest.json').read_text(encoding='utf-8'))
    cfg['builtin_assets_104']['assets'].extend(copy.deepcopy(media['assets']))
    cfg['mod_runtime']['assets'].extend(copy.deepcopy(media['assets']))
    cfg['empyrean_varus'] = {'id': AID, 'panelSource': PANEL_SOURCE, 'media': media}


def builtin_asset(cfg, digest, path):
    media = cfg.get('empyrean_varus', {}).get('media', {})
    if digest != media.get('digest'):
        return None
    entry = next((row for row in media['assets'] if row['path'] == path), None)
    if entry is None:
        raise ValueError('Unknown Empyrean Varus asset')
    data = (MEDIA / entry['path']).read_bytes()
    if hashlib.sha256(data).hexdigest() != entry['sha256']:
        raise ValueError('Empyrean Varus media hash mismatch')
    return data, 'image/png'
