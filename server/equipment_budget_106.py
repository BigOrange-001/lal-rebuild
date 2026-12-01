"""Authored main-stat allocations and the shared per-stage alchemy budget."""
import json
from pathlib import Path


DESIGN = Path(__file__).resolve().parents[1] / 'config/reconstruction/equipment-budget-106.json'


def alchemy_stages(budgets):
    stages = {}
    for star, budget in enumerate(budgets, 1):
        stages[f'{star}_0'] = budget
        if star < len(budgets):
            next_budget = budgets[star]
            for phase in (1, 2):
                stages[f'{star}_{phase}'] = budget * (next_budget / budget)**(phase / 3)
    return stages


def apply_equipment_budget(document):
    cfg = document['cfg']
    design = json.loads(DESIGN.read_text('utf-8'))
    items = design['items']
    equipment = cfg['equip']
    if set(items) != {eid for eid, row in equipment.items() if row['type'] != 6}:
        raise ValueError('Equipment budget does not cover the regular equipment catalog')

    native = design['native_attack_budget']
    orange = native[-1]
    high_step = design['high_tier_step_rate']
    budgets = [*native, orange * high_step**3, orange * high_step**6]
    alchemy = cfg['system_simple']['equip_alchemy']
    alchemy['regular_main_stat_budgets'] = alchemy_stages(budgets)
    # Blue and lower origins share one curve. The penalty stops growing at orange.
    curves = {}
    for origin, first_gap in (('blue', 4), ('purple', 5)):
        anchors = []
        for star, budget in enumerate(budgets, 1):
            gaps = max(0, min(star, 6) - first_gap)
            anchors.append(budget * (100 - design['origin_gap_percent'] * gaps) / 100)
        curves[origin] = alchemy_stages(anchors)
    alchemy['ordinary_origin_budgets'] = curves
    curve_by_item = {}
    alchemy['ordinary_origin_by_item'] = curve_by_item

    for eid, allocation in items.items():
        row = equipment[eid]
        if 'owners' not in allocation and row['quality'] < 6:
            curve_by_item[eid] = 'purple' if row['quality'] == 5 else 'blue'
        shares = allocation['shares']
        if len(shares) != 4 or min(shares) < 0 or sum(shares) != 100:
            raise ValueError(f'Invalid main-stat allocation for {eid}')
        native_budget = native[row['quality'] - 1]
        # Native EquipData accepts Number for all four bases. Keep fractional
        # points until the final panel rounding after all multipliers.
        row['pl'][:4] = [
            units * share * native_budget / (100 * orange)
            for units, share in zip(design['orange_units'], shares, strict=True)
        ]
        pair = allocation['affixes']
        if len(pair) != 2 or len(set(pair)) != 2 or not set(pair) <= {'hit', 'crit', 'flee', 'tough'}:
            raise ValueError(f'Invalid affixes for {eid}')
        row.setdefault('legacy_affixes_106', row['pl'][6:8])
        row['pl'][6:8] = pair
        row['equipment_balance_schema'] = 'equipment-budget-106'
        if row.get('equipment_classification') == 'shoes':
            hp, attack, armor, resist = shares
            parts = [key for key, value in (('ap', attack), ('hp', hp), ('defense', armor + resist)) if value]
            row['equipment_shoe_class'] = '_'.join(parts)
