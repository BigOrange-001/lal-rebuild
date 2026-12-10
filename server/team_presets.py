"""Four account-owned roster snapshots; restore assignments without reverting growth."""
from __future__ import annotations

import copy
from inventory_locks import lock_preset_assets
from squad_roster import active_squad, equipment_rows, legacy_squad_equips, mirror_equipment, normalize_team

LIMIT = 4
METHODS = {'user.team_preset_save', 'user.team_preset_load', 'user.team_preset_delete'}


def _slots(roster, profile):
    saved = profile.setdefault('attrs', {}).get('team_presets')
    if saved is None:
        return [None] * LIMIT
    if not isinstance(saved, list) or len(saved) != LIMIT:
        roster._fail('InvalidPreset', '已保存阵容数据异常，请恢复存档后重试。')
    return copy.deepcopy(saved)


def _validate_assignments(roster, profile, team, team_num, squads, dn):
    roster._mutate(profile, 'user.fix_team', {'team': team, 'team_num': team_num, 'dn': dn},
                   restore_legacy_slot=True)
    profile['squad_equips'] = [equipment_rows([]) for _ in range(3)]
    for index, rows in enumerate(squads):
        roster._mutate(profile, 'user.equip_dress', {'data': rows, 'squad_index': index})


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


def mutate(roster, profile, method, params):
    slot = params.get('slot')
    if type(slot) is not int or not 1 <= slot <= LIMIT:
        roster._fail('InvalidPresetSlot', '阵容槽位必须为1至4的整数。')
    saved = _slots(roster, profile)
    index = slot - 1
    if method == 'user.team_preset_delete':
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
            'schema': 2, 'name': f'阵容{slot}',
            'team': candidate['team'], 'team_num': team_num,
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
        heroes = [hid for row in team for hid in row if hid is not None]
        heroes += [hid for hid in bindings.values() if hid is not None]
        equipment = [eqid for rows in squads for row in rows for eqid in row[:6] if eqid is not None]
        relics = [row[6] for rows in squads for row in rows if len(row) == 7 and row[6] is not None]
        if any(not isinstance(hid, str) or hid not in profile.get('avatars', {}) for hid in heroes):
            roster._fail('PresetMissingAssets', '该阵容有英雄已不在背包中，当前配队未改动，请重新保存阵容。')
        if any(not isinstance(eqid, str) or eqid not in profile.get('my_equips', {}) for eqid in equipment):
            roster._fail('PresetMissingAssets', '该阵容有装备已不在背包中，当前配队未改动，请重新保存阵容。')
        if any(not isinstance(iid,str) or iid not in profile.get('abyss_relics',{}) for iid in relics):
            roster._fail('PresetMissingAssets', '该阵容有遗物已不在背包中，当前配队未改动，请重新保存阵容。')
        current_dn = roster._normalize_dn(profile)
        if any(key not in current_dn and hero_id is not None for key, hero_id in bindings.items()):
            roster._fail('InvalidPreset', '该阵容使用了当前未解锁的德诺阵节点，当前配队未改动。')
        # A preset stores hero bindings, never node levels, hero growth or
        # equipment attributes. Newly unlocked nodes become unassigned.
        dn = {key: [node[0], bindings.get(key)] for key, node in current_dn.items()}
        team = copy.deepcopy(team)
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
        _validate_assignments(roster, profile, team, team_num, squads, dn)
        lock_preset_assets(profile, preset)
    else:
        roster._fail('NotImplemented', 'Unknown team preset operation')
    profile.setdefault('attrs', {})['team_presets'] = saved
    return {'team': profile['team'], **mirror_equipment(profile),
            'attrs': profile['attrs'], 'slot': slot}
