"""Summit champions. Mirror images are lane effects, never living roster entries."""
from champion_trio import CHAMPIONS, MIRROR
from combat_math import to_int
from new_skin_bonds_104 import mechanic_value
from skill_effects import passive_effect, skill_effect

CONTROL = ('stun', 'charm', 'silence', 'root')


def now(b):
    return getattr(b, 'round_index', 0)


def kit(u, name, slot='skillB'):
    skill = u.get(slot)
    if skill_effect(skill) == 'summit_' + name:
        return skill['skills'][0]


def enabled(b, unit):
    return unit['hp'] > 0 and not b._buff(unit, 'camille_wild') and b.hero(unit)


def allies(b, owner):
    return b.a if b._team_number(owner) == 1 else b.b


def solo(b, owner):
    return not any(u is not owner and u['hp'] > 0 and u['line'] == owner['line'] and b.hero(u)
                   for u in allies(b, owner))


def line(b, owner, count=-1):
    return b.candidates(owner, 3-b._team_number(owner), owner['line'], owner['pos'], 3001, count, order='front')


def power(b, owner, key):
    return mechanic_value(b._config, owner, 'summit_' + key) if owner.get('bonds_104') else 0


def immune(b, unit, kind):
    return kind in CONTROL and unit.get('_summit_immune', -1) > now(b)


def pre_action(b, owner):
    passive = kit(owner, 'solo')
    if not passive or not enabled(b, owner) or now(b) < owner.get('_summit_cleanse', -1):
        return
    if not (any(b._buff(owner, x) for x in CONTROL) or b.state(owner).get('root')) or not solo(b, owner):
        return
    for kind in CONTROL:
        b._remove_buff(owner, kind)
    owner['_summit_cleanse'] = now(b) + passive[4]
    owner['_summit_immune'] = max(owner.get('_summit_immune', 0), now(b) + passive[5])
    b._event('summit_cleanse', owner)


def reinforce(b, owner, victim, before, p):
    if (not b.hero(victim) or victim['line'] != owner['line'] or not before > victim['hp_max']*p[6] >= victim['hp']
            or now(b) < owner.get('_summit_alarm', -1) or not solo(b, owner)):
        return
    lanes = {}
    for foe in b.opponents(owner):
        if b.hero(foe):
            lanes.setdefault(foe['line'], []).append(foe)
    if len(lanes.get(owner['line'], [])) != 1:
        return
    choices = [k for k, units in lanes.items() if k != owner['line'] and len(units) > 1]
    if not choices:
        return
    lane = min(choices, key=lambda k: (-len(lanes[k]), abs(k-owner['line']), k))
    sign = 1 if b._team_number(victim) == 1 else -1
    help_hero = min(lanes[lane], key=lambda u: (sign*u['pos'], b.state(u)['index']))
    if b._reline(help_hero, owner['line'], help_hero['pos'], forced=True):
        owner['_summit_alarm'] = now(b) + p[7]
        b.add_purify_charges(owner, power(b, owner, 'purify'))
        b._event('summit_reinforcement', owner, help_hero)


def charge(b, owner, action):
    for target in line(b, owner, 3):
        b.hit(owner, target, action[4], 1)
    for target in line(b, owner, 1):
        b.hit(owner, target, action[4], 1)
    if owner['hp'] > 0:
        owner['_summit_guard'] = now(b) + action[5]


def guard(b, unit, source, ctx):
    if (not source or not ctx or ctx['kind'] not in ('basic', 'active') or not b.hero(source)
            or unit['line'] != source['line'] or b._team_number(unit) == b._team_number(source)
            or unit.get('_summit_guard', -1) <= now(b) or not enabled(b, unit)):
        return None
    p = kit(unit, 'relief')
    if not p:
        return None
    seen = unit.setdefault('_summit_counter', {})
    idx = b.state(source)['index']
    if seen.get(idx) == now(b):
        return None
    seen[idx] = now(b)
    return p


def after_damage(b, source, target, ctx, before, lost, taken, counter):
    if source and lost and b._team_number(source) != b._team_number(target) and source['hp'] > 0:
        if passive_effect(source) == 'summit_relief' and enabled(b, source):
            rate = kit(source, 'relief')[4] + (ctx or {}).get('summit_drain', 0)
            b.ranged_heal(source, source, lost*rate, lifesteal=True)
        elif passive_effect(source) == 'summit_solo' and target['hp'] > 0 and enabled(b, source):
            reinforce(b, source, target, before, kit(source, 'solo'))
    if not counter or not taken or target['hp'] <= 0 or source['hp'] <= 0:
        return
    wave = target.get('_summit_encore')
    if wave:
        index = b.state(source)['index']
        wave['counts'][index] = wave['counts'].get(index, 0) + 1
    b._event('summit_counter', target, source)
    with b.context(target, 'response'):
        b.hit(target, source, counter[7], 1)
        chase = power(b, target, 'chase')
        if chase and target['hp'] > 0 and target.get('_summit_chase') != now(b):
            target['_summit_chase'] = now(b)
            foe = weak(b, target, target['line'])
            if foe:
                b.hit(target, foe, chase, 1)


def relief(b, owner):
    action = kit(owner, 'blades', 'skill')
    if not action or owner.get('_summit_relief') == now(b):
        return
    owner['_summit_relief'] = now(b)
    b._remove_all_debuff(owner)
    owner.pop('_manual_dots', None)
    state = b.state(owner)
    for k, item in list(state.items()):
        if isinstance(item, dict) and item.get('debuff'):
            state.pop(k, None)
    b._event('summit_relief', owner)
    # An extra cast does not tick or replace the normal skill cooldown.
    with b.context(owner, 'active', owner['skill']) as ctx, b.manual_skill_context(owner, owner['skill']):
        ctx['summit_drain'] = power(b, owner, 'drain')
        charge(b, owner, action)


def departed(b, mover, old, old_pos, *, forced=False, death=False):
    if not b.hero(mover):
        return
    if death:
        for key in ('_summit_images', '_summit_encore', '_summit_chains', '_summit_guard', '_summit_immune'):
            mover.pop(key, None)
    else:
        mover.get('_summit_images', {}).pop(mover['line'], None)
    for owner in list(allies(b, mover)):
        kind = passive_effect(owner)
        if kind == 'summit_relief' and owner is not mover and owner['line'] == old and enabled(b, owner):
            relief(b, owner)
        elif kind == 'summit_mirrors' and not (forced or death) and enabled(b, owner) and mover['hp'] > 0:
            dest, pos = (mover['line'], mover['pos']) if owner['line'] == old else (old, old_pos)
            extra = power(b, owner, 'image') if mover is not owner and mover['aid'] in CHAMPIONS else 0
            clone = image(b, owner, dest, pos, extra)
            if clone and mover is not owner:
                finale(b, owner, clone)


def create_panel(b, owner):
    result = b._summon_panel_snapshot(owner)
    result.update(ap=b._get_damage(owner), base=owner['ap'], crit=b._get_crit(owner),
                  hit=b._get_hit(owner), flee=b._get_flee(owner), tough=b._get_tough(owner))
    return result


def image(b, owner, lane, pos, extra=0):
    if owner['hp'] <= 0 or not kit(owner, 'mirrors'):
        return
    images = owner.setdefault('_summit_images', {})
    old = images.get(lane)
    expires = now(b) + kit(owner, 'mirrors')[4] + extra
    if old and old['expires'] > now(b):
        old['expires'] = max(expires, old['expires'])
        return old
    pos = b._get_final_pos(b._team_number(owner), lane, pos)
    clone = dict(line=lane, pos=pos, panel=create_panel(b, owner), expires=expires)
    images[lane] = clone
    b._event('summit_image', owner, lane=lane, expires=expires)
    return clone


def weak(b, owner, lane, remote=False):
    return min((u for u in b.opponents(owner) if b.hero(u) and ((u['line'] != lane) == remote)),
               key=lambda u: (u['hp']/max(1, u['hp_max']), b.state(u)['index']), default=None)


def mirror_hit(b, owner, target, ratio, clone):
    # The owner keeps damage credit. Only the clone's offensive panel is frozen.
    if not clone:
        return b.hit(owner, target, ratio, 2)
    with b.context(owner, 'mirror') as ctx:
        ctx['summit_panel'] = clone['panel']
        return b.hit(owner, target, ratio, 2)


def finale(b, owner, clone):
    if clone.get('last') == now(b) or owner['hp'] <= 0:
        return
    clone['last'] = now(b)
    target = weak(b, owner, clone['line'])
    if target:
        passive = kit(owner, 'mirrors')
        rate = passive[5] if passive and len(passive) > 5 else b._config['skill'][MIRROR]['skill'][0][4]
        ratio = rate * (2-target['hp']/max(1, target['hp_max']))
        b._event('summit_finale', owner, target, lane=clone['line'])
        mirror_hit(b, owner, target, ratio, clone)


def finish_images(b, owner):
    for clone in list(owner.get('_summit_images', {}).values()):
        if clone['expires'] > now(b):
            finale(b, owner, clone)


def chains(b, owner, a):
    enemies = [u for u in b.opponents(owner) if b.hero(u)]
    if not enemies:
        return False
    pending = owner.setdefault('_summit_chains', [])
    locked = {id(link['target']) for link in pending}
    cast = []
    images = owner.get('_summit_images', {})
    for clone in [None] + [images[k] for k in sorted(images) if images[k]['expires'] > now(b)]:
        origin = clone or owner
        target = min(enemies, key=lambda u: (id(u) in locked, abs(origin['line']-u['line']),
                                             abs(origin['pos']-u['pos']), b.state(u)['index']))
        locked.add(id(target))
        cast.append((clone, target))
    for clone, target in cast:
        if mirror_hit(b, owner, target, a[4], clone) and target['hp'] > 0:
            pending.append(dict(due=now(b)+1, target=target, clone=clone, ratio=a[5], stun=a[6]))
            b._event('summit_chain', owner, target, lane=(clone or owner)['line'])
    return True


def round_start(b):
    for owner in list(b.a + b.b):
        if owner['hp'] <= 0:
            continue
        wave = owner.get('_summit_encore')
        if wave and now(b) >= wave['due']:
            owner.pop('_summit_encore')
            with b.context(owner, 'active', damage=wave['damage']):
                for target in line(b, owner):
                    n = wave['counts'].get(b.state(target)['index'], 0)
                    b.hit(owner, target, wave['ratio'] + n*wave['bonus'], 1)
        links = owner.get('_summit_chains', [])
        for link in list(links):
            if link['due'] > now(b):
                continue
            links.remove(link)
            target = link['target']
            with b.context(owner, 'active'):
                if mirror_hit(b, owner, target, link['ratio'], link['clone']) and target['hp'] > 0:
                    b.control(owner, target, 'stun', link['stun'])
        images = owner.get('_summit_images', {})
        for lane, clone in list(images.items()):
            # Arrival dismisses the destination's image in departed(), not on a shared lane.
            if clone['expires'] <= now(b):
                images.pop(lane, None)
        finish_images(b, owner)


def execute(b, owner, kind, a):
    if kind in ('duel', 'crown', 'blades', 'encore') and not line(b, owner, 1):
        return False
    if kind == 'duel':
        for target in line(b, owner, a[9] if len(a) > 9 else 2):
            b.hit(owner, target, a[4], 1)
        if owner['hp'] > 0:
            b._add_buff(owner, 'shield', a[8], to_int(owner['hp_max']*a[5]), source=owner)
            for target in line(b, owner, 1):
                alone = solo(b, owner)
                if b.hit(owner, target, a[6], 3 if alone else 1):
                    execute_rate = power(b, owner, 'execute') if alone else 0
                    if execute_rate and target['hp'] > 0 and owner['hp'] > 0:
                        b._injured(target, to_int((target['hp_max']-target['hp'])*execute_rate), 3, source=owner)
                    b.ranged_heal(owner, owner, owner['hp_max']*a[7])
    elif kind == 'crown':
        b._add_buff(owner, 'strong', a[5], a[4], source=owner)
        owner['_summit_immune'] = now(b) + a[5]
        for i in range(a[6]):
            front = line(b, owner, 1)
            if not front or owner['hp'] <= 0:
                break
            target = front[0]
            if b.hit(owner, target, a[7], 1) and i == a[6]-1 and target['hp'] > 0:
                b._injured(target, to_int((target['hp_max']-target['hp'])*a[8]), 3, source=owner)
    elif kind == 'blades':
        charge(b, owner, a)
    elif kind == 'encore':
        b._add_buff(owner, 'taunt', a[4], source=owner)
        owner['_summit_guard'] = now(b) + a[5]
        owner['_summit_encore'] = dict(due=now(b)+a[5], ratio=a[6], bonus=a[7], counts={},
                                      damage=(b._context(owner) or {}).get('damage_factor', 1))
        for target in line(b, owner):
            b.hit(owner, target, a[6], 1)
    elif kind == 'tour':
        target = weak(b, owner, owner['line'], remote=True)
        clone = None
        if target is None:
            target = weak(b, owner, owner['line'])
            if not target:
                return False
            image(b, owner, owner['line'], owner['pos'])
        elif solo(b, owner):
            clone = image(b, owner, target['line'], owner['pos'])
            if not clone:
                return False
        elif not b._reline(owner, target['line'], owner['pos']):
            return False
        mirror_hit(b, owner, target, a[4], clone)
        echo = power(b, owner, 'echo')
        if echo:
            # Only the champion's cast triggers the echoes. Each image keeps its own panel and finale.
            images = owner.get('_summit_images', {})
            for lane in sorted(images):
                copy = images.get(lane)
                if not copy or copy['expires'] <= now(b) or owner['hp'] <= 0:
                    continue
                foe = weak(b, owner, lane)
                if foe:
                    mirror_hit(b, owner, foe, a[4]*echo, copy)
        finish_images(b, owner)
    elif kind == 'chains':
        return chains(b, owner, a)
    else:
        return False
    return True
