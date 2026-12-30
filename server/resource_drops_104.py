"""Higher resource tiers retain their reward and include earlier materials."""
from __future__ import annotations
import copy
import math

from equipment_upgrade_cost import EQUIP_WASH_MARK_COST

# The five difficulties pay whole washes. Tier 5 matches the 6,000 marks
# from one eligible arena fight, while the arena retains its daily rank gift.
MARK_AMOUNTS = tuple(EQUIP_WASH_MARK_COST * count for count in (1, 3, 6, 10, 20))


def _carry_trial_materials(stages):
    # The trial extension copied tier 3's currency but left its guaranteed
    # materials behind. Keep that floor without copying any equipment rolls.
    base = stages.get('P_001_3', {}).get('reward', {})
    for cid, stage in stages.items():
        if not cid.startswith('P_001_') or not stage.get('ancient_equip_drop'):
            continue
        if int(cid.rsplit('_', 1)[1]) <= 3:
            continue
        reward = stage.setdefault('reward', {})
        for key in ('dust', 'dn_stone'):
            if key in base.get('attrs', {}):
                reward.setdefault('attrs', {}).setdefault(key, copy.deepcopy(base['attrs'][key]))
        if base.get('heroes') and 'heroes' not in reward:
            reward['heroes'] = copy.deepcopy(base['heroes'])


def _material_info(cfg, kind, reward):
    if kind == 'enchant_book':
        items = sorted(reward['items'], key=lambda item: item['eid'])
        return '胜利获得' + '、'.join(
            f"{cfg['equip'][entry['eid']]['name']}×{entry['num']}" for entry in items)
    if kind == 'dust':
        label, amounts = '洗练粉尘（从低阶到高阶）', reward['attrs']['dust']
    else:
        label, amounts = '天赋点（第1至第6类）', reward['attrs']['sp']
    return '胜利获得' + label + '、'.join(map(str, amounts))


def apply_resource_drops_104(document):
    cfg = document.get('cfg', document)
    _carry_trial_materials(cfg.get('combat_ploy', {}))
    chapters = {}
    for cid, stage in cfg.get('combat_ploy', {}).items():
        if stage.get('activity_kind') != 'material':
            continue
        if stage.get('material_kind') == 'mark' and cid.startswith('P_104_'):
            tier = int(stage.get('material_tier', cid.rsplit('_', 1)[1]))
            if 1 <= tier <= len(MARK_AMOUNTS):
                amount = MARK_AMOUNTS[tier - 1]
                stage.setdefault('reward', {})['mark'] = amount
                info = stage.get('info', '').split('；')
                info[0] = f'胜利获得洗练印记×{amount}'
                stage['info'] = '；'.join(info)
        elif stage.get('material_kind') in ('dust', 'enchant_book', 'talent'):
            chapters.setdefault(cid.rsplit('_', 1)[0], []).append(stage)
    for stages in chapters.values():
        stages.sort(key=lambda s: int(s.get('material_tier', s['id'].rsplit('_', 1)[1])))
        originals = [copy.deepcopy(s.get('resource_reward_original_104', s.get('reward', {}))) for s in stages]
        for tier, stage in enumerate(stages):
            reward = copy.deepcopy(originals[tier])
            kind = stage['material_kind']
            for earlier in range(tier):
                factor = 1 + .25 * (tier - earlier)
                if kind in ('dust', 'talent'):
                    key = 'dust' if kind == 'dust' else 'sp'
                    target = reward.setdefault('attrs', {}).setdefault(key, [0] * (4 if key == 'dust' else 6))
                    for color, amount in enumerate(originals[earlier].get('attrs', {}).get(key, [])):
                        target[color] = max(target[color], math.ceil(amount * factor))
                else:
                    items = reward.setdefault('items', [])
                    for item in originals[earlier].get('items', []):
                        match = next((r for r in items if r['eid'] == item['eid']), None)
                        amount = math.ceil(item['num'] * factor)
                        if match:
                            match['num'] = max(match['num'], amount)
                        else:
                            items.append({**item, 'num': amount})
            stage['resource_reward_original_104'] = originals[tier]
            stage['reward'] = reward
            info = stage.get('info', '').split('；')
            info[0] = _material_info(cfg, kind, reward)
            stage['info'] = '；'.join(info)
    if 'cfg' in document:
        document['combat_ploy'] = cfg['combat_ploy']
        if isinstance(document.get('pve'), dict):
            document['pve']['combat_ploy'] = cfg['combat_ploy']
    return document
