"""Eight account-owned roster snapshots; restore assignments without reverting growth."""
from __future__ import annotations

import copy
from battle_forms import selected_form, is_unlocked, owned_form
from mod_policy import hero_available, runtime
from inventory_locks import lock_preset_assets
from squad_roster import ensure_captain, active_squad, equipment_rows, legacy_squad_equips, mirror_equipment, normalize_team

LIMIT = 8
METHODS = {'user.team_preset_save', 'user.team_preset_load', 'user.team_preset_delete', 'user.team_preset_rename'}


def _slots(roster, profile):
    saved = profile.setdefault('attrs', {}).get('team_presets')
    if saved is None:
        return [None] * LIMIT
    if not isinstance(saved, list) or len(saved) not in (4, LIMIT):
        roster._fail('InvalidPreset', '已保存阵容数据异常，请恢复存档后重试。')
    return copy.deepcopy(saved) + [None] * (LIMIT - len(saved))


def _name(roster, name, slot):
    if not isinstance(name, str):
        roster._fail('InvalidPresetName', '请输入阵容名称。')
    name = ''.join(name.splitlines()).strip()
    if len(name) > 10:
        roster._fail('InvalidPresetName', '阵容名称最多 10 个字。')
    return name or f'阵容{slot}'


def _validate_assignments(roster, profile, team, team_num, squads, dn):
    roster._mutate(profile, 'user.fix_team', {'team': team, 'team_num': team_num, 'dn': dn},
                   restore_legacy_slot=True)
    profile['squad_equips'] = [equipment_rows([]) for _ in range(3)]
    for index, rows in enumerate(squads):
        roster._mutate(profile, 'user.equip_dress', {'data': rows, 'squad_index': index})


def _form_cards(roster, profile):
    # Use validated assignments, including supports and the current destiny
    # bindings. A missing captain can move a card to a different slot.
    ids = [hid for row in profile['team'] for hid in row if hid]
    ids.extend(node[1] for node in profile['attrs']['dn'].values() if node[1])
    for hid in ids:
        card = profile['avatars'][hid]
        template = roster.heroes.get(card.get('aid', hid).split('|')[0], {})
        if template.get('battleForms'):
            yield hid, card, template


def _preview(roster, profile, team):
    result = []
    for position, hero_id in enumerate(team[:5]):
        if hero_id is None:
            result.append(None)
            continue
        hero = profile['avatars'][hero_id]
        aid = hero.get('aid', hero_id).split('|')[0]
        result.append({'id': hero_id, 'aid': aid, 'leader': position == 0,
                       'name': roster.heroes.get(aid, {}).get('name', aid)})
    return result


def promote_card(roster, profile, old_id, new_id):
    """Upgrade just this instance, including offline slots with other missing cards."""
    presets = profile.get('attrs', {}).get('team_presets')
    aid = new_id.split('|')[0]
    for preset in presets if isinstance(presets, list) else []:
        if not isinstance(preset, dict):
            continue
        for team in preset.get('team') or []:
            if isinstance(team, list) and old_id in team:
                team[team.index(old_id)] = new_id
        bindings = preset.get('dn_bindings')
        if isinstance(bindings, dict):
            for key, bound in bindings.items():
                if bound == old_id:
                    bindings[key] = new_id
        forms = preset.get('battle_forms')
        if isinstance(forms, dict) and old_id in forms:
            forms[new_id] = forms.pop(old_id)
        previews = preset.get('preview_squads')
        for row in [preset.get('preview'), *(previews if isinstance(previews, list) else [])]:
            if isinstance(row, list):
                for member in row:
                    if isinstance(member, dict) and member.get('id') == old_id:
                        member.update(id=new_id, aid=aid, name=roster.heroes.get(aid, {}).get('name', aid))


def mutate(roster, profile, method, params):
    slot = params.get('slot')
    if type(slot) is not int or not 1 <= slot <= LIMIT:
        roster._fail('InvalidPresetSlot', '阵容槽位必须为1至8的整数。')
    saved = _slots(roster, profile)
    index = slot - 1
    missing = dict(missing_heroes=0, missing_equips=0, missing_relics=0)
    if method == 'user.team_preset_rename':
        if not isinstance(saved[index], dict):
            roster._fail('EmptyPreset', '该槽位还没有保存阵容。')
        saved[index]['name'] = _name(roster, params.get('name', ''), slot)
    elif method == 'user.team_preset_delete':
        saved[index] = None
    elif method == 'user.team_preset_save':
        # Capture only the authenticated account's committed state. Submitted
        # team/equipment data is never accepted as a substitute for ownership.
        candidate = copy.deepcopy(profile)
        roster._team_response(candidate)
        dn = copy.deepcopy(roster._normalize_dn(candidate))
        team_num = active_squad(candidate)
        squads = copy.deepcopy(candidate['squad_equips'])
        _validate_assignments(roster, candidate, candidate['team'], team_num, squads, dn)
        if not any(candidate['team'][0][:5]) and not any(candidate['team'][team_num][:5]):
            roster._fail('EmptyPresetTeam', '请先在 A 队或当前分队上阵英雄，再保存阵容。')
        previews = [_preview(roster, candidate, team) for team in candidate['team']]
        saved[index] = {
            'schema': 2, 'name': _name(roster, params.get('name', (saved[index] or {}).get('name', '')), slot),
            'team': candidate['team'], 'team_num': team_num,
            # Record even an implicit default, so switching back restores it.
            'battle_forms': {hid: owned_form(template, card)['id']
                             for hid, card, template in _form_cards(roster, candidate)},
            **mirror_equipment(candidate),
            'dn_bindings': {key: node[1] for key, node in dn.items()},
            'preview': previews[0], 'preview_squads': previews, 'saved_at': roster.store.clock.now(),
        }
        lock_preset_assets(profile, saved[index])
    elif method == 'user.team_preset_load':
        preset = saved[index]
        if not isinstance(preset, dict) or preset.get('schema') not in (1, 2):
            roster._fail('EmptyPreset', '该槽位还没有保存阵容。')
        team, bindings = preset.get('team'), preset.get('dn_bindings')
        team_num = active_squad({'attrs': preset})
        legacy = preset['schema'] == 1
        squads = [preset.get('as_equips')] if legacy else preset.get('squad_equips')
        if (not isinstance(team, list) or len(team) != 3
                or any(not isinstance(row, list) or len(row) != 6 for row in team)
                or not isinstance(squads, list) or len(squads) != (1 if legacy else 3)
                or any(not isinstance(rows, list) or len(rows) != 6
                       or any(not isinstance(row, list) or len(row) not in (6, 7) for row in rows)
                       for rows in squads)
                or not isinstance(bindings, dict)):
            roster._fail('InvalidPreset', '该阵容数据异常，请重新保存。')
        team, squads = copy.deepcopy((team, squads))
        current_dn = roster._normalize_dn(profile)

        def available(hid):
            hero = profile['avatars'].get(hid) if isinstance(hid, str) else None
            if hero is not None and (not runtime(roster.full_config)
                                     or hero_available(roster.full_config, hero.get('aid', hid))):
                return hid
            if hid is not None:
                missing['missing_heroes'] += 1
            return None

        dn = {key: [node[0], available(bindings.get(key))] for key, node in current_dn.items()}
        missing['missing_heroes'] += sum(1 for key, hid in bindings.items() if hid and key not in current_dn)
        team = [[available(hid) for hid in row] for row in team]
        original = copy.deepcopy(team)
        if legacy:
            projection = {**profile, 'team': team}
            normalize_team(projection, roster.full_config, order=range(3), bindings=dn)
            team = projection['team']
            rows = squads[0]
            old_slots = profile['squad_equips'][team_num]
            # Pre-relic presets had no seventh column. Keep relics already
            # assigned to that squad when the saved format lacked the slot.
            rows = [row + [old_slots[i][6]] if len(row) == 6 else row
                    for i, row in enumerate(rows)]
            squads = legacy_squad_equips(rows, team_num)
        if not any(any(row[:5]) for row in team):
            roster._fail('PresetMissingAssets', '该预设中的上阵英雄均不在背包中，无法载入。')
        for si, row in enumerate(team):
            ensure_captain(row)
            rows = squads[si]
            for items in rows:
                for col, iid in enumerate(items):
                    relic = col == 6
                    inventory = profile.get('abyss_relics' if relic else 'my_equips', {})
                    if iid is not None and (not isinstance(iid, str) or iid not in inventory):
                        missing['missing_relics' if relic else 'missing_equips'] += 1
                        items[col] = None
            # A promoted captain takes their own gear along.
            squads[si] = [rows[original[si].index(hid)] if hid else [None] * 7 for hid in row]
        if not team[team_num][0]:
            team_num = next(i for i, row in enumerate(team) if row[0])
        _validate_assignments(roster, profile, team, team_num, squads, dn)
        # Older snapshots and retired form IDs leave the card as it is.
        forms = preset.get('battle_forms')
        if isinstance(forms, dict):
            for hid, card, template in _form_cards(roster, profile):
                form = selected_form(template, forms.get(hid), default=False)
                if is_unlocked(card, form):
                    card['battle_form'] = form['id']
        lock_preset_assets(profile, {'team': team, 'squad_equips': squads,
                                     'dn_bindings': {key: node[1] for key, node in dn.items()}})
    else:
        roster._fail('NotImplemented', 'Unknown team preset operation')
    profile.setdefault('attrs', {})['team_presets'] = saved
    return {'team': profile['team'], **mirror_equipment(profile),
            'attrs': profile['attrs'], 'slot': slot, 'missing': missing}
