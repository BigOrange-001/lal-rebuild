"""Owned formations and the active squad's native equipment view."""
from __future__ import annotations

import copy

from mod_policy import base_aid

SQUADS = 3
POSITIONS = 6
EQUIPMENT_SLOTS = 7


def active_squad(profile):
    index = profile.get('attrs', {}).get('team_num', 0)
    return index if type(index) is int and 0 <= index < SQUADS else 0


def legacy_squad_equips(groups, index):
    squads = [equipment_rows([]) for _ in range(SQUADS)]
    squads[index] = equipment_rows(groups)
    return squads


def equipment_rows(groups):
    groups = groups if isinstance(groups, list) else []
    return [((row if isinstance(row, list) else []) + [None] * EQUIPMENT_SLOTS)[:EQUIPMENT_SLOTS]
            for row in (groups + [None] * POSITIONS)[:POSITIONS]]


def mirror_equipment(profile):
    profile['as_equips'] = copy.deepcopy(profile['squad_equips'][active_squad(profile)])
    return {'as_equips': profile['as_equips'], 'squad_equips': profile['squad_equips']}


def normalize_equipment(profile):
    squads = profile.get('squad_equips')
    active = active_squad(profile)
    if not isinstance(squads, list) or len(squads) != SQUADS:
        squads = legacy_squad_equips(profile.get('as_equips'), active)
    else:
        squads = [equipment_rows(groups) for groups in squads]
    seen = set()
    for index in (active, *(i for i in range(SQUADS) if i != active)):
        for row in squads[index]:
            for slot, item in enumerate(row):
                if not isinstance(item, str) or not item or item in seen:
                    row[slot] = None
                else:
                    seen.add(item)
    profile['squad_equips'] = squads
    mirror_equipment(profile)


def all_equipment_rows(profile):
    squads = profile.get('squad_equips')
    if isinstance(squads, list):
        return [row for group in squads if isinstance(group, list) for row in group]
    legacy = profile.get('as_equips')
    return legacy if isinstance(legacy, list) else []


def squad_equipment(profile, index):
    squads = profile.get('squad_equips')
    return squads[index] if isinstance(squads, list) and index < len(squads) else profile.get('as_equips', [])


def hero_position(profile, iid):
    teams = profile.get('team', [])
    active = active_squad(profile)
    indices = sorted(range(len(teams)), key=lambda index: index != active)
    return next(((index, teams[index].index(iid)) for index in indices if iid in teams[index]), None)


def hero_equipment(profile, iid):
    position = hero_position(profile, iid)
    if position is None:
        return []
    squad, slot = position
    rows = squad_equipment(profile, squad)
    return (rows[slot] or []) if slot < len(rows) else []


def hero_family(config, profile, iid):
    aid = base_aid(config, profile.get('avatars', {}).get(iid, {}).get('aid', iid))
    return aid.rsplit('_', 1)[0]


def ensure_captain(row):
    if not row[0]:
        for slot, member in enumerate(row[1:5], 1):
            if member:
                row[0], row[slot] = member, None
                break


def normalize_team(profile, config, order=None, bindings=None):
    teams = profile.get('team')
    if teams is None:
        return
    teams = teams if isinstance(teams, list) else []
    teams = [(row + [None] * POSITIONS)[:POSITIONS]
             if isinstance(row, list) else [None] * POSITIONS
             for row in (teams + [None] * SQUADS)[:SQUADS]]
    active = active_squad(profile)
    if order is None:
        order = [active, *(i for i in range(SQUADS) if i != active)]
    if bindings is None:
        bindings = profile.get('attrs', {}).get('dn', {})
    bound = set()
    if isinstance(bindings, dict):
        bound.update(node[1] if isinstance(node, list) and len(node) > 1 else node.get('aid')
                     for node in bindings.values() if isinstance(node, dict)
                     or isinstance(node, list) and len(node) > 1)
    seen = set()
    for index in order:
        row = teams[index]
        for slot, iid in enumerate(row):
            family = hero_family(config, profile, iid) if isinstance(iid, str) and iid else None
            if family is None or iid in bound or family in seen:
                row[slot] = None
            else:
                seen.add(family)
        ensure_captain(row)
    profile['team'] = teams
