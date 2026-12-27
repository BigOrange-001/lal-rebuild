"""Trade excess dungeon armor and magic resistance for HP at equal panel power."""
from fractions import Fraction

from campaign_expansion_106 import HP_LIMIT
from panel_balance_106 import EXACT_PANELS, ROLES
from power_balance_104 import POWER_STAT_WEIGHTS


SCHEMA = 'pve-enemy-defense-v1'
ACTIVITIES = frozenset(('tower', 'weekly_dungeon', 'material', 'hero_challenge'))

# The ordinary opening chapters fit entirely in the uncompressed part.
BASE_DEFENSE = 1_100
REFERENCE_POWER = 10_000_000_000
GROWTH_EXPONENT = .64

# Physical / magic growth scales in thousands at the reference power.
# Calibrated for a 100M team with a 100-120k AP carry. The original defense
# still matters, even for two members of the same class in the same wave.
GROWTH = {
    'mobile': (51, 51),
    'artillery': (53, 56),
    'support': (58, 64),
    'skirmisher': (70, 66),
    'battle_mage': (70, 76),
    'juggernaut': (83, 79),
    'tank': (92, 92),
    'armor_tank': (94, 80),
    'health_tank': (81, 88),
    'ranged_minion': (51, 51),
    'melee_minion': (65, 62),
    'siege_minion': (59, 59),
    'super_minion': (78, 74),
}
EXTRA_ROLES = {
    1224: 'artillery', 1807: 'artillery', 1808: 'health_tank', 1809: 'tank', 1810: 'support',
    3001: 'melee_minion', 3002: 'ranged_minion', 3003: 'melee_minion', 3004: 'ranged_minion',
    3005: 'siege_minion', 3006: 'siege_minion', 3007: 'super_minion', 3008: 'super_minion',
}

# Convert in whole lots so rounding never leaks power: 29 defense = 180 HP.
HP_PER_DEFENSE = tuple(Fraction(str(weight)) / Fraction(str(POWER_STAT_WEIGHTS[0]))
                       for weight in POWER_STAT_WEIGHTS[2:4])


def enemy_role(aid):
    """All rarities of a family use its panel role, including exact panel overrides."""
    family = aid.rsplit('_', 1)[0].removeprefix('A_')
    number = int(family) if family.isdigit() else None
    if number in EXACT_PANELS:
        return EXACT_PANELS[number][0]
    return ROLES.get(number, EXTRA_ROLES.get(number, 'skirmisher'))


def rebalance_enemy_rows(rows, recommended_power):
    """Transform one freshly fitted wave once, before it is sent to either battle engine."""
    growth = 1000 * (recommended_power / REFERENCE_POWER) ** GROWTH_EXPONENT
    for row in rows:
        scales = GROWTH[enemy_role(row['aid'])]
        for key, scale, exchange in zip(('de_ph', 'de_ma'), scales, HP_PER_DEFENSE, strict=True):
            excess = row[key] - BASE_DEFENSE
            if excess <= 0:
                continue
            # Ease out of the starting band. Retain x*g/(x+g) of excess x,
            # so both the authored defense and the power curve keep growing.
            value = scale * growth
            g = value * value / (BASE_DEFENSE + value)
            released = excess * excess / (excess + g)
            lots = int(released / exchange.denominator)
            row[key] -= lots * exchange.denominator
            row['hp'] += lots * exchange.numerator
        if row['hp'] > HP_LIMIT:
            raise ValueError('dungeon enemy health exceeds the battle result bound')


def apply_pve_enemy_defense(cfg):
    """Run after every dungeon has been fitted and recommendations are in display units."""
    if cfg.get('pve_enemy_defense') == SCHEMA:
        return

    def adjust(encounter):
        for diff, rows in encounter['enemy_unit_stats_by_diff'].items():
            rebalance_enemy_rows(rows, encounter['recommended_power_by_diff'][diff])

    for stage in cfg['combat_main'].values():
        # The last wave shares its snapshot with the stage itself.
        for wave in stage.get('waves', [stage]):
            adjust(wave)
    for stage in cfg['combat_ploy'].values():
        if stage.get('activity_kind') in ACTIVITIES:
            adjust(stage)
    cfg['pve_enemy_defense'] = SCHEMA
