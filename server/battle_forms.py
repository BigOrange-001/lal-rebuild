"""Per-card battle forms. Saves and battle snapshots contain only a form ID.

The first definition is the default for old saves. Panel rates are applied
exactly once, after equipment and relics. Named mechanics are read from the
current rules by both simulators, never from a submitted formation.
"""

import copy
import hashlib
import json
import re
from pathlib import Path

PANEL_STATS = ('hp', 'ap', 'de_ph', 'de_ma', 'hit', 'flee', 'crit', 'tough')
STONE_COST = (50, 50, 50, 50, 50)
BASE_DESCRIPTION = '生命、攻击力、物防、法防、命中、闪避、暴击和韧性各独立提高10%。'
MEDIA = Path(__file__).resolve().parents[1] / 'config/reconstruction/roster-form-media'


# Tooltips for a companion skill can also describe the altered mechanic.
# Empty values suppress a retired term without changing another card's glossary.
FORM_NOTES = {
    'A_1813_6': ({}, {'飞刃护体': '受到本路敌方英雄的普攻或主动技能伤害时，减免该次伤害的50%，并还击对方，造成360%攻击物伤。每名敌方英雄每回合限1次。'}),
    'A_1814_6': ({}, {'谢幕礼': '对本路生命比例最低的敌方英雄造成320%攻击魔伤。目标每损失1%最大生命，本次伤害提高1%。'}),
    'A_1120_6': ({'登神长阶': ''}, {'登神长阶': ''}),
    'A_1094_6': ({'风暴之眼': '为本路最高攻友军施加护盾。'},
                 {'风暴之眼': '护盾存在期间提高60%攻击力和80%移速。'}),
    'A_1108_6': ({'坚定风采': ''}, {}),
    'A_1144_6': ({}, {'魂契': '契约友军普攻赛娜射程内的目标时，赛娜追加普攻，双方各恢复追击实际伤害150%的生命。'}),
    'A_1808_6': ({}, {'彻底上市': '心之钢满4层后解锁，免疫控制，重击将目标打飞。'}),
    'A_1809_6': ({}, {'创伤': '持续3回合，再次受到雷霆扑咬时刷新。'}),
    'A_1101_6': ({'怒气': '开战获得50点，普攻或受到直接伤害时获得10点，上限100点。'}, {}),
    'A_1206_6': ({'心印': '穿心连射命中叠2枚，普攻与追猎命中各叠1枚，满3枚引爆。'}, {}),
    'A_1219_6': ({'旋风': '普通斩钢积满2层，下次斩钢消耗2层并击飞。'}, {}),
    'A_1222_6': tuple({'超限形态': '叠满5层超能充能时永久开启，净化并获得1次神佑，普攻追射'+rate+'攻击力的真实伤害。'}
                      for rate in ('220%', '56.67%')),
    'A_1054_6': ({}, {'巨龙真身': '怒气达到150点时永久化龙。'}),
    'A_1027_6': ({'超凡邪力': '每层永久提高3%攻击力与180暴击，无叠加上限。'},
                 {'超凡邪力': '每层永久提高10%攻击力与260暴击，无叠加上限。'}),
    'A_1040_6': ({'疗愈': ''}, {}),
    'A_1049_6': ({'霜冻': '自身普攻叠2层，极寒突袭叠4层，满4层消耗并眩晕1回合。'},
                 {'霜冻': '自身与本路友军普攻叠2层，满4层消耗并眩晕2回合。'}),
    'A_1068_6': ({'炽热之焰': '每层附带40%攻击力的灼伤，满3层引爆目标25%最大生命的魔法伤害，至多为自身攻击力的800%。'}, {}),
    'A_1099_6': ({'死亡毒液': '上限6层，每层每回合造成85%攻击力的毒伤。'},
                 {'死亡毒液': '上限6层，每层降低5%物防。'}),
    'A_1114_6': ({}, {'电荷': '施放连锁闪电获得1层，已有2层时再施放便开始引导。'}),
}


def install_icons(cfg):
    manifest = json.loads((MEDIA / 'manifest.json').read_text('utf-8'))
    for hero in cfg['avatar'].values():
        for form in hero.get('battleForms', []):
            if form['icon'].startswith('MOD_FORM_'):
                form['iconSheet'] = manifest['frames'][form['icon']]
    for key in ('builtin_assets_104', 'mod_runtime'):
        cfg[key]['assets'].extend(copy.deepcopy(manifest['assets']))


def builtin_asset(cfg, digest, path):
    for row in cfg.get('builtin_assets_104', {}).get('assets', []):
        if (row.get('packageId') == 'builtin.roster-forms' and row['contentDigest'] == digest
                and row['path'] == path):
            data = (MEDIA / path).read_bytes()
            if hashlib.sha256(data).hexdigest() != row['sha256']:
                raise ValueError('Form texture hash mismatch')
            return data, 'image/png'
    return None


def form_skill(cfg, hero, form, slot):
    """Edit a private definition, not the global skill or a sibling's row."""
    if slot not in (10, 11, 13):
        raise ValueError('Not a hero skill slot')
    sid = hero['pl'][slot]
    overrides = form.setdefault('skillOverrides', {})
    if sid not in overrides:
        overrides[sid] = copy.deepcopy(cfg['skill'][sid])
    return overrides[sid]


def _equip_component(base, row, effect):
    """Apply an affinity only to its original action, or its authored rework."""
    from equipment_bonds_104 import apply_part, part_for_skill
    from skill_balance_overlay import _get
    part = part_for_skill(row, effect)
    old = part['index']
    if not isinstance(old, int) or part.get('passive_extra_105'):
        return apply_part(row, part)

    indices = [old]
    if part is effect and 'formActionIndices' in row:
        # One source action may survive multiple times. Scale each copy, but
        # report a single equipment bonus and never boost its replacement.
        indices = [i for i, source in enumerate(row['formActionIndices']) if source == old]
    applied = False
    for index in indices:
        if index >= len(row['skill']):
            continue
        action = row['skill'][index]
        mapped = part
        if part is effect:
            if old >= len(base['skill']):
                continue
            original = base['skill'][old]
            prefix = 2 if original[0] == 'manual_ability' else 1
            if action[:prefix] != original[:prefix]:
                continue
            mapped = dict(part, index=index, signature=[a[0] for a in row['skill'][:index+1]])
        try:
            values = [_get(action, path) for path in (part['path'], *part.get('extra_paths', ()))]
        except (IndexError, TypeError, KeyError):
            continue
        if all(type(v) in (int, float) and v > 0 for v in values):
            if apply_part(row, mapped):
                applied = True
    return applied


def _equipment_forms(cfg, hero, form):
    from bonds_104 import extend_action_metadata
    from equipment_bonds_104 import append_effect, part_for_skill
    aid = hero['id']
    simple = cfg['system_simple']
    variants = simple.get('equipment_skill_variants_104', {}).get(aid, {})
    definitions = simple.get('equipment_bonds_104', {}).get(aid, [])
    overrides = form.get('skillOverrides', {})
    for source, private in list(overrides.items()):
        base = cfg['skill'][source]
        slot = hero['pl'].index(source)
        if private.get('rankManualDisplay104') and not private.get('rankGrowth104'):
            private['rankGrowth104'] = dict(slot=slot, magnitudes=[])
        slot_name = {10: 'normal', 11: 'captain', 13: 'passive'}[slot]
        for key, sid in variants.get(source, {}).items():
            equipment = key.split('|')
            row = copy.deepcopy(private)
            row['equipment_base_action_count_104'] = len(row['skill'])
            bonus = 0
            for effect in definitions:
                if effect['equipment'] not in equipment or effect.get('slot', 'normal') != slot_name:
                    continue
                if effect['kind'] == 'exclusive':
                    append_effect(row, effect)
                elif effect['kind'] == 'ordinary' and _equip_component(base, row, effect):
                    effect = part_for_skill(row, effect)
                else:
                    continue
                bonus += effect.get('power_budget', .12)
                if not effect.get('passive_extra_105'):
                    description = effect['info']
                    if row['name'] not in effect.get('reworks', {}):
                        description = effect['name']+'：'+description
                    row.setdefault('equipment_notes_104', []).append('装备·'+description)
            extend_action_metadata(row)
            row.update(id=sid, equipment_bonds_104=equipment, equipment_output_rate_104=1,
                       equipment_source_skill_104=cfg['skill'][sid].get('equipment_source_skill_104', source),
                       bond_power_rate_104=private.get('bond_power_rate_104', 1) * (1+bonus))
            for policy in ('manualClonePolicy', 'manualSummonPolicy'):
                if row.get(policy):
                    row[policy]['skillId'] = sid
            overrides[sid] = row


def install(cfg):
    from form_group_a import configure as guard
    from form_group_b import configure as damage
    from form_group_c import configure as systems
    roster_forms(cfg, {'a': guard, 'b': damage, 'c': systems})
    install_icons(cfg)


# Keep plain fallback copy for clients without live form previews. Each
# binding names the action and operand, never a search for a matching number.
_FORM_VALUE = re.compile(r'\{((?:rank|passive|rankSum|flat|linear|part|wave):[\w.:]+)\|([\d.]+%?)\}')


def roster_forms(cfg, groups):
    """Called after all skill, rank and bond overlays, with the shipped roster."""
    from yone_bonds_105 import compose_form_variants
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
                             icon=f'MOD_FORM_{aid}_{i}', description=_FORM_VALUE.sub(r'\2', body),
                             terms=[word for word in terms if word in body]))
            if _FORM_VALUE.search(body):
                rows[-1]['descriptionTemplate'] = _FORM_VALUE.sub(r'{\1}', body)
        rows[0]['stats'] = dict.fromkeys(PANEL_STATS, .10)
        register_forms(hero, rows)
        groups[group](cfg, hero, rows)
        for i, form in enumerate(rows[1:]):
            notes = FORM_NOTES.get(aid, ({}, {}))[i]
            if notes:
                form['termNotes'] = notes
            _equipment_forms(cfg, hero, form)
            compose_form_variants(cfg, hero, form)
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
