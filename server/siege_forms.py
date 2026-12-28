"""Alternate engineering kits. Keep the original skill IDs, icons and item slots."""

from battle_forms import form_skill
from form_group_a import magnitude


def configure_siege(cfg, hero, form, family):
    def action(slot, name, values, text, scaling=(), *, cooldown=None, affinity=None):
        row = form_skill(cfg, hero, form, slot)
        sid, res, pl = row['id'], row['res'], list(row['pl'])
        art = row.get('castArt106')
        original = row['skill'][0]
        effect = original[3] if original[0] == 'manual_ability' else 'FX60_MAGIC'
        kind = 'siege_' + family + {10: '_n', 11: '_c', 13: '_p'}[slot]
        if cooldown is not None:
            pl[1] = cooldown
        # In particular remove Heimer's old summon policy, passive trigger,
        # and turret_volley post-cast effect. The new kit owns its turrets.
        row.clear()
        row.update(id=sid, name=name, res=res, pl=pl,
                   info=text, formInfo=text, rankInfoTemplate=text, battleEffect106=kind,
                   skill=[['manual_ability', kind, 1, effect, *values]],
                   skillUp=[], skillUpPaths=[], actionTargetPolicies=['ally_self'],
                   actionTargetMaxTargets=[1], actionTargetLocks=[None],
                   actionTargetGroups=[None], actionTargetPolicyArgs=[None])
        if art:
            row['castArt106'] = art
        for i in scaling:
            magnitude(row, i, values[i - 4])
        if affinity:
            path, label = affinity
            for item in cfg['system_simple']['equipment_bonds_104'].get(hero['id'], []):
                if item.get('slot') != ('normal' if slot == 10 else 'captain') or item['kind'] != 'ordinary':
                    continue
                item.setdefault('reworks', {})[name] = dict(index=0, path=[path], part=label,
                    signature=['manual_ability'], expected_action=['manual_ability', kind],
                    six_star_native_component=False,
                    info=f'《{name}》{label}提高{item["strength"]:.2%}。')

    if family == 'heimer':
        action(10, '紧急施工', [1.1, 2.8],
               '向本路最前方最多3名敌人各发射一枚导弹，造成{rank:0:5}魔法伤害。修复本路炮台30%最大生命，'
               '不足两座时部署一座继承自身{rank:0:4}属性的炮台，否则升级等级最低的一座。均满级时全体炮台额外攻击一次。',
               (5,), cooldown=1, affinity=(4, '炮台属性继承比例'))
        action(11, '海克斯超频', [2.8],
               '补齐本路炮台并修复全部生命，每座立即发射一道贯穿激光，造成{rank:0:4}炮台攻击力的魔法伤害。'
               '接下来2次炮台行动视作三级，每次额外攻击一次。', affinity=(4, '超频激光伤害'))
        action(13, '工程改良', [],
               '开战部署一座一级炮台，最多两座。炮台无法移动，每回合回复30%最大生命。二级时普攻贯穿目标，对后方敌人造成75%魔法伤害。'
               '三级时每两次普攻命中追加一道150%魔法伤害的贯穿激光。分路获胜时，炮台保留等级一同转移。')
    elif family == 'ziggs':
        action(10, '定时炸弹', [2.5, 1.7],
               '对本路最前方敌人造成{rank:0:4}魔法伤害，对其周围400内其他敌人造成{rank:0:5}魔法伤害。'
               '在目标身前布置一枚继承自身25%最大生命的炸弹，被摧毁或下回合行动时爆炸。',
               (4, 5), cooldown=1, affinity=(5, '溅射伤害'))
        action(11, '地狱火炮', [4.2, 2.2],
               '对每条交战分路最前方敌人造成{rank:0:4}真实伤害，对其周围400内的其他敌人造成{rank:0:5}真实伤害。'
               '全场友方召唤物各触发一次爆炸，不消耗生命或存续时间。', affinity=(4, '中心伤害'))
        # Retain the existing wound hook for all sources of Ziggs damage.
        row = form_skill(cfg, hero, form, 13)
        row['name'] = '爆破专家'
        row['formInfo'] = ('本路友方召唤物阵亡或自然消失时，对其周围450内敌人造成吉格斯120%攻击力加召唤物'
                           '10%最大生命的魔法伤害，生命部分最多为吉格斯200%攻击力。伤害使目标受疗降低60%，持续2回合。')
    elif family == 'orianna':
        action(10, '侵入指令', [3.2, 1.8],
               '将魔偶附着于本路攻击最高的敌方英雄，造成{rank:0:4}魔法伤害并降低其30%双防2回合。'
               '若魔偶已附着于该目标，额外对其及周围350内敌人造成{rank:0:5}魔法伤害。',
               (4, 5), affinity=(4, '首次命中伤害'))
        action(11, '崩解指令', [4.5],
               '将魔偶周围600内敌人向魔偶聚拢，造成{rank:0:4}魔法伤害并眩晕1回合。'
               '魔偶超载2回合，发条协奏同时攻击目标周围350内敌人。', affinity=(4, '范围伤害'))
        action(13, '发条协奏', [1.35],
               '开战将魔偶附着于本路攻击最高的敌方英雄。目标每次普攻或施放主动技能时受到135%魔法伤害。'
               '目标阵亡或离开本路时，魔偶自动寻找下一名目标。')
