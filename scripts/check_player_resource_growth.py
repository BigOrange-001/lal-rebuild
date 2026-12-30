"""Exercise in-memory activity receipts. Run with PYTHONPATH=server;scripts."""
import json
import random
import sqlite3
from unittest.mock import patch

from gameplay_roster import GameplayRosterEquipment
from gateway import load_game_config
from player_store import PlayerStore
from prepared_config import SOURCE


class Account:
    def __init__(self, doc, name, lv=1, vip=0):
        self.db = sqlite3.connect(":memory:")
        self.store = PlayerStore(self.db, doc)
        self.login = self.store.login(name)
        self.uid = self.login["uid"]
        self.seq = 0

        def seed(p):
            p.update(lv=lv, vip_lv=vip, coin=10_000)
            # Give enough energy to isolate each chapter's daily quota.
            p["energy"] = {"$date": self.store.clock.now() - 86400 * 7}
            p["attrs"]["energy_extra"] = 300
            return p, {}
        self.store.atomic_update(self.uid, seed)

    def state(self):
        return self.store.profile_raw(self.uid)

    def rpc(self, method, **params):
        self.seq += 1
        return self.store.dispatch({"method": "user." + method, "uid": self.uid,
                                    "sessionid": self.login["sessionid"],
                                    "params": {"actionID": str(self.seq), **params}})


def roulette(doc, cycles=100, seed=60):
    account = Account(doc, "roulette")
    changes = []
    with patch("gameplay_economy.random", random.Random(seed)):
        for _ in range(cycles):
            before = account.state()["coin"]
            for step in range(1, 11):
                account.rpc("roulette", num=1)
                if step in (1, 5, 10):
                    account.rpc("roulette_lottery", level=str(step))
            for _ in range(2):
                account.rpc("roulette", num=10)
            account.rpc("roulette_lottery", level="30")
            changes.append(account.state()["coin"] - before)
    account.db.close()
    return {"seed": seed, "cycles": cycles, "first_ten": changes[:10], "net_coin": sum(changes),
            "after_intro": sum(changes[1:]), "positive_cycles": sum(change > 0 for change in changes)}


def income(doc, tier, level, vip):
    account = Account(doc, f"income-{tier}", level, vip)
    roster = GameplayRosterEquipment.for_config(account.store, doc)
    team = [[iid, n, .2] for n, iid in enumerate(account.state()["team"][0][:3])]
    rows = {"tier": tier, "level": level, "vip": vip}
    for chapter in (102, 104, 105, 101):
        def refill(p):
            p["energy"] = {"$date": account.store.clock.now() - 86400 * 7}
            p["attrs"]["energy_extra"] = 120
            return p, {}
        account.store.atomic_update(account.uid, refill)
        cid = f"P_{chapter}_{tier}"
        before = account.state()
        # This measures paid-out loot on successful settlement, not power to
        # clear the encounter. Each chapter spends its own 120 energy budget.
        for _ in range(12):
            fight = account.rpc("pk_combat", cid=cid, diff=0, team=team)
            account.rpc("battle_finish", fight_id=fight["fight_id"], cid=cid, diff=0,
                        fight_kind="activity", sign=1, combat_star=3)
        after = account.state()
        if chapter == 102:
            rows["gold"] = after["gold"] - before["gold"]
        elif chapter == 104:
            rows["mark"] = after["mark"] - before["mark"]
            rows["washes"] = rows["mark"] // roster.simple["equip_wash_mark_cost"]
        elif chapter == 105:
            rows["books"] = len(after["my_equips"])
            rows["book_sale"] = sum(roster._equip_sell_rewards(item)[0] for item in after["my_equips"].values())
        else:
            cards = [hero for key, hero in after["avatars"].items() if key not in before["avatars"]]
            rows["xp"] = sum(roster._hero_offer_exp(card) for card in cards)
            rows["xp_feed_gold"] = (rows["xp"] + 9) // 10
    account.db.close()
    return rows


if __name__ == "__main__":
    doc = load_game_config(SOURCE)
    current = doc["cfg"]["ploy_system_simple"]["roulette"]
    # Same player actions, changing only the weight policy to compare coins.
    with patch.dict(current):
        current.pop("repeat_weights", None)
        print(json.dumps({"uniform": roulette(doc)}), flush=True)
    print(json.dumps({"current": roulette(doc)}), flush=True)
    for tier, level, vip in ((1, 1, 0), (3, 75, 5), (5, 125, 15)):
        print(json.dumps(income(doc, tier, level, vip)), flush=True)
