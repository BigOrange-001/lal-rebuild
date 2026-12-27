"""Per-card battle forms. Saves and battle snapshots contain only a form ID.

The first definition is the default for old saves. Panel rates are applied
exactly once, after equipment and relics. Named mechanics are read from the
current rules by both simulators, never from a submitted formation.
"""

PANEL_STATS = ('hp', 'ap', 'de_ph', 'de_ma', 'hit', 'flee', 'crit', 'tough')


def register_forms(hero, forms):
    if len(forms) != 3 or len({row['id'] for row in forms}) != 3:
        raise ValueError('A hero needs three distinct battle forms')
    for row in forms:
        if not all(isinstance(row.get(k), str) and row[k] for k in ('id', 'name', 'icon', 'description')):
            raise ValueError('Incomplete battle form')
        if set(row.get('stats', {})).difference(PANEL_STATS):
            raise ValueError('Unknown battle form stat')
    hero['battleForms'] = forms


def selected_form(hero, form_id, *, default=True):
    rows = hero.get('battleForms')
    if not rows:
        return None
    return next((row for row in rows if row['id'] == form_id), rows[0] if default else None)


def apply_panel(hero, form_id, stats):
    """Accept either roster fields or the native new_4attrs snapshot layout."""
    row = selected_form(hero, form_id)
    if not row:
        return
    stats['battle_form'] = row['id']
    # base_unit can borrow the nested map from an origin snapshot. A second
    # projection of that snapshot must see the same unmodified input.
    if row.get('stats') and 'new_4attrs' in stats:
        stats['new_4attrs'] = dict(stats['new_4attrs'])
    for key, rate in row.get('stats', {}).items():
        fields = stats.get('new_4attrs', stats) if key in ('hit', 'flee', 'crit', 'tough') else stats
        fields[key] = int(fields.get(key, 0) * (1 + rate))
        if key == 'hp' and 'hp_max' in stats:
            stats['hp_max'] = int(stats['hp_max'] * (1 + rate))


def effect(config, unit, key):
    hero = config.get('avatar', {}).get(unit['aid'], {})
    row = selected_form(hero, unit.get('battle_form'))
    return (row or {}).get('effects', {}).get(key, {})
