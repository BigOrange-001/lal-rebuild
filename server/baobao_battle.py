"""Baobao's summons use their own turns, live HP and attack-based defense curve."""

from baobao import BOMB, HERO
from battle_engine import _DEBUFFS


def guard(battle, owner):
    if battle._buff(owner, 'camille_wild') or owner['hp'] <= 0:
        return
    if not (owner.get('_relic_dots') or _DEBUFFS.intersection(owner.get('_buffs', {}))):
        return
    ratio, rounds = owner['skillB']['skills'][0][4:]
    amount = int(owner['hp_max'] * ratio)
    for ally in owner['_team']:
        if ally['hp'] <= 0:
            continue
        if ally is not owner:
            if ally['aid'] != BOMB or ally.get('summon_owner_token') != owner['_owner_token']:
                continue
            battle._tick_slot_cd(ally, '_skill_cd')
        battle._add_buff(ally, 'purify', 0, 1, source=owner)
        battle._add_buff(ally, 'shield', rounds, amount, source=owner)


def execute(battle, owner, action):
    kind = action[1]
    if kind == 'baobao_summon':
        aid, health, attack, heal = action[4:]
        bomb = battle._spawn_summon(owner, aid, attack, 99, skill_level=1,
                                    stat_ratios={'hp_max': health, 'de_ph': 1, 'de_ma': 1})
        if bomb is None:
            return False
        bomb['_skill_cd'] = bomb['skill']['cd']
        battle._injured(owner, int(owner['hp_max'] * heal), 4, source=owner, fixed_recovery=True)
        return True
    if kind == 'baobao_gift':
        rate, turns = action[4:]
        enemies = battle.opponents(owner)
        for enemy in enemies:
            battle._add_buff(enemy, 'baobaoGift', turns, rate, source=owner)
        return bool(enemies)
    if kind != 'baobao_explode' or owner['hp'] <= 0 or battle._rooted(owner):
        return False

    side = 3 - battle._team_number(owner)
    lane = battle.candidates(owner, side, owner['line'], owner['pos'], battle._LINE_POS, -1)
    if not lane:
        return False
    # Candidates are nearest first, with stable turn order as the final tie-break.
    target = max(lane, key=battle._get_damage)
    destination = target['pos'] + (125 if side == 2 else -125)
    if not battle._reline(owner, target['line'], destination, through_front=True) or owner['hp'] <= 0:
        return False
    radius, ratio = action[4:]
    # Snapshot once after the dash, before any target can retaliate or absorb damage.
    raw = int(owner['hp'] * ratio)
    for foe in battle.candidates(owner, side, target['line'], target['pos'], radius, -1):
        if foe['hp'] > 0:
            battle._native_damage(owner, foe, 1, 2, raw_override=raw, no_crit=True)
    if owner['hp'] > 0:
        owner['hp'] = 0
        battle.death(owner)
    return True
