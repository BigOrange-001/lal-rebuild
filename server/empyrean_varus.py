"""Built-in Empyrean Varus and his native portrait and card."""

import copy
import hashlib
import json
from pathlib import Path


AID = 'A_1807_6'
PANEL_SOURCE = 'A_1099_6'
BASE_STATS = (14100, 2550, 900, 990)  # HP, attack, physical and magic defense.
MEDIA = Path(__file__).resolve().parents[1] / 'config/reconstruction/empyrean-varus-media'
TIP_TERMS = {'至高裁决印记': 0xD17AFF, '虹烬觉醒': 0x67F8FF}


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
         '普攻与集火造成魔法伤害，命中时附加目标当前生命值20%的魔法伤害。\n'
         '普攻、集火和锁链命中时施加1层至高裁决印记，并使裂界贯星的剩余准备或冷却缩短1回合。\n'
         '击杀或助攻后进入虹烬觉醒，持续2回合。', []),
        (normal, '裂界贯星', 'pierce', 6, 6,
         '获得1层净化并原地引导1回合。期间双防提高50%，暂停普攻与集火，仍可施放万界罪链。眩晕会打断引导。\n'
         '下个自身回合开始时射出一箭，贯穿本路。对首个目标造成{rank:0:4}攻击力的物理伤害，后续目标受到该伤害的60%。\n'
         '随后引爆命中目标身上的全部至高裁决印记，每层造成目标此时已损生命值12%的真实伤害。', [4.0]),
        (captain, '万界罪链', 'chains', 1, 2,
         '向最近的敌人投出锁链，造成175%攻击力的魔法伤害。命中后先驱散目标全部通用增益，再施加1层诅咒、眩晕1回合并施加1层至高裁决印记。\n'
         '从下个自身回合开始，锁链每回合从上一波命中的每个目标向最近的两名新敌人蔓延，造成相同伤害并施加诅咒、眩晕和印记。同次施放对每个敌人最多命中一次。可跨路。', []),
    ):
        if sid in cfg['skill']:
            raise ValueError('Empyrean Varus skill identity is already in use')
        cfg['skill'][sid] = dict(
            id=sid, name=name, info=info.replace('{rank:0:4}', f'{values[0]:.0%}') if values else info,
            rankInfoTemplate=info, res='S_9004_6',
            pl=[prep, cd, 3001, 0, 0, 1], skillUp=[[0, 4, 4/9]] if values else None,
            skill=[['manual_ability', 'empyrean_' + kind, 1, '', *values]],
            actionTargetPolicies=['ally_self'], actionTargetMaxTargets=[1], calibration_104=True,
        )
    cfg['skill'][passive]['tipNotes105'] = [
        ['至高裁决印记', '最多3层。每层削减相当于韦鲁斯攻击力16%的魔抗，最多削去目标90%的魔抗。无法净化或驱散。'],
        ['虹烬觉醒', '普攻连射两箭，每箭还对同路第二个目标造成一半普攻伤害，附加其当前生命值10%的魔法伤害，并在命中时施加1层印记。'],
    ]
    hero = dict(
        id=AID, name='至高天韦鲁斯', res='MOD_EMPYREAN_VARUS_6', role=template['role'],
        tl=traits, pl=panel, modUnitType='hero', skillup=template['skillup'],
        love=template['love'], stat_profile=template['stat_profile'],
        ranged_skill=True, hero_category_104='skin', voiceDisabled104=True, tipTerms105=dict(TIP_TERMS),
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
