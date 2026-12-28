"""Run the actual form dispatcher, including item variants and mixed squads.

Run with the server directory on PYTHONPATH. Fixed inputs check mechanics and
termination. These scenarios are deliberately not a win-rate estimator.
"""
import math
from itertools import product

from battle_engine import base_unit
from battle_forms import form_snapshot
from gateway import load_game_config
from manual_ability_sim import SkillCompleteBattle
from prepared_config import SOURCE


def hero(cfg, aid, team, slot, form, lane=0):
    unit = base_unit(cfg, aid, 99, 10, lane, .48 - .025 * slot, slot == 0, team,
                     overrides={'battle_form': form})
    hp = 900000 if not slot else 540000
    unit.update(hp=hp, hp_max=hp, ap=88000 if not slot else 42000,
                de_ph=12500, de_ma=13000)
    return unit


def equip(cfg, unit, form):
    aid = unit['aid']
    variants = cfg['system_simple']['equipment_skill_variants_104'].get(aid, {})
    applied = 0
    for key, slot in [('skill', 10), ('skillB', 13), ('leader_skill', 11)]:
        slots = variants.get(cfg['avatar'][aid]['pl'][slot], {})
        if slots:
            sid = slots[max(slots, key=len)]
            unit[key] = form_snapshot(cfg, form, sid, 10 if slot == 10 else 1)
            assert unit[key], (aid, form['id'], sid)
            applied += 1
    return applied


def play(cfg, left, right, seed):
    battle = SkillCompleteBattle(left, right, config=cfg, max_rounds=12, seed=seed)
    result = battle.run()
    assert result['winner'] in (1, 2) and 1 <= result['rounds'] <= 12
    assert not battle._extra_depth and not battle._extra_normal
    for unit in battle.a + battle.b:
        assert all(math.isfinite(unit[k]) for k in ('hp', 'hp_max', 'ap')), unit['aid']
        assert unit['hp'] <= unit['hp_max'], (unit['aid'], unit['hp'], unit['hp_max'])


def main():
    cfg = load_game_config(SOURCE)['cfg']
    roster = {k: v['battleForms'] for k, v in cfg['avatar'].items() if v.get('battleForms')}
    cases = equipped = 0
    for i, (aid, forms) in enumerate(sorted(roster.items())):
        assert len(forms) == len({f['id'] for f in forms}) == 3, aid
        ally = 'A_1137_6' if aid != 'A_1137_6' else 'A_1002_6'
        for j, form in enumerate(forms):
            try:
                left = [hero(cfg, aid, 1, 0, form['id']), hero(cfg, ally, 1, 1, 'balanced')]
                right = [hero(cfg, aid, 2, 0, forms[(j + 1) % 3]['id']),
                         hero(cfg, 'A_1011_6', 2, 1, 'spec2'), hero(cfg, 'A_1003_6', 2, 2, 'spec1')]
                if j:
                    equipped += equip(cfg, left[0], form)
                play(cfg, left, right, 31+i)
                cases += 1
            except Exception as error:
                raise RuntimeError((aid, form['id'])) from error
    print(f'{len(roster)} heroes, {cases} forms, {equipped} equipped skill variants', flush=True)

    # Alternate the captain, the enemy squad, the lane distribution and initiative.
    remade = [1097, 1096, 1095, 1138, 1093, 1109, 1014, 1071, 1125]
    squads = [remade, [1808, 1032, 1120, 1140, 1814, 1090, 1127, 1143, 1008],
              [1814, 1813, 1812, 1805, 1806, 1810, 1809, 1083, 1015]]
    mixed = 0
    for lead, opponents, lanes, first in product(range(9), squads, (1, 3), (1, 2)):
        def team(cards, side, start):
            group = []
            for index in range(5):
                number = cards[(index + start) % len(cards)]
                form = 'spec1' if number == 1014 else 'spec2'
                group.append(hero(cfg, f'A_{number}_6', side, index, form, index % lanes))
            return group
        a, b = team(remade, first, lead), team(opponents, 3-first, (lead+4) % 9)
        try:
            left, right = (a, b) if first == 1 else (b, a)
            play(cfg, left, right, seed=457+mixed)
        except Exception as error:
            raise RuntimeError((lead, opponents, lanes, first)) from error
        mixed += 1
    print(f'{mixed} mixed matches passed')


if __name__ == '__main__':
    main()
