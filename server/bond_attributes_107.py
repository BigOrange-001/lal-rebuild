"""Attribute budgets shared by roster bonds and personal equipment affinities."""

# Defense is one choice. Its two resistances protect against different attacks.
PRIMARY = {2: .28, 3: .40, 4: .52, 5: .64}
# Columns are the number of selected secondary attributes, not the hero's star rating.
SECONDARY = {
    2: (.50, .35, .25, .20),
    3: (.70, .50, .40, .30),
    4: (.95, .70, .50, .40),
    5: (1.20, .90, .65, .50),
}
SECONDARY_KEYS = {'hit', 'flee', 'crit', 'tough'}


def rates(size, *attributes):
    selected = set(attributes)
    if not attributes or len(selected) != len(attributes):
        raise ValueError(f'Invalid attribute selection: {attributes}')
    if selected <= SECONDARY_KEYS:
        return dict.fromkeys(attributes, SECONDARY[size][len(attributes) - 1])
    if not selected <= {'hp', 'ap', 'defense'}:
        raise ValueError(f'Unknown or mixed attribute group: {attributes}')
    share = PRIMARY[size] / len(attributes)
    return {key: share for attr in attributes
            for key in (('de_ph', 'de_ma') if attr == 'defense' else (attr,))}


LABELS = {'hp': '生命上限', 'ap': '攻击力', 'defense': '物防和法防',
          'flee': '闪避', 'tough': '韧性', 'crit': '暴击', 'hit': '命中'}


def equipment_stats(item_name, *attributes):
    """One personal stat affinity uses the same budget as a two-member team."""
    stats = rates(2, *attributes)
    rate = next(iter(stats.values()))
    label = '、'.join(LABELS[attr] for attr in attributes)
    each = '各' if len(stats) > 1 else ''
    return dict(kind='stats', stats=stats,
                info=f'本人穿戴{item_name}时，{label}{each}提高{rate:.0%}。')
