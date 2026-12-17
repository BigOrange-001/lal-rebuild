"""Built-in playtest only. Borrow textures, never another avatar's identity or skills."""

from copy import deepcopy

HERO = 'A_19999_6'
BOMB = 'A_2999999_6'
NORMAL, CAPTAIN, PASSIVE, EXPLOSION = SKILLS = (
    'S_986199990_6', 'S_986199991_6', 'S_986199993_6', 'S_986199994_6',
)


def apply_baobao(document):
    cfg = document['cfg']
    avatars, skills = cfg['avatar'], cfg['skill']
    if cfg.get('baobao_test'):
        return
    if {HERO, BOMB} & avatars.keys() or set(SKILLS) & skills.keys():
        raise ValueError('Baobao test IDs already in use')

    peer = avatars['A_1805_6']
    traits = deepcopy(peer['tl'])
    traits[:5] = [3, 2, 1, 50, 99]
    traits[8] = []
    traits[9] = max(row['tl'][9] for aid, row in avatars.items() if aid.startswith('A_1')) + 1
    panel = [v for base in (16995, 1802.5, 947.6, 1071.2) for v in (base, base / 24.5)]
    avatars[HERO] = dict(
        id=HERO, name='爆爆', role='功能型', res=avatars['A_1224_6']['res'],
        info='测试英雄。召唤猴子炸弹，突袭本路攻击力最高的敌人。',
        tl=traits, pl=panel + [245, 650, NORMAL, CAPTAIN, 'E_008', PASSIVE],
        skillup=peer['skillup'], love=peer['love'], stat_profile=deepcopy(peer['stat_profile']),
        test_hero=True, workshop_only=True, modUnitType='hero', ranged_skill=True, voiceDisabled104=True,
        tipTerms105={'猴子炸弹': 0xFFB84D, '护盾': 0x8FD3FF, '好心办坏事': 0xFFB84D, '自爆': 0xFF8866},
    )
    # A movable action type keeps the attack snapshot used by damage mitigation.
    # Its dedicated turn handler suppresses normal attacks and walking.
    avatars[BOMB] = dict(
        id=BOMB, name='猴子炸弹', role='召唤物', res=avatars['A_1999_6']['res'],
        tl=[2, 1, 2, 0, 99, 1, 0, 0, [], traits[9] + 1, 1],
        pl=[1, 0, 1, 0, 0, 0, 0, 0, 0, 0, EXPLOSION, None, 'E_008', None],
        skillup=0, love=0, test_hero=True, modUnitType='summon', skill_diff=0, voiceDisabled104=True,
    )

    def skill(sid, name, icon, prepare, cooldown, kind, values, info):
        skills[sid] = dict(
            id=sid, name=name, res=icon, pl=[prepare, cooldown, 3001, 0, 0, 1],
            skill=[['manual_ability', 'baobao_' + kind, 1, '', *values]], skillUp=None,
            info=info, rankInfoTemplate=info, actionTargetPolicies=['ally_self'],
            actionTargetMaxTargets=[1], calibration_104=True,
        )

    explosion = ('突进至本路攻击力最高的敌人身边并自爆，对目标及其周围300范围内的本路敌人'
                 '造成炸弹当前生命值80%的魔法伤害，不可暴击。')
    skill(NORMAL, '猴子炸弹', 'S_9002_6', 0, 0, 'summon', [BOMB, 1.5, .7, .1],
          '在本路召唤1个猴子炸弹，回复自身10%最大生命。猴子炸弹准备2回合后自爆。')
    skills[NORMAL]['tipNotes105'] = [
        ['猴子炸弹', '继承爆爆150%最大生命、70%攻击力、100%双防和70%精准、闪避、暴击、韧性。不普攻，数量不限。'],
        ['自爆', explosion],
    ]
    skill(EXPLOSION, '自爆', 'S_9002_6', 2, 0, 'explode', [300, .8], explosion)
    skill(CAPTAIN, '好心办坏事', 'S_9003_6', 1, 3, 'gift', [.5, 2],
          '对敌方全体施加好心办坏事，持续2回合。攻击力和双防降低50%，移动距离提高50%。')
    skills[CAPTAIN]['tipNotes105'] = [['好心办坏事', '英雄专属增益，不可驱散或净化。重复施加时刷新持续时间。']]
    skill(PASSIVE, '捣蛋鬼的护佑', 'S_9004_6', 0, 0, 'guard', [.2, 2],
          '自身回合开始时，若自身有可净化的异常，爆爆与她召唤的所有猴子炸弹各获得1层净化和'
          '相当于爆爆20%最大生命的护盾。护盾持续2回合。上述炸弹的自爆准备时间缩短1回合。')
    cfg['baobao_test'] = {'hero': HERO, 'summon': BOMB}
