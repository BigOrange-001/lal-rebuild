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
    traits[2] = 2
    traits[8] = []
    traits[9] = 1 + max(row['tl'][9] for aid, row in avatars.items() if aid.startswith('A_1'))
    # Use the standard six-star growth curve with Varus's own artillery panel.
    panel = [value for stat in BASE_STATS for value in (stat, round(stat / 24.5, 9))]
    normal, captain, passive = ('S_98618070_6', 'S_98618071_6', 'S_98618073_6')
    panel.extend([330, 900, normal, captain, template['pl'][12], passive])
    for sid, name, kind, prep, cd, info, values in (
        (passive, '虹烬裁决', 'judgment', 0, 0,
         '普攻与集火造成魔伤，附加目标当前生命20%的魔伤。普攻、集火与锁链命中施加1层至高裁决印记，上限3层。'
         '每层降低等于韦鲁斯攻击力16%的魔抗，最多削去90%魔抗，无法净化或驱散。每次命中并施加印记，小技能当前剩余准备或冷却缩短1回合，目标已满3层时也会触发。'
         '击杀或助攻后觉醒2回合：普攻连射两箭，每箭对同路第二目标造成半额普攻与10%当前生命魔伤，并施加1层完整印记。', []),
        (normal, '裂界贯星', 'pierce', 6, 6,
         '引导1回合，获得1层净化，引导期间双抗提高50%，停止普攻和移动，可释放队长技。眩晕可打断。'
         '下个自身回合开始时贯穿本路，首目标受到{rank:0:4}攻击物伤，后续目标受到其60%。先造成物伤，再引爆旧印记，'
         '每层造成目标此时已损生命12%的真实伤害。', [4.0]),
        (captain, '万界罪链', 'chains', 1, 2,
         '锁链对目标造成175%攻击魔伤。命中后驱散全部增益，施加1层诅咒、1回合眩晕与1层至高裁决印记。'
         '此后每个自身回合，上一波的每个目标向最近的两名新敌人传递锁链，可跨路。蔓延造成等量伤害、诅咒、眩晕与印记。'
         '同一次施放对每个目标最多命中一次。', []),
    ):
        if sid in cfg['skill']:
            raise ValueError('Empyrean Varus skill identity is already in use')
        cfg['skill'][sid] = dict(
            id=sid, name=name, info=info, rankInfoTemplate=info, res='S_9004_6',
            pl=[prep, cd, 3001, 0, 0, 1], skillUp=[[0, 4, 4/9]] if values else None,
            skill=[['manual_ability', 'empyrean_' + kind, 1, '', *values]],
            actionTargetPolicies=['ally_self'], actionTargetMaxTargets=[1], calibration_104=True,
        )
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
