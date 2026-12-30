"""Seeded 5v5 player lineup comparisons. Use server on PYTHONPATH.

The sixth card occupies a level-one all-stat destiny node. Report both a two-lane lead
(GameMap win [-1]) and full elimination. Never count a timeout as a win.
"""
import argparse
from collections import Counter
from itertools import combinations

from battle_engine import serialize_player_team
from gameplay_roster import GameplayRosterEquipment
from gateway import load_game_config
from manual_ability_sim import SkillCompleteBattle
from prepared_config import SOURCE


# (hero number, form index) in order: captain, top, mid-front, bottom,
# mid-support, destiny. One side uses the reflected formation of the other.
LINEUPS = {
    "冠军": [(1814, 2), (1812, 2), (1810, 0), (1813, 2), (1806, 2), (1805, 1)],
    "抽牌": [(1096, 2), (1812, 2), (1120, 1), (1813, 2), (1095, 2), (1814, 2)],
    "时光": [(1095, 2), (1812, 2), (1801, 1), (1813, 2), (1120, 1), (1808, 0)],
    "虫群": [(1103, 2), (1040, 2), (1036, 2), (1124, 1), (1095, 2), (1005, 1)],
    "吞噬": [(1097, 2), (1803, 1), (1095, 2), (1812, 2), (1096, 2), (1133, 1)],
    "圣域": [(1120, 1), (1137, 2), (1808, 2), (1018, 1), (1004, 2), (1095, 2)],
    "炮台": [(1005, 1), (1128, 0), (1014, 2), (1125, 1), (1036, 1), (1040, 1)],
    "分身": [(1814, 2), (1812, 2), (1095, 2), (1813, 2), (1096, 2), (1119, 0)],
    "钩子": [(1013, 2), (1137, 2), (1097, 2), (1809, 1), (1095, 2), (1138, 2)],
    "猎龙": [(1801, 1), (1119, 1), (1095, 2), (1803, 1), (1138, 2), (1814, 1)],
    "毒火": [(1040, 2), (1103, 2), (1063, 1), (1068, 1), (1095, 2), (1036, 2)],
    "黑盾": [(1133, 1), (1137, 2), (1808, 2), (1812, 2), (1095, 2), (1120, 1)],
}
PLACEMENT = [(1, .17), (0, .36), (1, .42), (2, .35), (1, .29)]


def roster(doc, cards, side, placement=PLACEMENT):
    cfg = doc["cfg"]
    heroes = {}
    for index, (number, spec) in enumerate(cards):
        iid = f"A_{number}_6|{side}{index}"
        form = ("balanced", "spec1", "spec2")[spec]
        heroes[iid] = dict(id=iid, aid=iid, lv=99, slv=10, phase=0, morph=0,
                           unlocked_forms=["spec1", "spec2"], battle_form=form)
    node = next(key for key, row in cfg["system_simple"]["dn"].items() if len(row) > 5 and row[5] == "all")
    ids = list(heroes)
    profile = dict(team=[ids[:5] + [None]], avatars=heroes, attrs={"team_num": 0, "dn": {node: [1, ids[5]]}},
                   as_equips=[[] for _ in range(6)], my_equips={})
    formation = [[iid, line, pos] for iid, (line, pos) in zip(heroes, placement)]
    attrs = GameplayRosterEquipment(None, doc).battle_attributes
    team = serialize_player_team(cfg, profile, 0, formation, attrs)
    if cards == LINEUPS["冠军"]:
        from champion_trio import BOND
        assert all(BOND in unit["bonds_104"] for unit in team)
    if side == 2:
        for unit in team:
            unit.update(isme=False, pos=cfg["system_simple"]["battle"][1] - unit["pos"])
    return team


class WatchLanes(SkillCompleteBattle):
    """Record the first side to clear two lanes before victory transfers."""
    def __init__(self, *args, **kwargs):
        self.won = {}
        self.majority = 0
        super().__init__(*args, **kwargs)

    def death(self, unit, killer=None):
        super().death(unit, killer)
        line = unit["line"]
        if line in self.won or self.majority:
            return
        side = self._team_number(unit)
        allies = self.a if side == 1 else self.b
        if not any(u["hp"] > 0 and u["line"] == line for u in allies):
            self.won[line] = 3 - side
            if list(self.won.values()).count(3 - side) >= 2:
                self.majority = 3 - side


def compare(doc, lineups, seeds, focus=None, rotate=0):
    teams = {}
    for name, cards in lineups.items():
        shift = rotate if focus and name != focus else 0
        layout = [((lane + shift) % 3, pos) for lane, pos in PLACEMENT]
        for side in (1, 2):
            teams[name, side] = roster(doc, cards, side, layout)
    for x, y in combinations(lineups, 2):
        if focus and focus not in (x, y):
            continue
        for seed in seeds:
            for a, b in ((x, y), (y, x)):
                match = WatchLanes(teams[a, 1], teams[b, 2], seed=seed, max_rounds=75, config=doc["cfg"])
                match.run()
                alive = [any(u["hp"] > 0 for u in units) for units in (match.a, match.b)]
                winner = alive.index(True) + 1 if sum(alive) == 1 else 0
                yield a, b, seed, match.majority, winner


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--focus", choices=LINEUPS)
    parser.add_argument("--seeds", nargs="+", type=int, default=[139, 1234, 411])
    parser.add_argument("--details", action="store_true")
    parser.add_argument("--rotate", type=int, choices=(0, 1, 2), default=0,
                        help="rotate only the opposing lanes against --focus")
    args = parser.parse_args()
    if args.rotate and not args.focus:
        parser.error("--rotate needs --focus")
    doc = load_game_config(SOURCE, prepared_metadata={})
    results = {name: Counter() for name in LINEUPS}
    for a, b, seed, majority, winner in compare(doc, LINEUPS, args.seeds, args.focus, args.rotate):
        if args.details:
            print(a, b, seed, majority, winner)
        for side, name in enumerate((a, b), 1):
            for rule, outcome in (("lanes", majority), ("elimination", winner)):
                results[name][rule, "open" if not outcome else "win" if outcome == side else "loss"] += 1
    print("阵容  先取两路(胜/负/未决)  全灭(胜/负/未决)")
    for name, counts in results.items():
        print(name, *["/".join(str(counts[r, s]) for s in ("win", "loss", "open"))
                       for r in ("lanes", "elimination")])


if __name__ == "__main__":
    main()
