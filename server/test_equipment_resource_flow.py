"""Account-level resource receipts and equipment refunds on disposable saves."""
import random
import sqlite3
import unittest
from unittest.mock import patch

from gameplay_roster import GameplayRosterEquipment
from gateway import load_game_config
from player_store import PlayerStore
from prepared_config import SOURCE


class EquipmentResourceFlow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = load_game_config(SOURCE)
        cls.cfg = cls.doc["cfg"]

    def setUp(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        self.store = PlayerStore(db, self.doc)
        self.login = self.store.login(self.id())
        self.uid = self.login["uid"]
        self.roster = GameplayRosterEquipment.for_config(self.store, self.doc)
        self.seq = 0

    def state(self):
        return self.store.profile_raw(self.uid)

    def rpc(self, method, **params):
        self.seq += 1
        return self.store.dispatch({"method": "user." + method, "uid": self.uid,
                                    "sessionid": self.login["sessionid"],
                                    "params": {"actionID": str(self.seq), **params}})

    def gear(self, level, vip, start=1):
        def seed(p):
            p.update(lv=level, vip_lv=vip, gold=30_000_000)
            p["my_equips"] = {name: dict(eid="E_1001_3", lv=start, stat_roll_ppm=1_000_000)
                              for name in ("target", "material")}
            return p, {}
        self.store.atomic_update(self.uid, seed)
        self.roster.rng = random.Random(60)

    def test_critical_upgrade_refunds_only_paid_gold_in_every_material_sink(self):
        for level, vip in ((30, 0), (75, 5), (125, 15), (155, 15)):
            for method in ("equip_sell", "equip_decompose", "equip_alchemy", "equip_inherit"):
                with self.subTest(level=level, vip=vip, method=method):
                    self.gear(level, vip)
                    start = self.state()["gold"]
                    result = self.rpc("equip_rise_max", eqid="material", lv=1)
                    self.assertEqual(result[0], level + 3 * vip)
                    self.assertEqual(result[3] > 0, vip > 0)
                    paid = start - self.state()["gold"]
                    self.assertEqual(self.state()["my_equips"]["material"]["rise_gold_paid"], paid)
                    eqids = ["material"] if method in ("equip_sell", "equip_decompose") else ["target", "material"]
                    self.rpc(method, eqids=eqids)
                    self.assertEqual(self.state()["gold"], start + self.cfg["equip"]["E_1001_3"]["gold"])
                    self.assertNotIn("material", self.state()["my_equips"])

    def test_legacy_value_plus_paid_single_and_bulk_survives_login(self):
        self.gear(125, 15, start=54)
        start = self.state()["gold"]
        prices = self.cfg["system_simple"]["equip_rise_cost"]
        old_value = sum(prices[1:54]) + self.cfg["equip"]["E_1001_3"]["gold"]
        self.assertEqual(self.roster._equip_sell_rewards(self.state()["my_equips"]["material"])[0], old_value)
        result = self.rpc("equip_rise", eqid="material", lv=54)
        self.assertGreater(result[0], 55)
        self.assertEqual(self.state()["gold"], start - prices[54])
        self.rpc("equip_rise_max", eqid="material", lv=result[0])
        self.login = self.store.login(self.id())
        self.rpc("equip_sell", eqids=["material"])
        self.assertEqual(self.state()["gold"], start + old_value)

    def test_book_sale_after_resource_stage_matches_catalog_in_all_tiers(self):
        books = {eid: row for eid, row in self.cfg["equip"].items() if row["type"] == 6}
        self.assertTrue(books)
        for eid, row in books.items():
            self.assertGreater(row["gold"], 0)
            for level in (1, 10):
                self.assertEqual(self.roster._equip_sell_rewards({"eid": eid, "slv": level})[0], row["gold"])
        # Exercise the real award and sale handlers. Assume a win to isolate
        # settlement and verify the exact materials, without tuning AI here.
        team = [[iid, index, .2] for index, iid in enumerate(self.state()["team"][0][:3])]
        for tier in (1, 3, 5):
            cid = f"P_105_{tier}"
            fight = self.rpc("pk_combat", cid=cid, diff=0, team=team)
            self.rpc("battle_finish", cid=cid, fight_kind="activity", diff=0,
                     fight_id=fight["fight_id"], sign=1, combat_star=3)
            bag = self.state()["my_equips"]
            reward = self.cfg["combat_ploy"][cid]["reward"]["items"]
            self.assertEqual(len(bag), sum(row["num"] for row in reward))
            value = sum(books[row["eid"]]["gold"] * row["num"] for row in reward)
            before = self.state()["gold"]
            self.rpc("equip_sell", eqids=list(bag))
            self.assertEqual(self.state()["gold"] - before, value)

    def test_roulette_intro_and_repeat_include_milestones_in_their_cost(self):
        wheel = self.cfg["ploy_system_simple"]["roulette"]
        pool, weights = wheel["pool"], wheel["repeat_weights"]
        self.assertEqual(wheel["random_gift"]["6"], [[row] for row in pool])
        self.assertEqual(wheel["coin"], 50)
        self.assertEqual(sum(weights), 100)
        self.assertIn({"coin": 300}, pool)
        fixed = sum(row.get("coin", 0) for row in wheel["fixed_gift"].values())
        self.assertEqual(fixed, 1200)
        random_value = [row.get("coin", 0) for row in pool]
        self.assertEqual(sum(random_value) / len(pool) + fixed / 30, 101.25)
        repeat = sum(w * v for w, v in zip(weights, random_value)) / sum(weights) + fixed / 30
        self.assertEqual(repeat, 46.1)
        self.assertLess(repeat, wheel["coin"])

    def test_roulette_crossing_intro_and_paid_receipts_after_relogin(self):
        def seed(p):
            p.update(coin=10_000)
            return p, {}
        self.store.atomic_update(self.uid, seed)
        wheel = self.cfg["ploy_system_simple"]["roulette"]
        with patch("gameplay_economy.random") as draws:
            draws.choice.return_value = wheel["pool"][1]
            draws.choices.side_effect = lambda pool, weights, k: [pool[5]] * k
            start = self.state()
            one = self.rpc("roulette", num=1)
            self.assertEqual(one["coin"], start["coin"])
            self.assertEqual(one["gold"] - start["gold"], 50_000)
            for _ in range(2):
                self.rpc("roulette", num=10)
            self.login = self.store.login(self.id())
            before = self.state()
            crossed = self.rpc("roulette", num=10)
            self.assertEqual(crossed["coin"], before["coin"] - 500)
            self.assertEqual(crossed["gold"] - before["gold"], 9 * 50_000 + 150_000)
            self.assertEqual(draws.choice.call_count, 30)
            draws.choices.assert_called_once_with(wheel["pool"], weights=wheel["repeat_weights"], k=1)
            for tier, amount in (("5", 300_000), ("30", 2_000_000)):
                before = self.state()["gold"]
                result = self.rpc("roulette_lottery", level=tier)
                self.assertEqual(result["gift"], {"gold": amount})
                self.assertEqual(self.state()["gold"] - before, amount)
