"""Battle mechanics shared by the December six-star skill definitions."""
from form_group_c import form_c
from skill_effects import passive_effect
from copy import deepcopy

# Setup information follows the victim. Ownership, current buffs and captain
# abilities belong to the new summon and are initialized by the battle engine.
BUILD_FIELDS = ('skill', 'skillB', 'slv', 'range', 'speed', 'tpl')




def coefficient(skill, index, fallback):
    """Older serialized skills may predate the bond operands."""
    action = skill['skills'][0]
    return action[index] if len(action)>index else fallback


def cast(battle, owner, kind, skill):
    foes = battle.opponents(owner)
    lane = [u for u in foes if u['line'] == owner['line']]
    ratio = lambda u: u['hp'] / u['hp_max']
    if kind == 'dec_zed_n':
        if not lane:
            return False
        shadow = None
        if not owner.get('morde_ghost'):
            shadow = battle._spawn_summon(owner, 'A_2904004_6', 1 if form_c(owner)==2 else .5,
                                          (6, 2, 8)[form_c(owner)], spawn_distance=0)
        if shadow:
            shadow.update(skill=None, book_skill=None, leader_skill=None, skillB=deepcopy(owner['skillB']))
            shadow['pos'] = owner['pos']
            battle.state(shadow)['zed_owner'] = owner
        if form_c(owner)!=1: battle._check_move(owner, False, 400)
        for shooter in [owner] + shadows(battle, owner):
            targets = [u for u in battle.opponents(owner) if u['line'] == owner['line']]
            if not targets or shooter['line'] != owner['line']:
                continue
            target = min(targets, key=ratio)
            with battle.context(shooter, 'active'):
                damage = skill['skills'][0][4]
                battle._native_damage(shooter, target, damage, 1)
                if battle._ability_last_hit:
                    state = battle.state(target)
                    state['zed_marks'] = min(15, state.get('zed_marks', 0) + (2 if form_c(owner)==1 else 1))
                for secondary in [] if form_c(owner)==1 else targets:
                    if secondary is not target and secondary['hp'] > 0:
                        battle._native_damage(shooter, secondary, damage * coefficient(skill,5,.5), 1)
        return True
    if kind == 'dec_zed_c':
        hits = [(u, battle.state(u).pop('zed_marks', 0)) for u in foes]
        for target, stacks in hits:
            if stacks:
                battle._native_damage(owner, target, battle._true_skill_coefficient(stacks * coefficient(skill,4,1)), 3, no_crit=True)
        return any(n for _, n in hits)
    if kind == 'dec_morde_n':
        absorbed = 0
        for target in lane:
            hp = target['hp']
            battle._native_damage(owner, target, battle._true_skill_coefficient(skill['skills'][0][4]), 3)
            absorbed += max(0, hp - max(0, target['hp']))
        if absorbed:
            battle._add_buff(owner, 'shield', 2, absorbed, source=owner)
        return bool(lane)
    if kind == 'dec_morde_c':
        heroes = [u for u in foes if battle.hero(u)]
        if not heroes:
            return False
        target = min(heroes, key=ratio)
        state = battle.state(target)
        claim = state.get('morde_claim')
        if not claim or state['serial'] > claim[1] or claim[0] is owner:
            state['morde_claim'] = (owner, state['serial'] + 3)
        battle._native_damage(owner, target, battle._true_skill_coefficient(coefficient(skill,4,5)), 3)
        return True
    return False


def shadows(battle, owner):
    return [u for u in owner['_team'] if u['hp'] > 0 and battle.state(u).get('zed_owner') is owner]


def rescue(battle, owner):
    if not owner.get('leader') or not any(a[:2] == ['manual_ability','dec_zed_c'] for a in (owner.get('leader_skill') or {}).get('skills', [])):
        return
    state = battle.state(owner)
    if state.get('shadow_rescue_round') == battle.round_index:
        return
    live = shadows(battle, owner)
    if not live:
        return
    shadow = min(live, key=lambda u: u['hp']/u['hp_max'])
    state['shadow_rescue_round'] = battle.round_index
    lane, pos = owner['line'], owner['pos']
    shadow_pos = shadow['pos']
    battle._reline(owner, shadow['line'], shadow_pos, forced=True)
    battle._reline(shadow, lane, pos, forced=True)
    owner['pos'], shadow['pos'] = shadow_pos, pos
    battle._remove_all_debuff(owner)
    owner['hp'] = max(1, owner['hp_max']//2)
    battle._add_buff(owner, 'steel', 1, 1, source=owner)


def after_damage(battle, source, target, lost, kind, ctx):
    if not source or battle._team_number(source) == battle._team_number(target):
        return
    if lost and passive_effect(source) == 'six_next_baron_p' and form_c(source)!=2 and not source.get('morde_ghost') and battle._buff(target, 'curse'):
        battle.state(source).setdefault('baron_entry_hp',source['hp_max'])
        steal = min(target['hp_max']-1, target['hp_max']//(10 if form_c(source)==1 else 20))
        target['hp_max'] -= steal
        target['hp'] = min(target['hp'], target['hp_max'])
        source['hp_max'] += steal
        if source['hp'] > 0:
            source['hp'] += steal
    if kind in (1,2,3) and ctx and ctx['kind'] in ('basic','active') and target['hp'] > 0 and passive_effect(source) == 'dec_zed_p':
        for key in ('poison', 'burn'):
            dot = battle._buff(source, key)
            if dot:
                battle._add_buff(target, key, dot.round, dot.value, source, dot.poison_hp_rate_104)
        for key, dot in tuple((source.get('_manual_dots') or {}).items()):
            if dot['kind'] not in ('burn','poison'):
                continue
            # Some effects use a (skill, caster) tuple instead of a string id.
            origin = key.split(':', 2)[-1] if isinstance(key, str) and key.startswith('zed:') else key
            copied = f"zed:{dot['kind']}:{origin}"
            if battle._add_manual_skill_dot(target,copied,dot['kind'],dot['apTick'],dot['hpMaxFraction'],
                                            dot['round'],source,dot['damageType'],False):
                for field in ('bookRemaining','bookTicks'):
                    if field in dot:
                        target['_manual_dots'][copied][field] = dot[field]
        for dot in source.get('_relic_dots', ()):
            if dot['kind'] in ('burn','poison'):
                battle._add_manual_skill_dot(target,f"zed:relic:{dot.get('seq',id(dot))}",dot['kind'],
                                             dot['amount'],0,dot['left'],source,7 if dot['kind']=='burn' else 6,False)


def raise_ghost(battle, victim, killer=None):
    """A live claim takes priority over the killer. Ghosts may never chain."""
    state = battle.state(victim)
    if state.get('death_handled') or not battle.hero(victim) or '_dec_entry' not in victim:
        return
    claim = state.pop('morde_claim', None)
    if killer and killer.get('morde_ghost'):
        return
    permanent = bool(claim and state['serial'] <= claim[1])
    owner = claim[0] if permanent else killer
    if not permanent:
        if (not owner or owner['hp'] <= 0 or not battle.hero(owner)
                or passive_effect(owner) != 'dec_morde_p'
                or battle._team_number(owner)==battle._team_number(victim)
                or battle._buff(owner, 'camille_wild')):
            return
        token = owner.get('_owner_token')
        if any(u.get('morde_ghost') == 'short' and u['hp'] > 0 and
               u.get('summon_owner_token') == token for u in owner['_team']):
            return
    scale = 1.5 if permanent else .8
    unit = battle._spawn_summon(owner, victim['aid'], scale, 3, level=victim['lv'], position_anchor=victim)




    if not unit:
        return
    if permanent:
        battle._remove_buff(unit, 'summon')
    # Copy starting stats only. A form, its ability actions, relic, items and
    # leadership do not become new run-time modifiers on the victim's body.
    from native_skill_snapshot import _native_skill_snapshot
    unit.pop('battle_form', None)
    pl = battle._config['avatar'][victim['aid']]['pl']
    unit.update(morde_ghost='permanent' if permanent else 'short',
                skill=_native_skill_snapshot(battle._config, pl[10], victim['slv']),
                skillB=_native_skill_snapshot(battle._config, pl[13], 1))
    for slot in ('skill', 'skillB'):
        effects = (unit.get(slot) or {}).get('skills', [])
        # Keep mixed skills intact. Individual summon steps cannot spawn, but
        # curses/damage, e.g. White Snake's second and third steps, still land.
        if effects and all(a[0] in ('summon', 'summon_turret') or
                           a[:2] in (['mod_step','summon'], ['manual_ability','six_ranged_azir_n'],
                                     ['manual_ability','six_reaction_zyra_p'],
                                     ['manual_ability','six_next_leblanc_p']) for a in effects):
            unit[slot] = None
    for key, value in victim['_dec_entry'].items():
        if key in ('skill', 'skillB'):
            continue
        if key in BUILD_FIELDS:
            unit[key] = deepcopy(value)
        elif key in ('hit','flee','crit','tough'):
            unit['new_4attrs'][key] = int(value*scale)
        else:
            unit[key] = int(value*scale)
    unit.update(hp=unit['hp_max'], leader=False, leader_skill=None, book_skill=None)
    friends = [u for u in owner['_team'] if u is not unit and u['hp']>0 and u['line']==victim['line']]
    foes = [u for u in battle.opponents(owner) if u is not victim and u['line']==victim['line']]
    positions = [u['pos'] for u in friends]
    unit['pos'] = (min(positions) if battle._team_number(owner)==1 else max(positions)) if foes and positions else victim['pos']


def shift_right(battle, owner):
    lanes = sorted(battle.kaisa_open_lanes())
    if len(lanes) < 2 or owner['line'] not in lanes:
        return
    lane = lanes[(lanes.index(owner['line'])+1) % len(lanes)]
    friends = [u['pos'] for u in owner['_team'] if u['hp']>0 and u['line']==lane]
    front = (min(friends) if battle._team_number(owner)==1 else max(friends)) if friends else owner['pos']
    battle._reline(owner, lane, front)
