"""Built-in Empyrean Varus and his native portrait and card."""

import copy
import hashlib
import json
from pathlib import Path

from skin_acquisition_104 import register_orange_skin
from battle_forms import PANEL_STATS, register_forms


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
         '下个自身回合开始时射出一箭，贯穿本路。对首个目标造成{rank:0:4}攻击力的物理伤害，对后续每个目标造成{linear:450}攻击力的物理伤害。\n'
         '随后引爆命中目标身上的全部至高裁决印记，每层造成目标此时已损生命值12%的真实伤害。', [9.0]),
        (captain, '万界罪链', 'chains', 1, 2,
         '向最近的敌人投出锁链，造成175%攻击力的魔法伤害。命中首个目标后，先驱散全部正面增益，再施加1层诅咒、眩晕1回合并施加1层至高裁决印记。\n'
         '从下个自身回合开始，锁链每回合从上一波命中的每个目标向最近的两名新敌人蔓延，造成相同伤害并施加诅咒、眩晕和印记。同次施放对每个敌人最多命中一次。可跨路。', []),
    ):
        if sid in cfg['skill']:
            raise ValueError('Empyrean Varus skill identity is already in use')
        cfg['skill'][sid] = dict(
            id=sid, name=name, info=info.replace('{rank:0:4}', f'{values[0]:.0%}').replace('{linear:450}', '450%') if values else info,
            rankInfoTemplate=info, res='S_9004_6',
            pl=[prep, cd, 3001, 0, 0, 1], skillUp=[[0, 4, 1.0]] if values else None,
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
        ranged_skill=True, voiceDisabled104=True, tipTerms105=dict(TIP_TERMS),
    )
    hunt = ('每层至高裁决印记使其他友方英雄对目标造成的物理和魔法伤害提高8%。'
            '叠满3层时，本路攻击力最高的另一名友方英雄立即对其集火，每个全局回合限1次。')
    burst = ('随后引爆命中目标的全部至高裁决印记，每层造成目标此时已损生命值12%的真实伤害。'
             '暗裔裂界激活时额外获得1层净化。穿戴虚空吊坠时，每层引爆伤害提高至已损生命值的15%。')
    register_forms(hero, [
        dict(id='ascendant', name='至高天', icon='MOD_EMPYREAN_VARUS_FORM_ASCENDANT',
             description='生命上限、攻击力、物防、法防、命中、闪避、暴击和韧性均提高10%。该加成独立计算。',
             stats=dict.fromkeys(PANEL_STATS, .10)),
        dict(id='instant', name='瞬灭', icon='MOD_EMPYREAN_VARUS_FORM_INSTANT', terms=['裂界贯星'],
             description='裂界贯星无需引导，立即贯穿本路。对首个目标造成200%攻击力的物理伤害，对后续目标各造成150%攻击力的物理伤害，仍会引爆命中目标的全部印记。',
             effects={'empyrean_pierce': dict(instant=True, first=2.0, following=1.5)},
             skillInfo={'empyrean_pierce': '获得1层净化，无需引导，立即射出一箭贯穿本路。对首个目标造成200%攻击力的物理伤害，对后续目标各造成150%攻击力的物理伤害。' + burst}),
        dict(id='hunt', name='共猎', icon='MOD_EMPYREAN_VARUS_FORM_HUNT', terms=['裂界贯星', '至高裁决印记'],
             description=hunt + '裂界贯星的箭矢伤害减半，印记引爆伤害不变。',
             effects={'empyrean_pierce': dict(scale=.5), 'empyrean_judgment': dict(allyDamage=.08, focus=True)},
             skillInfo={'empyrean_pierce': '获得1层净化并原地引导1回合。期间双防提高50%，暂停普攻与集火，仍可施放万界罪链。眩晕会打断引导。下个自身回合开始时射出一箭贯穿本路。对首个目标造成{first}攻击力的物理伤害，对后续目标各造成{following}攻击力的物理伤害。' + burst,
                        'empyrean_judgment': cfg['skill'][passive]['info'].replace('\n', '') + '暗裔裂界激活时，虹烬觉醒延长至3回合。' + hunt}),
    ])
    avatars[AID] = hero

    register_orange_skin(cfg, hero)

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
