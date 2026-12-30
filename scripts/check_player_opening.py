"""Reproduce day-one choices without injecting any currency, equipment or cards.

Run with server and scripts on PYTHONPATH. The account, draws and formation
use game services. Battles compare the same seed in the Python simulator.
"""
import random
import sqlite3
from collections import Counter

from gateway import load_game_config
from gameplay_combat import GameplayCombat
from gameplay_roster import GameplayRosterEquipment
from player_lineups import WatchLanes
from player_store import PlayerStore
from prepared_config import SOURCE


def compare_account(document, seed):
    db = sqlite3.connect(':memory:')
    try:
        store = PlayerStore(db, document)
        uid = store.login(f'opening-{seed}')['uid']
        combat = GameplayCombat(store, document)
        roster = GameplayRosterEquipment.for_config(store, document)
        roster.rng = random.Random(seed)
        cfg = document['cfg']

        def play(label, ids):
            roster.dispatch(uid, 'user.fix_team', dict(team=[ids, [], []], team_num=0, actionID='team-'+label))
            rows = [[iid, i % 3, .37 - .15 * (i // 3)] for i, iid in enumerate(ids)]
            battle = combat._start_main(uid, dict(cid='M_001_1', diff=0, team=rows, actionID=label))
            sim = WatchLanes(battle['orgin_team_a'], battle['orgin_team_b'], config=cfg,
                             seed=seed, max_rounds=75)
            sim.run()
            return sim.majority

        original = store.profile_raw(uid)
        # Use the same profile without claiming any battle drops.
        starter = play('starter', original['team'][0][:5])
        reorder = play('reorder', [original['team'][0][i] for i in (4, 2, 3, 0, 1)])
        for pool in ('score', 'coin'):
            roster.dispatch(uid, 'user.wager_avatar', dict(wager_type=pool, times=1, free=1, actionID=pool))
        store.adventure.claim_all(uid, {'actionID': 'daily'})

        def best_cards(p):
            cards = []
            for iid, hero in p['avatars'].items():
                aid = hero['aid'].split('|')[0]
                if not aid.startswith('A_1'):
                    continue
                family, stars = aid.rsplit('_', 1)
                stats = roster.battle_attributes(p, iid)
                cards.append((int(stars), stats['ap'], stats['hp_max'], family, iid))
            selected = {}
            for _, _, _, family, iid in sorted(cards, reverse=True):
                selected.setdefault(family, iid)
            return list(selected.values())[:5]

        free = play('free', best_cards(store.profile_raw(uid)))
        roster.dispatch(uid, 'user.wager_avatar', dict(wager_type='coin', times=10, free=0, actionID='ten'))
        p = store.profile_raw(uid)
        assert p['coin'] == 1100 and len(p['avatars']) == 17
        drawn = play('drawn', best_cards(p))
        return starter, reorder, free, drawn
    finally:
        db.close()


if __name__ == '__main__':
    doc = load_game_config(SOURCE)
    labels = ('starter', 'reorder', 'free', 'drawn')
    scores = [Counter() for _ in labels]
    for seed in range(1, 25):
        for group, result in zip(scores, compare_account(doc, seed)):
            group[result] += 1
    for label, group in zip(labels, scores):
        print(label, 'two lanes W/L/unresolved', group[1], group[2], group[0])
