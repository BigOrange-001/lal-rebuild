"""The reactivated A_1225 skin and its summoned bat template."""

from copy import deepcopy


FAMILY = 'A_1225'
HERO = FAMILY + '_6'
BAT = 'A_2901225_6'
NORMAL = 'S_98612250'
CAPTAIN = 'S_98612251'
PASSIVE = 'S_98612253'
EXPLOSION = 'S_98612254_6'


def apply_laughing_batman(document):
    cfg = document['cfg']
    avatars = cfg['avatar']
    skills = cfg['skill']

    def add_skill(sid, name, kind, warmup, cooldown, description, values, growth=None):
        if sid in skills:
            raise ValueError(f'Laughing Batman skill ID already exists: {sid}')
        skills[sid] = dict(
            id=sid, name=name, res='S_9004_6',
            info=description.replace('{rank:0:4}', '50%').replace('{rank:0:6}', '20%').replace('{rank:0:7}', '35%'),
            rankInfoTemplate=description, pl=[warmup, cooldown, 3001, 0, 0, 1],
            skill=[['manual_ability', 'laughing_batman_' + kind, 1, '', *values]], skillUp=growth,
            actionTargetPolicies=['ally_self'], actionTargetMaxTargets=[1], calibration_104=True,
        )

    for star in (5, 6):
        suffix = f'_{star}'
        normal, captain, passive = (prefix + suffix for prefix in (NORMAL, CAPTAIN, PASSIVE))
        add_skill(normal, '氪石脉冲手雷', 'grenade', 0, 1,
                  '对每条分路最后排的敌人各造成{rank:0:4}攻击力的真实伤害。命中后使其受疗降低80%'
                  '（1回合，不可驱散），并施加{rank:0:6}破甲和中毒。中毒持续4回合，每回合造成{rank:0:7}攻击力的伤害。',
                  [.50, .80, .20, .35, 1, 4], [[0, 4, .50/9], [0, 6, .20/9], [0, 7, .35/9]])
        add_skill(captain, '蝙蝠车冲击', 'car', 0, 3,
                  '对本路所有敌人各造成175%攻击力的物理伤害。每路召唤1只自爆蝙蝠，'
                  '不足3路时在本路补足至3只。蝙蝠继承自身50%面板属性，存续3回合。', [1.75, .50, 3, BAT])
        if star == 6:
            add_skill(passive, '绝密克敌战甲', 'armor', 0, 0,
                      '暴击、命中、闪避、韧性翻倍。双抗提高50%，生命低于50%时改为提高100%。'
                      '开战及自身回合开始时刷新25%最大生命的护盾，持续1回合。'
                      '记录承伤（含护盾），上限为最大生命的60%。行动前清空记录，'
                      '对累计输出最高的两名存活敌方英雄各造成记录量60%的真实伤害，施加2层诅咒和可叠加的中毒、灼烧。'
                      '两者持续3回合，每回合各造成记录量15%的真实伤害。',
                      [2, .25, .60, .60, 2, 3, .15, .50, .50])
        hero = avatars[FAMILY + suffix]
        hero.update(name='狂笑蝙蝠侠', hero_category_104='skin', ranged_skill=True, skill_diff=0)
        hero['pl'][10:14] = [normal, captain, hero['pl'][12], passive if star == 6 else None]

    if BAT in avatars:
        raise ValueError('Laughing Batman summon ID is already in use')
    bat = deepcopy(avatars['A_2023_6'])
    bat.update(id=BAT, name='自爆蝙蝠', role='召唤物', modUnitType='summon', skill_diff=0, voiceDisabled104=True)
    bat['tl'][2] = 2
    bat['pl'][10:14] = [EXPLOSION, None, bat['pl'][12], None]
    avatars[BAT] = bat
    explosion_radius = 300
    area_scale = cfg['system_simple'].get('skill_effect_radius_scale', 1)
    effective_radius = int(explosion_radius * area_scale + .5)
    add_skill(EXPLOSION, '中东蝙蝠当量大', 'explosion', 1, 0,
              '为本路所有友军提供4000点暴击和精准，持续1回合。然后冲向本路前排，'
              f'对目标及其附近{effective_radius}范围内的所有敌人各造成444%自身攻击力的魔法伤害，随后消灭自身。',
              [4000, 1, explosion_radius, 4.44])

    cfg['system_simple']['skin_hero_ids'] = sorted(set(cfg['system_simple']['skin_hero_ids']) | {HERO})
    calibration = cfg['summon_calibration']
    normalization = calibration['normalization']
    normalization['skin_hero_ids'] = sorted(set(normalization['skin_hero_ids']) | {HERO})
    for pool in ('advanced', 'vip'):
        cards = calibration['pools'][pool]['qualities']['orange']['cards']
        if not any(card['id'] == HERO for card in cards):
            reference = next(card for card in cards if card['id'] == 'A_1805_6')
            cards.append(dict(reference, id=HERO, name=avatars[HERO]['name']))
        else:
            next(card for card in cards if card['id'] == HERO)['name'] = avatars[HERO]['name']
    activity = cfg['ploy_system_simple']['extract_avatar']['activity_pool']
    if not any(row.get('aid') == HERO and row.get('kind') == 'avatar' for row in activity):
        vip = calibration['pools']['vip']['qualities']['orange']['cards']
        weight = next(card['weight'] for card in vip if card['id'] == HERO)
        activity.append(dict(kind='avatar', aid=HERO, weight=weight))
