"""Built-in Champion Kai'Sa, her dual-wing tactical kit, and native media."""

import copy
import hashlib
import json
from pathlib import Path


AID = 'A_1806_6'
PANEL_SOURCE = 'A_1801_6'
NORMAL = 'S_98618060_6'
CAPTAIN = 'S_98618061_6'
PASSIVE = 'S_98618063_6'
MEDIA = Path(__file__).resolve().parents[1] / 'config/reconstruction/champion-kaisa-media'

TIP_TERMS = {
    '翼装校准': 0x7FD8FF,
    '守御翼': 0x6EC6FF,
    '破阵翼': 0xB89CFF,
    '猎空信标': 0x5CE1FF,
}

PASSIVE_NOTES = [
    ['翼装校准', '开战生命≥15倍攻击为守御翼：双防+35%、护盾量+25%，技能主目标虚弱25%（2回合）；'
                 '否则为破阵翼：暴击与精准+4000，技能主目标破甲30%（2回合），引爆信标追加110%攻击魔伤。'],
    ['猎空信标', '持续2回合（最多存2枚），持有者伤害-15%。引爆时同路友军回复8%最大生命＋40%攻击，'
                 '目标眩晕1回合（已受控则传导给同路另一敌人，否则施加1层诅咒）。'],
]


def apply_champion_kaisa(document):
    cfg = document['cfg']
    if 'champion_kaisa' in cfg:
        return
    if AID in cfg['avatar'] or set((NORMAL, CAPTAIN, PASSIVE)) & cfg['skill'].keys():
        raise ValueError("Champion Kai'Sa identity is already in use")

    template = cfg['avatar'][PANEL_SOURCE]
    traits = list(template['tl'])
    # Native AvatarData uses 2 for paper and 1 for the forward tactic.
    traits[:5] = [2, 1, 1, 45, 99]
    traits[8] = []
    traits[9] = 1 + max(row['tl'][9] for aid, row in cfg['avatar'].items() if aid.startswith('A_1'))
    panel = [
        13904.175, 567.5173469388, 2256.45, 92.10,
        950.0, 950.0 / 24.5, 950.0, 950.0 / 24.5,
        250, 550, NORMAL, CAPTAIN, template['pl'][12], PASSIVE,
    ]
    hero = dict(
        id=AID, name='冠军-卡莎', res='MOD_CHAMPION_KAISA_6', role='勇猛型',
        info='跨路协防，虚空索敌，随配装切换守御与破阵双翼。',
        tl=traits, pl=panel, modUnitType='hero',
        skillup=template['skillup'], love=template['love'], stat_profile=template['stat_profile'],
        ranged_skill=True, hero_category_104='skin', voiceDisabled104=True,
        tipTerms105=dict(TIP_TERMS),
    )
    cfg['avatar'][AID] = hero

    def skill(sid, name, kind, warmup, cooldown, text, values, growth=()):
        cfg['skill'][sid] = dict(
            id=sid, name=name, info=text, rankInfoTemplate=text, res='S_9004_6',
            pl=[warmup, cooldown, 3001, 0, 0, 1], skillUp=list(growth) or None,
            skill=[['manual_ability', 'champion_kaisa_' + kind, 1, '', *values]],
            actionTargetPolicies=['ally_self'], actionTargetMaxTargets=[1], calibration_104=True,
        )

    seeker = [.09, .40, 450, 250, 2, .55, 200, .45, 1, 2]
    skill(
        NORMAL, '虚空索敌', 'seeker', 0, 1,
        '获得{rank:0:4}最大生命＋{rank:0:5}攻击护盾2回合；推进至本路前排前方，对最多2名近处敌人造成{rank:0:9}攻击物伤并击退200。'
        '再向其他路攻击最高的敌方英雄发射必中光矛，造成{rank:0:11}攻击魔伤，施加1层诅咒与猎空信标。',
        seeker,
        [[0, idx, seeker[idx - 4] / 9] for idx in (4, 5, 9, 11)],
    )
    skill(
        CAPTAIN, '登峰造极', 'apex', 1, 3,
        '飞至其他路信标或最高攻敌方英雄所在分路（本路仅自身时留在原处），聚拢该路敌人，'
        '对最多3人造成200%攻击＋10%自身最大生命魔伤并施加猎空信标。'
        '本路友军获得1层净化与22%最大生命＋90%攻击护盾2回合；'
        '守御翼下自身获得嘲讽、神佑并替同路友军分摊30%直伤2回合；'
        '破阵翼下本路友军获得30%力量与4000精准，自身获得6000闪避2回合。',
        [350, 300, 3, 2.00, .10, 2, 1, .22, .90, .30, .30, 4000, 6000],
    )
    skill(
        PASSIVE, '折翼同频', 'wings', 0, 0,
        '开战完成翼装校准。友方英雄（含自身）换路时（每回合最多2次）：获得1层净化与14%最大生命＋65%攻击护盾2回合；'
        '原分路最低血比友军获得等量护盾与35%双防2回合。'
        '友方英雄换路进入信标分路，或自身技能命中已有信标目标时，引爆猎空信标。',
        [15, .35, .25, .25, 4000, .30, 1.10, 2, 1, .14, .65, .35, 2, .15, 2, .08, .40, 1, 1],
    )
    cfg['skill'][PASSIVE]['tipNotes105'] = [list(note) for note in PASSIVE_NOTES]

    cfg['system_simple']['skin_hero_ids'].append(AID)
    calibration = cfg['summon_calibration']
    normalization = calibration['normalization']
    normalization['skin_hero_ids'] = sorted(set(normalization['skin_hero_ids']) | {AID})
    for name in ('advanced', 'vip'):
        cards = calibration['pools'][name]['qualities']['orange']['cards']
        reference = next(row for row in cards if row['id'] == PANEL_SOURCE)
        cards.append(dict(reference, id=AID, name=hero['name']))

    media = json.loads((MEDIA / 'manifest.json').read_text(encoding='utf-8'))
    cfg['builtin_assets_104']['assets'].extend(copy.deepcopy(media['assets']))
    cfg['mod_runtime']['assets'].extend(copy.deepcopy(media['assets']))
    cfg['champion_kaisa'] = {
        'id': AID, 'panelSource': PANEL_SOURCE, 'media': media,
        'skills': [NORMAL, CAPTAIN, PASSIVE],
    }


def builtin_asset(cfg, digest, path):
    media = cfg.get('champion_kaisa', {}).get('media', {})
    if digest != media.get('digest'):
        return None
    entry = next((row for row in media['assets'] if row['path'] == path), None)
    if entry is None:
        raise ValueError("Unknown Champion Kai'Sa asset")
    data = (MEDIA / entry['path']).read_bytes()
    if hashlib.sha256(data).hexdigest() != entry['sha256']:
        raise ValueError("Champion Kai'Sa media hash mismatch")
    return data, 'image/png'
