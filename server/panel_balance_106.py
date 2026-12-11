"""Role-normalized level-one panels for the 131 playable orange heroes."""

from power_balance_104 import POWER_STAT_WEIGHTS
from skin_reworks import RANGES as SKIN_REWORK_RANGES


PANELS = {
    'mobile': (13200, 2320, 820, 820),
    'artillery': (14800, 2480, 900, 960),
    'support': (16500, 1750, 920, 1040),
    'skirmisher': (17500, 2120, 1120, 1060),
    'battle_mage': (20500, 2020, 1220, 1280),
    'juggernaut': (23500, 1920, 1380, 1300),
    'tank': (25500, 1580, 1600, 1600),
    'armor_tank': (24800, 1580, 1850, 1320),
    'health_tank': (27800, 1550, 1420, 1680),
}

HEROES = {
    'mobile': (1002, 1021, 1025, 1030, 1052, 1053, 1078, 1082, 1083, 1097, 1105, 1115,
               1127, 1136, 1142, 1202, 1206, 1209, 1211, 1213, 1222, 1223, 1309, 1310, 1801, 1806),
    'artillery': (1011, 1014, 1016, 1022, 1027, 1029, 1040, 1060, 1063, 1068, 1071, 1081, 1096,
                  1098, 1099, 1114, 1117, 1120, 1125, 1126, 1207, 1214, 1216, 1217, 1221, 1226, 1311),
    'support': (1004, 1006, 1032, 1045, 1094, 1095, 1131, 1139, 1212, 1227, 1228, 1804),
    'skirmisher': (1008, 1010, 1012, 1015, 1023, 1024, 1026, 1028, 1033, 1036, 1041, 1056, 1086,
                   1119, 1123, 1128, 1129, 1130, 1132, 1134, 1135, 1140, 1208, 1210, 1215, 1219, 1802, 1803, 1805),
    'battle_mage': (1003, 1079, 1103, 1109, 1124, 1133, 1203, 1218, 1998),
    'juggernaut': (1001, 1005, 1007, 1009, 1017, 1019, 1054, 1101, 1113, 1137, 1143, 1201, 1225),
    'tank': (1013, 1018, 1020, 1085, 1093, 1106, 1108, 1138, 1204),
    'armor_tank': (1077, 1090),
    'health_tank': (1049, 1073, 1074, 1112, 1205),
}
ROLES = {number: role for role, members in HEROES.items() for number in members}

REACH = {
    1103: 1000, 1206: 3000,
    1027: 750, 1052: 350, 1071: 750, 1079: 700, 1081: 800, 1082: 700, 1083: 750,
    1093: 350, 1096: 700, 1097: 350, 1099: 750, 1105: 650, 1109: 700,
    1124: 700, 1134: 350, 1136: 700, 1142: 700, 1222: 750,
}
# The form, shotgun, sniper and special-mode kits define their own reach.
SPECIAL_REACH = frozenset((1025, 1036, 1041, 1053, 1120, 1123, 1225, 1801, 1802, 1804, 1805, 1806))
MELEE = frozenset((1005, 1056, 1086, 1140, 1208, 1215))
SLOTS = (0, 2, 4, 6)

# Kits that repeatedly create space, punish an approach, or gain damage at range.
KITING_FAMILIES = frozenset((
    1021, 1022, 1025, 1041, 1052, 1053, 1081, 1082, 1083, 1094,
    1099, 1105, 1115, 1123, 1124, 1127, 1128, 1132, 1136, 1142,
    1206, 1210, 1211, 1222, 1223,
))
# Extended attack reach also occurs on kits built to dive into the front line.
FRONTLINE_FAMILIES = frozenset((1802, 1805, 1806))


def apply_action_types(cfg):
    avatars = cfg['avatar']
    playable = ROLES.keys() | {1807, 1808, 1809}
    cfg['msg']['20166'] = '勇猛型|策略型|坚守型|狡诈型'
    for row in avatars.values():
        family, _, star = row['id'].rpartition('_')
        orange = avatars.get(family + '_6')
        if not orange or not family.startswith('A_') or not star.isdigit():
            continue
        number = family[2:]
        if not number.isdigit() or int(number) not in playable:
            continue
        number = int(number)
        if number == 1218 and row['pl'][8] == 0:
            # Stand's native combat rules also change enemy targeting and victory checks.
            # This hero fights normally from a fixed position.
            row['displayActionType'] = 3
        if number in KITING_FAMILIES:
            action = 4
        elif number in FRONTLINE_FAMILIES or orange['pl'][9] < 500:
            action = 1
        else:
            action = 2
        row['tl'][1] = action


def _weight(values):
    return sum(value * weight for value, weight in zip(values, POWER_STAT_WEIGHTS, strict=True))


def blend_panel(template, original, premium=1):
    scale = _weight(template) / _weight(original)
    authored = [min(1.35*base, max(.65*base, value*scale))
                for base, value in zip(template, original, strict=True)]
    # Restore the role budget after clamping. Move each attribute through
    # the same fraction of its remaining headroom so bounds remain intact.
    delta = _weight(template) - _weight(authored)
    bounds = [base*(1.35 if delta > 0 else .65) for base in template]
    room = [bound-value for bound, value in zip(bounds, authored, strict=True)]
    fraction = delta / _weight(room) if delta else 0
    return tuple(round((.7*base+.3*(value+fraction*headroom))*premium, 6)
                 for base, value, headroom in zip(template, authored, room, strict=True))


EXACT_PANELS = {
    1053: ('juggernaut', (22500, 2150, 1480, 1420)),
    1086: ('battle_mage', (21500, 1880, 1420, 1450)),
    1811: ('skirmisher', (17500, 2329, 1120, 1060)),
}


def apply_panel_balance(document, authored_avatars):
    cfg = document['cfg']
    if cfg.get('panel_balance_106'):
        return
    abandoned = set(cfg['system_simple']['abandoned_hero_families_105'])
    applied = {}
    for aid, row in cfg['avatar'].items():
        if not aid.startswith('A_1') or not aid.endswith('_6') or aid[:-2] in abandoned:
            continue
        number = int(aid[2:-2])
        role = ROLES.get(number)
        exact = EXACT_PANELS.get(number)
        if exact:
            role = exact[0]
        if not role or row.get('modUnitType') == 'summon':
            continue
        panel = row['pl']
        original = authored_avatars.get(aid, panel)
        skin = (1201 <= number <= 1228 and number != 1205) or 1309 <= number <= 1311 or 1801 <= number <= 1806
        values = exact[1] if exact else blend_panel(PANELS[role], tuple(original[i] for i in SLOTS), 1.03 if skin else 1)
        for i, value in zip(SLOTS, values, strict=True):
            panel[i:i+2] = [value, round(value/24.5, 9)]
        if number == 1811:
            panel[9] = 520
        elif number in SKIN_REWORK_RANGES:
            panel[9] = SKIN_REWORK_RANGES[number]
        elif number in REACH:
            panel[9] = REACH[number]
        elif number not in SPECIAL_REACH and (number in MELEE or role in ('juggernaut', 'tank', 'armor_tank', 'health_tank')):
            panel[9] = 350
        elif number not in SPECIAL_REACH and panel[9] >= 500:
            panel[9] = min(750 if role in ('support', 'battle_mage') else 800, max(700, panel[9]))
        if number not in SPECIAL_REACH:
            row['ranged_skill'] = panel[9] >= 500
        applied[aid] = role
    cfg['panel_balance_106'] = applied
