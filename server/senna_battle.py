"""Senna's basic-hit, ally-assist and eight-shot captain triggers."""


def has_skill(unit, slot, kind):
    actions = (unit.get(slot) or {}).get('skills') or ()
    return bool(actions and actions[0][:2] == ['manual_ability', 'senna_' + kind])


def team(battle, owner):
    return battle.a if battle._team_number(owner) == 1 else battle.b


def ready(owner):
    return owner.get('_senna_shots', 0) >= 8 and has_skill(owner, 'leader_skill', 'dawn')


def try_dawn(battle, owner):
    if owner['hp'] > 0 and ready(owner):
        battle._use_skill_slot(owner, battle.opponents(owner), 'leader_skill', '_skill_cd_leader')


def basic_finished(battle, attacker, target, hit, dealt, *, focus=False):
    if has_skill(attacker, 'skillB', 'soul'):
        if hit:
            attacker['_senna_souls'] = attacker.get('_senna_souls', 0) + 1
        attacker['_senna_shots'] = attacker.get('_senna_shots', 0) + 1
        partner = attacker.get('_senna_heal_partner')
        if partner is not None and hit and dealt > 0:
            for unit in (attacker, partner):
                if unit['hp'] > 0:
                    battle._injured(unit, int(dealt * .8), 4, source=attacker, fixed_recovery=True)
        try_dawn(battle, attacker)
    if not focus:
        assist(battle, attacker, target, hit)


def assist(battle, attacker, target, hit):
    for owner in team(battle, attacker):
        if target['hp'] <= 0:
            break
        if (owner is attacker or owner['hp'] <= 0
                or owner.get('_senna_assisting') or not has_skill(owner, 'skillB', 'soul')
                or battle.state(owner).get('ranged_disarm') or battle._buff(owner, 'camille_wild')):
            continue
        linked = (owner.get('_senna_partner') is attacker and target['line'] == owner['line']
                  and abs(target['pos'] - owner['pos']) <= battle._get_range(owner))
        if not linked:
            if not hit or owner['line'] != attacker['line']:
                continue
            if owner.get('_senna_round') != battle.round_index:
                owner['_senna_round'], owner['_senna_used'] = battle.round_index, 0
            if owner['_senna_used'] >= 2:
                continue
            owner['_senna_used'] += 1
        owner['_senna_assisting'] = True
        owner['_senna_heal_partner'] = attacker if linked else None
        try:
            battle._basic_attack(owner, target)
        finally:
            owner.pop('_senna_assisting')
            owner.pop('_senna_heal_partner')


def cast(battle, owner, kind, action):
    allies = [u for u in team(battle, owner) if u['hp'] > 0]
    foes = battle.opponents(owner)
    attack = battle._get_damage(owner)
    if kind == 'senna_beam':
        lane = [u for u in allies if u['line'] == owner['line']]
        lanes = max(u['line'] for u in (*battle.a, *battle.b)) + 1
        spacing = round(3600 / lanes)
        def distance(unit):
            return (unit['pos'] - owner['pos'])**2 + ((unit['line'] - owner['line']) * spacing)**2
        owner['_senna_partner'] = min((u for u in allies if u is not owner), key=distance, default=None)
        forward = -1 if battle._team_number(owner) == 1 else 1
        for unit in lane:
            if unit is owner or (unit['pos'] - owner['pos']) * forward > 0:
                battle._injured(unit, int(attack * action[4]), 4, source=owner)
        for unit in foes:
            if unit['line'] == owner['line']:
                battle.hit(owner, unit, action[5], 1)
        return True
    if kind != 'senna_dawn' or not ready(owner) or not foes:
        return False
    owner['_senna_shots'] = 0
    battle._remove_all_debuff(owner)
    battle.add_purify_charges(owner, 1)
    amount = int(attack * (125 + 5 * owner.get('_senna_souls', 0)) / 100)
    for unit in allies:
        battle._add_buff(unit, 'shield', 2, amount, source=owner)
    kills = 0
    for foe in foes:
        if foe['hp'] > 0 and battle.hit(owner, foe, 2, 1) and foe['hp'] <= 0:
            kills += 1
    owner['_senna_souls'] = owner.get('_senna_souls', 0) + kills
    return True
