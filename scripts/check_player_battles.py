"""Replay Tahm passenger matchups and split-lane fights using actual hero panels.

Run with server on PYTHONPATH. Pass --details for a JSON line per replay
so two revisions can be compared without changing either battle engine.
"""
import argparse
import json

from battle_engine import base_unit
from gateway import load_game_config
from manual_ability_sim import SkillCompleteBattle
from prepared_config import SOURCE


class WatchVolley(SkillCompleteBattle):
    hidden_hits = 0

    def _event(self, kind, owner, target=None, **data):
        if kind == 'kaisa_missile' and self.state(target).get('carrier'):
            self.hidden_hits += 1
        super()._event(kind, owner, target, **data)


def matches(cfg):
    def hero(n, side, form, lane=0, lead=False, pos=.48, level=99):
        return base_unit(cfg, f'A_{n}_6', level, 10 if level == 99 else 1,
                         lane, pos, lead, side, overrides={'battle_form': form})

    for aid, card in sorted(cfg['avatar'].items()):
        if aid == 'A_1138_6':
            continue
        for form in card.get('battleForms', []):
            guest = hero(int(aid.split('_')[1]), 1, form['id'], pos=.43)
            yield (f"passenger/{aid}/{form['id']}", 12,
                   [hero(1138, 1, 'spec2', lead=True), guest],
                   [hero(1801, 2, 'spec1', lead=True), hero(1095, 2, 'spec2', pos=.41)])

    for captain, rival in [(1801, 1802), (1801, 1801), (1802, 1802),
                           (1801, 1014), (1014, 1801), (1801, 1125)]:
        for form in ('spec1', 'spec2'):
            yield (f'lanes/{captain}/{rival}/{form}', 120,
                   [hero(captain, 1, form, lead=True), hero(1125, 1, 'balanced', 1, level=25),
                    hero(1801 if captain == 1802 else 1802, 1, 'spec1', 2)],
                   [hero(1003, 2, 'balanced', level=25), hero(rival, 2, form, 1, lead=True),
                    hero(1093, 2, 'balanced', 2, level=25)])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--details', action='store_true')
    args = parser.parse_args()
    cfg = load_game_config(SOURCE)['cfg']
    count = hidden = stalled = 0
    for case, limit, left, right in matches(cfg):
        b = WatchVolley(left, right, config=cfg, seed=204, max_rounds=limit)
        result = b.run()
        count += 1
        hidden += int(b.hidden_hits > 0)
        live = [{u['line'] for u in team if u['hp'] > 0} for team in (b.a, b.b)]
        if result['rounds'] == limit and all(live) and live[0].isdisjoint(live[1]):
            stalled += 1
        if args.details:
            print(json.dumps(dict(case=case, winner=result['winner'], rounds=result['rounds'],
                                  hp=[u['hp'] for u in b.a+b.b], hidden=b.hidden_hits)))
    print(f'{count} matches, {hidden} with hidden targets, {stalled} disjoint at timeout')
    if hidden or stalled:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
