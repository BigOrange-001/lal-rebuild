"""Per-card battle forms. Saves and battle snapshots contain only a form ID.

The first definition is the default for old saves. Panel rates are applied
exactly once, after equipment and relics. Named mechanics are read from the
current rules by both simulators, never from a submitted formation.
"""

import copy
import json
from pathlib import Path

PANEL_STATS = ('hp', 'ap', 'de_ph', 'de_ma', 'hit', 'flee', 'crit', 'tough')
STONE_COST = (50, 50, 50, 50, 50)
BASE_DESCRIPTION = '生命、攻击力、物防、法防、命中、闪避、暴击和韧性各独立提高10%。'


def form_skill(cfg, hero, form, slot):
    """Edit a private definition, not the global skill or a sibling's row."""
    if slot not in (10, 11, 13):
        raise ValueError('Not a hero skill slot')
    sid = hero['pl'][slot]
    overrides = form.setdefault('skillOverrides', {})
    if sid not in overrides:
        overrides[sid] = copy.deepcopy(cfg['skill'][sid])
    return overrides[sid]


def roster_forms(cfg, groups):
    """Called after all skill, rank and bond overlays, with the shipped roster."""
    cards = json.loads(Path(__file__).with_name('roster_forms.json').read_text('utf-8'))
    for aid, (group, name, balanced, first, second) in cards.items():
        hero = cfg['avatar'][aid]
        if hero['id'] != aid or hero.get('battleForms'):
            raise ValueError(f'Invalid or duplicate battle form hero: {aid} {name}')
        terms = [cfg['skill'][sid]['name'] for sid in hero['pl'][10:14]
                 if isinstance(sid, str) and sid in cfg['skill']]
        rows = []
        for i, (title, body) in enumerate(((balanced, BASE_DESCRIPTION), first, second)):
            rows.append(dict(id=('balanced', 'spec1', 'spec2')[i], name=title,
                             icon=f'MOD_FORM_{aid}_{i}', description=body,
                             terms=[word for word in terms if word in body]))
        rows[0]['stats'] = dict.fromkeys(PANEL_STATS, .10)
        register_forms(hero, rows)
        if group in groups:
            groups[group](cfg, hero, rows)
    for hero in cfg['avatar'].values():
        for form in hero.get('battleForms', [])[1:]:
            form['stoneCost'] = list(STONE_COST)


def override_row(config, form, sid):
    overrides = (form or {}).get('skillOverrides', {})
    row = overrides.get(sid)
    if overrides and not row:
        relic = config.get('skill', {}).get(sid) or {}
        source = relic.get('relic_source_skill')
        if source in overrides:
            row = dict(overrides[source], id=sid, abyss_relic_A=relic['abyss_relic_A'],
                       equipment_source_skill_104=relic['equipment_source_skill_104'])
            for key in ('manualSummonPolicy', 'manualClonePolicy'):
                if row.get(key) and row[key].get('skillId') == source:
                    row[key] = dict(row[key], skillId=sid)
    return row


def form_snapshot(config, form, sid, level=1):
    from native_skill_snapshot import _native_skill_snapshot
    row = override_row(config, form, sid)
    if row:
        return _native_skill_snapshot({'skill': {sid: row}}, sid, level)
    return _native_skill_snapshot(config, sid, level)


def is_unlocked(card, form):
    learned = card.get('unlocked_forms')
    return bool(form and (not form.get('stoneCost') or
                          (isinstance(learned, list) and form['id'] in learned)))


def owned_form(template, card):
    row = selected_form(template, card.get('battle_form'))
    return row if is_unlocked(card, row) else selected_form(template, None)


def choose_form(profile, card, row, confirm, fail):
    """Must run inside the same profile transaction as the card selection."""
    if not is_unlocked(card, row):
        if confirm is not True:
            fail('FormLocked', '请先确认消耗天赋石解锁该形态。')
        stones = profile.get('attrs', {}).get('sp')
        costs = row['stoneCost']
        if (not isinstance(stones, list) or len(stones) < len(costs) or
                any(type(stones[i]) is not int or stones[i] < n for i, n in enumerate(costs))):
            fail('InsufficientResource', '天赋石不足，前五种天赋石各需50个。')
        for i, n in enumerate(costs):
            stones[i] -= n
        card.setdefault('unlocked_forms', []).append(row['id'])
    card['battle_form'] = row['id']


def battle_rows(config, units):
    """Keep the runtime lookup private. Two copies can equip the same skill."""
    result = {}
    for unit in units:
        template = config.get('avatar', {}).get(unit.get('aid'), {})
        form = selected_form(template, unit.get('battle_form'))
        if not form or not form.get('skillOverrides'):
            continue
        for key in ('skill', 'leader_skill', 'skillB'):
            snapshot = unit.get(key)
            if not isinstance(snapshot, dict):
                continue
            row = override_row(config, form, snapshot.get('skid'))
            if row:
                # A fixture can reuse one snapshot for two different units.
                unit[key] = snapshot.copy()
                result[id(unit[key])] = (unit[key], row)
    return result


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
