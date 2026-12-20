"""Damage pass for the resolved active skills, including numeric bond and gear variants.

Numbers are attack percentages at normal rank 10 or captain/passive rank 1.
Addresses identify (action, coefficient), with an extra index for bounce damage.
"""
import copy
import re

from hero_adjustments_107 import variants
from hero_iteration_103 import _render_base_info
from skin_reworks import KITS

NORMAL = {
    1002: {(0, 1): 250},
    1005: {},  # The decoy strike must reach as far as a basic attack.
    1010: {(0, 1): 150, (2, 1): 250},
    1011: {},  # Gun and critical splash use the same ranked native setting.
    1012: {(0, 4): 420},
    1026: {(0, 1): 220, (2, 1): 350, (2, 4): 120},
    1028: {(0, 4): 440},
    1029: {(0, 2): 80},
    1030: {(0, 2, 0): 300},
    1033: {(2, 1): 180, (3, 1): 260},
    1040: {(0, 1): 360},
    1052: {(0, 4): 320},
    1068: {(0, 4): 280},
    1079: {(0, 4): 350},
    1083: {(0, 4): 380, (0, 5): 75},
    1086: {},  # Initial shield burst, independent of shield rank.
    1097: {(0, 4): 280, (0, 5): 520},
    1098: {(0, 4): 320},
    1113: {(0, 4): 130, (0, 5): 260},
    1117: {(0, 1): 300, (1, 1): 180},
    1119: {(1, 1): 190, (2, 1): 260},
    1124: {(0, 4): 160},
    1126: {(0, 1): 480, (1, 1): 240},
    1129: {(0, 5): 180, (0, 6): 160},
    1135: {(1, 1): 220, (2, 1): 320},
    1144: {(0, 5): 400},
    1215: {(0, 4): 200, (0, 5): 280},
    1216: {(0, 4): 330},
    1217: {(0, 4): 320},
    1219: {(0, 4): 360, (0, 5): 320},
    1222: {(0, 4): 200},
}
CAPTAIN = {
    1002: {(1, 1): 320},
    1010: {(0, 3): 75},
    1029: {(1, 1): 220},
    1040: {(1, 1): 180, (2, 1): 260},
    1083: {(0, 4): 400},
    1086: {},
    1097: {(0, 4): 460},
    1098: {(0, 4): 600},
    1117: {(0, 1): 320, (2, 1): 160},
    1124: {},
    1129: {},
    1215: {(0, 4): 560, (0, 5): 260},
    1216: {(0, 4): 400},
    1219: {(0, 4): 220},
}
# (preparation, cooldown). Never lengthen a faster variant's timing.
TIMING = {
    (1028, 10): (0, 2), (1083, 11): (0, 2),
    (1086, 10): (1, 3), (1086, 11): (0, 5), (1124, 10): (0, 1), (1124, 11): (1, 2),
    (1098, 11): (1, 5), (1119, 10): (0, 1), (1129, 11): (1, 4), (1135, 10): (0, 1),
    (1144, 10): (0, 1),
    (1010, 10): (0, 1), (1011, 10): (0, 1), (1029, 11): (1, 3),
    (1030, 10): (0, 1), (1033, 10): (0, 1), (1040, 10): (0, 2),
    (1040, 11): (2, 3), (1117, 10): (0, 1), (1126, 10): (0, 1),
    (1217, 10): (0, 1),
}
SHOT = 360
SOLDIER = 100
SHIELD_BURST = 65


def _percent(x):
    return f'{x * 100:.2f}'.rstrip('0').rstrip('.') + '%'


def _scale(row, address, factor):
    action, *path = address
    dst = row['skill'][action]
    for index in path[:-1]:
        dst = dst[index]
    dst[path[-1]] = round(dst[path[-1]] * factor, 12)
    # Some authored starts are rounded (e.g. 83.7% to 167.5%). Rebuild
    # the step from the new start instead of propagating this rounding.
    start = dst[path[-1]]
    for key in ('skillUp', 'skillUpPaths'):
        for entry in row.get(key) or ():
            if entry[0] == action and entry[1] == (path[0] if key == 'skillUp' else path):
                entry[2] = start / 9
    for entry in row.get('rankGrowth104', {}).get('magnitudes', []):
        if entry[:2] == [action, path]:
            entry[2:] = [start, start * 2]


def _tooltip(number, slot, row):
    actions = row['skill']
    if number == 1005 or (slot == 11 and not CAPTAIN[number]):
        return
    template = row.get('rankInfoTemplate') or row['info']
    if number == 1086:
        template = template.replace('盾量40%', f'盾量{_percent(actions[0][6])}')
    # Some authored cards use literal ranges. Rebuild those from the actual
    # variant, since two attacks can carry different equipment bonuses.
    ranges = {
        1028: [(0, 4)], 1033: [(1, 3), (2, 1), (3, 1)],
        1097: [(0, 4), (0, 5)], 1098: [(0, 4)], 1119: [(1, 1), (2, 1)],
        1135: [(1, 1), (2, 1)], 1215: [(0, 4), (0, 5)], 1216: [(0, 4), (0, 5)],
    }
    if slot == 10 and number in ranges:
        def span(address):
            i, j = address
            value = actions[i][j]
            return _percent(value) + '至' + _percent(value * 2)
        fields = iter(ranges[number])
        template = re.sub(r'[\d.]+%至[\d.]+%', lambda m: span(next(fields)), template,
                          count=len(ranges[number]))
    if slot == 10 and number == 1011:
        row['rankInfoTemplate'] = template.replace('{linear:95}', '{linear:%g}' % (SHOT/2))
        row['info'] = row['info'].replace('95%物理伤害', _percent(SHOT/200)+'物理伤害', 1)
        return
    if slot == 11:
        # Which literal percentages describe damage, excluding shields, etc.
        indices = {1010: [0], 1029: [0], 1040: [0, 1], 1097: [0],
                   1098: [0], 1117: [0, 1], 1215: [0, 1], 1216: [1]}
        if number in indices:
            mapping = {n: _percent(actions[i][j]) for n, (i,j) in zip(indices[number], CAPTAIN[number])}
            order = iter(range(max(mapping)+1))
            template = re.sub(r'[\d.]+%', lambda m: mapping.get(next(order), m[0]), template, count=max(mapping)+1)
    row['info'] = row['rankInfoTemplate'] = template
    _render_base_info(row)
    if number == 1026:
        row['info'] = row['info'].replace('{rankSum:2:1:4}', _percent(actions[2][1]+actions[2][4]))


def apply_output_tuning(document, *, reworked=False):
    cfg = document['cfg']
    if not reworked and not cfg.get('six_star_balance_105'):
        return
    simple, skills = cfg['system_simple'], cfg['skill']
    changed_normals = set()
    for field, slot, entries in [('skill', 10, NORMAL), ('leader_skill', 11, CAPTAIN)]:
        for number, changes in entries.items():
            if (number in KITS) != reworked:
                continue
            aid = f'A_{number}_6'
            sid = cfg['avatar'][aid]['pl'][slot]
            base = skills[sid]['skill']
            factors = {}
            for address, percent in changes.items():
                old = base
                for i in address:
                    old = old[i]
                # Legacy manual abilities apply the global output scale in hit().
                scale = simple['hero_skill_output_rate_104'] if number in (1129, 1217) else 1
                factors[address] = percent / (200 if slot == 10 else 100) / old / scale
            for key in variants(simple, aid, field, sid):
                row = copy.deepcopy(skills[key])
                # Full replacements (e.g. port bounty hunters) keep their own kit.
                if row['skill'][0][0] != base[0][0]:
                    continue
                if base[0][0] == 'manual_ability' and row['skill'][0][1] != base[0][1]:
                    continue
                for address, factor in factors.items():
                    _scale(row, address, factor)
                if (number, slot) in TIMING:
                    row['pl'][:2] = list(map(min, row['pl'][:2], TIMING[number, slot]))
                if number == 1005:
                    row['pl'][2] = cfg['avatar'][aid]['pl'][9]
                    row['fixedCastRange107'] = True
                if number == 1098 and slot == 10:
                    row['pl'][2] = 1200
                if number == 1086 and slot == 10:
                    # The numeric bond already amplifies the burst as well as the shield.
                    row['skill'][0][6] = round(row['skill'][0][6] / base[0][6] * SHIELD_BURST / 100, 12)
                if number == 1011:
                    # Both native hits use 1.90 * manualFixedScale104, independently of the orange heal.
                    start = SHOT / 380
                    row['manualFixedScale104'] = start
                    row['rankSettingGrowth104']['manualFixedScale104'] = [start, start/9]
                if number == 1129 and slot == 10:
                    row.setdefault('rankDisplayFactors104', {}).update({'0:5': scale, '0:6': scale})
                _tooltip(number, slot, row)
                skills[key] = row
                if slot == 10:
                    changed_normals.add(key)
    if simple.get('abyss_relic_schema'):
        from abyss_relics import bind_relic_skill_variants
        bind_relic_skill_variants(cfg, changed_normals, refresh=True)
    if not reworked:
        passive = skills[cfg['avatar']['A_1124_6']['pl'][13]]
        passive['skill'][0][4:] = [SOLDIER / 100]
        for field in ('info', 'rankInfoTemplate'):
            passive[field] = passive[field].replace('每名造成45%', f'每名造成{SOLDIER}%')
