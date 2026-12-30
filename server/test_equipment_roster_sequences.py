"""Exercise player action sequences on a disposable account, through native RPCs."""
import sqlite3
import unittest
from pathlib import Path

from battle_engine import ReferenceBattle
from gameplay_common import grant_reward
from gateway import load_game_config
from material_stacks import equipment_slots
from player_store import GameplayFault, PlayerStore


CARRY = "A_1101_5|0"
RESERVE = "A_1001_5|1"
ARCHER = "A_1002_3|2"
SWORD = "E_1001_5"
ARMOR = "E_3001_5"
BOOK = "E_6504_5"


class RosterPlayerSequences(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = load_game_config(Path(__file__).resolve().parents[1] / "config/reconstruction/full-config.json")

    def setUp(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        self.store = PlayerStore(db, self.config)
        self.account = "roster-sequences"
        self.login = self.store.login(self.account)
        self.uid = self.login["uid"]
        self.action = 0

        def seed(p):
            p["avatars"] = {iid: dict(aid=iid, id=iid, lv=lv, phase=phase, slv=1, exp=0)
                            for iid, lv, phase in [(CARRY, 99, 2), (RESERVE, 99, 2), (ARCHER, 30, 0)]}
            p["team"] = [[None] * 6 for _ in range(3)]
            p["my_equips"] = {}
            p["attrs"].update(dn={"1": [1, None]}, team_num=0, sp=[500] * 6, culture_book=30)
            p["equip_soul"] = {eid: 640 for eid in (SWORD, ARMOR, BOOK)}
            p["avatar_soul"] = {"A_1002_3": 39, "A_1101_5": 320}
            p["fragment"] = {"equips": {ARMOR: [1] * 4}}
            return p, {}

        self.store.atomic_update(self.uid, seed)

    def rpc(self, method, **params):
        self.action += 1
        return self.store.dispatch({"method": "user." + method, "uid": self.uid,
                                    "sessionid": self.login["sessionid"],
                                    "params": {"actionID": str(self.action), **params}})

    def state(self):
        return self.store.profile_raw(self.uid)

    def test_eight_presets_follow_promoted_captains_and_destiny_cards(self):
        for slot in range(1, 9):
            team = [[], [], []]
            active = (slot - 1) % 3
            team[active] = [CARRY]
            self.rpc("fix_team", team=team, team_num=active, dn={"1": [1, RESERVE]})
            self.rpc("team_preset_save", slot=slot)
        captain = self.rpc("star_up", aid=CARRY, aids=[])["id"]
        destiny = self.rpc("star_up", aid=RESERVE, aids=[])["id"]
        for slot in range(8, 0, -1):
            result = self.rpc("team_preset_load", slot=slot)
            active = (slot - 1) % 3
            preset = result["attrs"]["team_presets"][slot - 1]
            self.assertEqual(result["team"][active][0], captain)
            self.assertEqual(result["attrs"]["dn"]["1"], [1, destiny])
            self.assertEqual(result["missing"]["missing_heroes"], 0)
            preview = preset["preview_squads"][active][0]
            self.assertEqual((preview["id"], preview["aid"]), (captain, "A_1101_6"))
            self.assertEqual(preset["preview"], preset["preview_squads"][0])

    def test_sell_last_copy_and_buy_same_hero_back_cannot_replace_a_saved_card(self):
        self.rpc("fix_team", team=[[ARCHER, CARRY], [], []])
        self.rpc("team_preset_save", slot=1)
        self.rpc("fix_team", team=[[CARRY], [], []])
        self.rpc("inventory_lock", kind="hero", id=ARCHER, locked=False)
        self.rpc("sell_avatars", aids=[ARCHER])
        repurchased = self.rpc("soul_exchange_avatar", aid="A_1002_3", num=1)["new_avatars"][0]["id"]
        loaded = self.rpc("team_preset_load", slot=1)
        self.assertEqual(loaded["team"][0][0], CARRY)
        self.assertEqual(loaded["missing"]["missing_heroes"], 1)
        self.assertFalse(loaded["avatars"][repurchased].get("lock"))

    def test_second_sale_of_stale_copy_cannot_sell_level_99_original(self):
        spare = self.rpc("soul_exchange_avatar", aid="A_1101_5", num=1)["new_avatars"][0]["id"]
        self.rpc("sell_avatars", aids=[spare])
        before = self.state()
        with self.assertRaises(GameplayFault) as caught:
            self.rpc("sell_avatars", aids=[spare])
        self.assertEqual(caught.exception.code, "UnknownHero")
        self.assertEqual(self.state(), before)
        self.assertEqual(before["avatars"][CARRY]["lv"], 99)

    def test_pending_talent_cannot_be_sold_then_applied_to_a_different_copy(self):
        self.rpc("get_avatar_talent", aid=RESERVE, sp_index=0)
        before = self.state()
        with self.assertRaises(GameplayFault) as caught:
            self.rpc("sell_avatars", aids=[RESERVE])
        self.assertEqual(caught.exception.code, "PendingOperation")
        self.assertEqual(self.state(), before)
        self.rpc("save_talent", is_save=False)
        self.rpc("sell_avatars", aids=[RESERVE])
        self.assertNotIn(RESERVE, self.state()["avatars"])

    def borrow_and_decompose(self):
        self.rpc("fix_team", team=[[CARRY], [RESERVE], []])
        eqid = self.rpc("soul_exchange_equip", eid=SWORD, num=1)["new_equips"][0]
        rows = [[None] * 7 for _ in range(6)]
        rows[0][0] = eqid
        self.rpc("equip_dress", squad_index=0, data=rows)
        self.rpc("team_preset_save", slot=1)
        self.rpc("equip_dress", squad_index=1, data=rows, allow_swap=True)
        self.rpc("team_preset_save", slot=8)
        self.rpc("inventory_lock", kind="equipment", id=eqid, locked=False)
        rows[0][0] = None
        self.rpc("equip_dress", squad_index=1, data=rows)
        self.rpc("equip_decompose", eqids=[eqid])
        return eqid

    def check_lost_sword(self):
        for slot in (8, 1):
            result = self.rpc("team_preset_load", slot=slot)
            self.assertEqual(result["missing"]["missing_equips"], 1)
            self.assertFalse(any(item.get("lock") for item in result["my_equips"].values()))
            self.assertFalse(any(any(row) for squad in result["squad_equips"] for row in squad))

    def test_new_weapon_cannot_be_auto_worn_and_locked_as_the_lost_sword(self):
        retired = self.borrow_and_decompose()
        self.rpc("soul_exchange_equip", eid=SWORD, num=1)
        self.check_lost_sword()
        for slot in (1, 8):
            self.rpc("team_preset_delete", slot=slot)
        self.assertEqual(self.rpc("soul_exchange_equip", eid=SWORD, num=1)["new_equips"], [retired])

    def test_crafted_armor_cannot_break_a_weapon_preset(self):
        self.borrow_and_decompose()
        self.rpc("compose_fragment", eid=ARMOR)
        self.check_lost_sword()

    def test_reward_armor_cannot_break_a_weapon_preset(self):
        self.borrow_and_decompose()

        def reward(p):
            grant_reward(p, {"items": [{"eid": ARMOR, "num": 2}]}, self.config)
            return p, {}

        self.store.atomic_update(self.uid, reward)
        self.check_lost_sword()

    def test_mailed_armor_cannot_break_a_weapon_preset(self):
        self.borrow_and_decompose()
        mail = self.store.send_mail(self.account, "装备", {"equip": {ARMOR: 2}}, "armor")
        self.store.claim(self.uid, mail)
        self.check_lost_sword()

    def test_real_exploration_loss_then_bench_promote_reselect_does_not_revive(self):
        self.rpc("exploration_make_army", aids=[CARRY, RESERVE, ARCHER])
        for stage in range(1, 13):
            fight = self.rpc("exploration_combat", team=[[ARCHER, 0, .2]])
            report = ReferenceBattle(fight["orgin_team_a"], fight["orgin_team_b"], seed=137 * stage).run()
            teams = {side: [{k: unit[k] for k in ("aid", "hp", "hp_max", "instance_id") if k in unit}
                            for unit in report[side]] for side in ("team_a", "team_b")}
            self.rpc("battle_finish", fight_kind="exploration", fight_id=fight["fight_id"],
                     metadata=fight["metadata"], sign=report["winner"], teams=teams)
            if report["team_a"][0]["hp"] == 0:
                break
            self.rpc("exploration_get_reward")
        self.assertEqual(self.state()["exploration"]["army"][ARCHER]["current_hp"], 0)
        self.rpc("exploration_make_army", aids=[CARRY])
        promoted = self.rpc("star_up", aid=ARCHER, aids=[])["id"]
        selected = self.rpc("exploration_make_army", aids=[promoted])
        self.assertEqual(selected["army"][promoted]["current_hp"], 0)
        with self.assertRaises(GameplayFault) as caught:
            self.rpc("exploration_combat", team=[[promoted, 0, .2]])
        self.assertEqual(caught.exception.code, "ExplorationHeroDefeated")

    def test_promote_exploration_member_after_returning_from_live_fight(self):
        self.rpc("exploration_make_army", aids=[CARRY, ARCHER])
        self.rpc("exploration_combat", team=[[ARCHER, 0, .2]])
        before = self.state()
        with self.assertRaises(GameplayFault) as caught:
            self.rpc("star_up", aid=ARCHER, aids=[])
        self.assertEqual(caught.exception.code, "ExplorationBattlePending")
        self.assertEqual(self.state(), before)
        self.rpc("exploration_start")
        promoted = self.rpc("star_up", aid=ARCHER, aids=[])["id"]
        state = self.state()["exploration"]
        self.assertEqual(state["combat_army"], [promoted])
        self.assertNotIn(ARCHER, state["army"])
        self.assertEqual(state["army"][promoted]["aid"], promoted)
        fight = self.rpc("exploration_combat", team=[[promoted, 0, .2]])
        self.assertEqual(fight["orgin_team_a"][0]["instance_id"], promoted)

    def test_pending_talent_follows_promoted_hero(self):
        chosen = self.rpc("get_avatar_talent", aid=RESERVE, sp_index=0)["talent"]["id"]
        promoted = self.rpc("star_up", aid=RESERVE, aids=[])["id"]
        self.rpc("save_talent", is_save=True)
        self.assertEqual(self.state()["avatars"][promoted]["talent"], chosen)

    def test_paid_cultivation_cannot_be_eaten_during_phase_up(self):
        first, second = self.rpc("soul_exchange_avatar", aid="A_1101_5", num=2)["new_avatars"]
        self.rpc("avatar_culture", aid=second["id"], num="10", type="culture_book")
        before = self.state()
        with self.assertRaises(GameplayFault) as caught:
            self.rpc("phase_up", aid=first["id"], aids=[second["id"]])
        self.assertEqual(caught.exception.code, "PendingOperation")
        self.assertEqual(self.state(), before)
        self.rpc("avatar_culture_save")
        self.assertNotIn("avatar_culture", self.state()["attrs"])

    def test_spare_books_do_not_block_crafting_exchange_or_mail(self):
        def seed(p):
            p["my_equips"] = {f"eq{i}": {"eid": BOOK, "lv": 1, "stat_roll_ppm": 1_000_000}
                              for i in range(1000)}
            return p, {}

        self.store.atomic_update(self.uid, seed)
        definitions = self.config["cfg"]["equip"]
        self.assertEqual(equipment_slots(self.state(), definitions), 2)
        self.rpc("soul_exchange_equip", eid=SWORD, num=1)
        self.rpc("compose_fragment", eid=ARMOR)
        mail = self.store.send_mail(self.account, "装备", {"equip": {ARMOR: 2, BOOK: 1}}, "armor")
        self.store.claim(self.uid, mail)
        self.assertEqual(equipment_slots(self.state(), definitions), 6)


if __name__ == "__main__":
    unittest.main()
