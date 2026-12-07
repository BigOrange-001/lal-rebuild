"""Weekly dungeon RPC and save compatibility on the shipped configuration."""
from datetime import datetime
from pathlib import Path
import sqlite3
import unittest

from game_calendar import LOCAL_TZ
from gateway import load_game_config
from gameplay_combat import GameplayCombat
from gameplay_economy import GameplayEconomy
from player_store import GameplayFault, PlayerStore
from weekly_dungeon import CHAPTER_IDS


class Clock:
    timestamp = int(datetime(2026, 12, 6, 23, 59, tzinfo=LOCAL_TZ).timestamp())

    def now(self):
        return self.timestamp


class WeeklyDungeons(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[1] / "config/reconstruction/full-config.json"
        cls.config = load_game_config(path, prepared_metadata={})

    def setUp(self):
        self.clock = Clock()
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        self.store = PlayerStore(db, self.config, self.clock)
        self.uid = self.store.login("weekly")["uid"]
        self.combat = GameplayCombat(self.store, self.config)
        self.economy = GameplayEconomy(self.store, self.config)
        def prepare(p):
            p["attrs"]["energy_extra"] = 1000
            p["combat_score"]["ploy"]["P_200"] = ["0", [3]]
            return p, {}
        self.store.atomic_update(self.uid, prepare)
        profile = self.store.profile_raw(self.uid)
        self.team = [[aid, i, .2] for i, aid in enumerate(list(profile["avatars"])[:3])]
        self.sequence = 0

    def start(self, cid):
        self.sequence += 1
        return self.combat.dispatch(self.uid, "user.pk_combat", {
            "cid": cid, "team": self.team, "actionID": "start-" + str(self.sequence)})

    def finish(self, fight, sign=1):
        return self.combat.dispatch(self.uid, "user.battle_finish", {
            "cid": fight["cid"], "fight_kind": fight["fight_kind"], "fight_id": fight["fight_id"],
            "actionID": fight["fight_id"], "sign": sign, "combat_star": 3 if sign == 1 else 0})

    def claim(self, action):
        return self.economy.get_pass_battle_gift(self.uid, {"bid": "P_401", "diff": -1, "actionID": action})

    def test_configuration(self):
        cfg = self.config["cfg"]
        self.assertEqual(len(CHAPTER_IDS), 12)
        stages = [s for s in cfg["combat_ploy"].values() if s.get("activity_kind") == "weekly_dungeon"]
        gifts = cfg["pass_battle_gift"]["-1"]
        self.assertEqual(sum(s["reward"]["coin"] for s in stages) +
                         sum(gifts[c]["gift"]["coin"] for c in CHAPTER_IDS), 11160)
        self.assertEqual(sum(s["weekly_equip_count"] for s in stages), 72)
        for chapter in CHAPTER_IDS:
            for index in range(1, 4):
                stage = cfg["combat_ploy"][f"{chapter}_{index}"]
                self.assertEqual([sum(row[3] == lane for row in stage["team2"]) for lane in range(3)], [4]*3)
                self.assertEqual(len(stage["enemy_unit_stats_by_diff"]["0"]), 12)
                self.assertTrue(stage["weekly_equips"])
                self.assertTrue(all((cfg["equip"][eid]["type"] == 6) == (index == 3)
                                    for eid in stage["weekly_equips"]))

    def test_progress_rewards_and_concurrent_intents(self):
        with self.assertRaises(GameplayFault) as caught:
            self.start("P_401_2")
        self.assertEqual(caught.exception.code, 'WeeklyStageLocked')
        self.finish(self.start("P_401_1"), sign=2)
        first, competing = self.start("P_401_1"), self.start("P_401_1")
        self.assertEqual(first["energy_cost"], 10)
        self.assertEqual(len(first["orgin_team_b"]), 12)
        before = self.store.profile_raw(self.uid)
        result = self.finish(first)
        self.assertEqual(result["coin"], before["coin"] + 10)
        self.assertEqual(len(result["get_equips"]), 2)
        self.assertTrue(self.finish(first)["replayed"])
        with self.assertRaises(GameplayFault) as caught:
            self.finish(competing)
        self.assertEqual(caught.exception.code, 'WeeklyAlreadyCleared')
        with self.assertRaises(GameplayFault) as caught:
            self.combat.dispatch(self.uid, 'user.stage_sweep', {
                'cid': 'P_401_1', 'diff': 0, 'times': 1, 'max_coin': 0, 'actionID': 'sweep'})
        self.assertEqual(caught.exception.code, 'SweepLocked')
        with self.assertRaises(GameplayFault):
            self.claim("early")
        self.finish(self.start("P_401_2"))
        final = self.finish(self.start("P_401_3"))
        self.assertEqual(len(final["get_equips"]), 2)
        self.assertEqual(self.claim("claim")["chapter_reward"], {"coin": 200})
        with self.assertRaises(GameplayFault):
            self.claim("duplicate")
        self.assertEqual(self.store.profile_raw(self.uid)["cid"], before["cid"])
        self.clock.timestamp += 61
        with self.assertRaises(GameplayFault):
            self.claim("new-week")
        self.start("P_401_1")
        self.assertEqual(self.store.profile(self.uid)["combat_score"]["ploy"]["P_200"], ["0", [3]])

    def test_overlapping_weeks(self):
        self.finish(self.start("P_401_1"))
        pending = self.start("P_401_2")
        self.clock.timestamp += 61
        with self.assertRaises(GameplayFault) as caught:
            self.finish(pending)
        self.assertEqual(caught.exception.code, 'WeeklyPeriodEnded')
        with self.assertRaises(GameplayFault) as caught:
            self.start("P_401_2")
        self.assertEqual(caught.exception.code, 'WeeklyStageLocked')
        self.start("P_401_1")
        self.start("P_412_1")
