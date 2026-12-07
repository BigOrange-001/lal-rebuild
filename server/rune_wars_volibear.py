"""Built-in six-star Rune Wars Volibear with independent draft skill slots."""

import copy
import hashlib
import json
from pathlib import Path

from panel_balance_106 import PANELS


FAMILY = 'A_1809'
AID = FAMILY + '_6'
PANEL_SOURCE = 'A_1019_6'
MEDIA = Path(__file__).resolve().parents[1] / 'config/reconstruction/rune-wars-volibear-media'
SKILL_SLOTS = (
    ('S_98618090_6', '普通技能（待实装）', 'S_9002_6'),
    ('S_98618091_6', '队长技能（待实装）', 'S_9003_6'),
    ('S_98618093_6', '被动技能（待实装）', 'S_9004_6'),
)


def apply_rune_wars_volibear(document):
    cfg = document['cfg']
    if 'rune_wars_volibear' in cfg:
        return
    avatars, skills = cfg['avatar'], cfg['skill']
    skill_ids = [sid for sid, _, _ in SKILL_SLOTS]
    if AID in avatars or any(sid in skills for sid in skill_ids):
        raise ValueError('Rune Wars Volibear hero or skill identity is already in use')

    template = avatars[PANEL_SOURCE]
    traits = copy.deepcopy(template['tl'])
    traits[8] = []
    traits[9] = 1 + max(row['tl'][9] for aid, row in avatars.items() if aid.startswith('A_1'))
    panel = [value for stat in PANELS['juggernaut'] for value in (stat, round(stat / 24.5, 9))]
    normal, captain, passive = skill_ids
    panel.extend([245, 350, normal, captain, template['pl'][12], passive])
    avatars[AID] = dict(
        id=AID, name='符文战熊沃利贝尔', role='重装战士', res='MOD_RUNE_WARS_VOLIBEAR_6',
        info='近战重装战士。普通技能、队长技能与被动技能待实装。', tl=traits, pl=panel,
        skillup=template['skillup'], love=template['love'], skill_diff=0,
        stat_profile=template['stat_profile'], ranged_skill=False,
        modUnitType='hero', voiceDisabled104=True, hero_category_104='skin',
    )
    for sid, name, icon in SKILL_SLOTS:
        skills[sid] = dict(id=sid, name=name, res=icon, info='技能待实装。',
                           pl=[0, 0, 0, 0, 0, 1], skill=[], skillUp=None)

    # The roster entry can be granted by admin mail while its kit is unfinished.
    cfg['system_simple']['skin_acquisition_blocked_heroes'].append(AID)
    media = json.loads((MEDIA / 'manifest.json').read_text(encoding='utf-8'))
    cfg['builtin_assets_104']['assets'].extend(copy.deepcopy(media['assets']))
    cfg['mod_runtime']['assets'].extend(copy.deepcopy(media['assets']))
    cfg['rune_wars_volibear'] = {'id': AID, 'skills': skill_ids, 'media': media}


def builtin_asset(cfg, digest, path):
    media = cfg.get('rune_wars_volibear', {}).get('media', {})
    if digest != media.get('digest'):
        return None
    entry = next((row for row in media['assets'] if row['path'] == path), None)
    if entry is None:
        raise ValueError('Unknown Rune Wars Volibear asset')
    data = (MEDIA / entry['path']).read_bytes()
    if hashlib.sha256(data).hexdigest() != entry['sha256']:
        raise ValueError('Rune Wars Volibear media hash mismatch')
    return data, 'image/png'
