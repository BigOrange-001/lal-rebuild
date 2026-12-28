"""Champion Fiora, Irelia and LeBlanc, including built-in portraits and icons."""
import copy
import hashlib
import json
from pathlib import Path

from skin_acquisition_104 import register_orange_skin

FIORA, IRELIA, LEBLANC = 'A_1812_6', 'A_1813_6', 'A_1814_6'
MIRROR = 'S_98618142_6'
BOND = 'champion_summit_107'
CHAMPIONS = frozenset(('A_1810_6', 'A_1806_6', 'A_1805_6', FIORA, IRELIA, LEBLANC))
MEDIA = Path(__file__).resolve().parents[1] / 'config/reconstruction/champion-trio-media'
# The original heroes supply the progression fields and the skill icons only.
BASE_HEROES = {FIORA: 'A_1130_6', IRELIA: 'A_1024_6', LEBLANC: 'A_1127_6'}
RESOURCES = {FIORA: 'MOD_CHAMPION_FIORA_6', IRELIA: 'MOD_CHAMPION_IRELIA_6', LEBLANC: 'MOD_CHAMPION_LEBLANC_6'}
SOLO = ('独守', '本路没有其他存活的友方英雄。')
CONTROL = ('控制', '眩晕、魅惑、沉默和定身。')
GUARD = ('飞刃护体', '受到本路敌方英雄的普攻或主动技能伤害时，减免该次伤害的30%，并还击对方，造成180%攻击物伤。每名敌方英雄每回合限1次。')
IMAGE = ('分身', '每路至多1具，重复召唤刷新持续时间。分身不能被选中，不普攻，每回合施放一次谢幕礼。乐芙兰换路抵达时，该路的分身消失。')
FINALE = ('谢幕礼', '对本路生命比例最低的敌方英雄造成180%攻击魔伤。目标每损失1%最大生命，本次伤害提高1%。')


def apply_champion_trio(document):
    cfg = document['cfg']
    if 'champion_trio' in cfg:
        return
    heroes, skills = cfg['avatar'], cfg['skill']

    def skill(aid, slot, name, kind, text, values, growth=(), notes=()):
        sid = f"S_986{aid.split('_')[1]}{slot}_6"
        if sid in skills:
            raise ValueError('Duplicate champion skill ' + sid)
        hot, cold = {0: (0, 1), 1: (1, 3), 2: (0, 0), 3: (0, 0)}[slot]
        action = ['manual_ability', 'summit_' + kind, 1, '', *values]
        info = text
        for i in growth:
            info = info.replace(f'{{rank:0:{i}}}', f'{action[i]*100:g}%')
        slots = heroes[BASE_HEROES[aid]]['pl']
        icon = {0: 10, 1: 11, 2: 10, 3: 13}[slot]
        template = slots[icon] if len(slots) > icon and slots[icon] in skills else slots[10]
        skills[sid] = dict(id=sid, name=name, res=skills[template]['res'], pl=[hot, cold, 3001, 0, 0, 1],
                           info=info, rankInfoTemplate=text, skill=[action], calibration_104=True,
                           skillUp=[[0, i, action[i] / 9] for i in growth] or None,
                           actionTargetPolicies=['ally_self'], actionTargetMaxTargets=[1])
        if notes:
            skills[sid]['tipNotes105'] = [list(n) for n in notes]
        return sid

    def hero(aid, stats, reach, role, info, normal, captain, passive, terms):
        if aid in heroes:
            raise ValueError('Duplicate champion ' + aid)
        base = heroes[BASE_HEROES[aid]]
        traits = list(base['tl'])
        traits[1] = 4 if aid == LEBLANC else 1
        traits[8] = []
        traits[9] = max(row['tl'][9] for key, row in heroes.items() if key.startswith('A_1')) + 1
        pl = [v for level_one in stats for v in (level_one, level_one / 24.5)]
        pl += [base['pl'][8], reach, normal, captain, base['pl'][12], passive]
        heroes[aid] = dict(id=aid, name='冠军-' + base['name'], res=RESOURCES[aid], role=role, info=info,
                           tl=traits, pl=pl, skillup=base['skillup'], love=base['love'],
                           stat_profile=base['stat_profile'], modUnitType='hero', ranged_skill=reach >= 500,
                           voiceDisabled104=True, tipTerms105=terms)
        register_orange_skin(cfg, heroes[aid])

    hero(FIORA, (18600, 2360, 1190, 1120), 350, '战士', '一人一路，一剑破关。',
         skill(FIORA, 0, '一剑破关', 'duel',
               '对本路最前方的2名敌人各造成{rank:0:4}攻击物伤，获得自身{rank:0:5}最大生命的护盾，持续2回合。'
               '再对最前方的敌人造成{rank:0:6}攻击物伤，命中后回复自身{rank:0:7}最大生命。独守时，第二次伤害改为真伤。',
               [1.5, .075, 1.8, .06, 2, 2], (4, 5, 6, 7), (SOLO,)),
         skill(FIORA, 1, '剑指王座', 'crown',
               '攻击提高35%并免疫控制，持续2回合。连续攻击4次，每次对本路最前方的敌人造成180%攻击物伤。'
               '最后一次攻击额外造成目标已损失生命30%的真伤。',
               [.35, 2, 4, 1.8, .30], notes=(CONTROL,)),
         skill(FIORA, 3, '一人一路', 'solo',
               '独守时，若行动前处于受控状态，立即解除并免疫控制1回合，每2回合限1次。独守期间将本路唯一的敌方英雄打至半血时，敌方该路告急。',
               [2, 1, .5, 3], notes=(SOLO, CONTROL, ('告急', '敌方从英雄最多的其他分路调来最前方的英雄。原路至少留下1名英雄，每3回合至多调来1人。'))),
         {'独守': 0xffde88, '控制': 0xffb2dd, '告急': 0xff997a})
    hero(IRELIA, (19400, 2220, 1120, 1080), 355, '战士', '飞刃环身，临危受命。',
         skill(IRELIA, 0, '踏刃登场', 'blades',
               '对本路最前方的3名敌人各造成{rank:0:4}攻击物伤，再对最前方的敌人造成一次等量伤害。获得飞刃护体，持续2回合。',
               [1.4, 2], (4,), (GUARD,)),
         skill(IRELIA, 1, '双冠加冕', 'encore',
               '获得1回合嘲讽和2回合飞刃护体。对本路所有敌人造成360%攻击物伤，2回合后再攻击一次。期间每次还击，都会使第二次攻击对该目标多造成180%攻击物伤。',
               [1, 2, 3.6, 1.8], notes=(GUARD,)),
         skill(IRELIA, 3, '临危受命', 'relief',
               '获得40%吸血和8000点韧性。本路其他友方英雄换路离开或阵亡时，立即清除自身所有负面状态，并额外施放一次踏刃登场，每回合限1次。',
               [.4, 8000, .30, 1.8], notes=(('吸血', '按敌人实际损失的生命值回复自身生命。'), ('韧性', '抵消敌方暴击属性，超出的部分降低受到的伤害。'))),
         {'飞刃护体': 0x91deff, '吸血': 0xff9b98, '韧性': 0xffde88, '踏刃登场': 0xffde88})
    skill(LEBLANC, 2, FINALE[0], 'finale', FINALE[1], [1.8])
    hero(LEBLANC, (13200, 2520, 840, 900), 700, '大法师', '真身与镜影跨路巡演，锁链相连。',
         skill(LEBLANC, 0, '冠军巡演', 'tour',
               '选择其他路生命比例最低的敌方英雄，换至该路并对其造成{rank:0:4}攻击魔伤。若本路没有其他友方英雄，改由分身施放。'
               '其他路没有敌方英雄时，在本路召唤一具分身，并攻击本路生命比例最低的敌方英雄。',
               [2.2], (4,), (('代为施放', '优先由目标所在分路的分身施放，若该路没有分身，则先召唤一具。'), IMAGE)),
         skill(LEBLANC, 1, '锁定胜局', 'chains',
               '乐芙兰和每具分身各对1名敌方英雄施加锁链，立即造成200%攻击魔伤。下回合开始时，每条锁链再造成300%攻击魔伤，并使目标眩晕1回合。',
               [2., 3., 1], notes=(('锁链', '优先锁住离自己最近且尚未被锁住的敌方英雄。若敌方英雄都已被锁住，则选择离自己最近的一名。'),)),
         skill(LEBLANC, 3, '聚光灯下', 'mirrors',
               '友方英雄（含自身）主动换路时，在原路留下分身。若乐芙兰仍在原路，分身改在新分路出现。分身继承召唤时乐芙兰100%的面板属性，持续2回合。',
               [2, skills[MIRROR]['skill'][0][4]], notes=(IMAGE, FINALE)),
         {'分身': 0x95eaff, '锁链': 0xbcaaff, '谢幕礼': 0xffde88})
    media = json.loads((MEDIA / 'manifest.json').read_text(encoding='utf-8'))
    cfg['builtin_assets_104']['assets'].extend(copy.deepcopy(media['assets']))
    cfg['mod_runtime']['assets'].extend(copy.deepcopy(media['assets']))
    cfg['champion_trio'] = dict(media=media, mirror=MIRROR)


def builtin_asset(cfg, digest, path):
    media = cfg.get('champion_trio', {}).get('media')
    if not media or digest != media['digest']:
        return None
    entry = next((row for row in media['assets'] if row['path'] == path), None)
    if entry is None:
        raise ValueError('Unknown champion trio asset')
    data = (MEDIA / entry['path']).read_bytes()
    if hashlib.sha256(data).hexdigest() != entry['sha256']:
        raise ValueError('Champion trio asset checksum mismatch')
    return data, 'image/png'
