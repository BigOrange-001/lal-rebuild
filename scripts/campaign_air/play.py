"""Replay saved teams in the compiled AIR client using disposable accounts.

Default mode replays the recorded sample for each plan. --chain plays
a single account using server-issued seeds and forwards the exact AIR
settlement request to the local PvE service, one wave at a time.
"""

import argparse
import copy
import json
from pathlib import Path
import random
import sqlite3
import subprocess
import tempfile
import shutil

from prepare import HERE, TOOLS, WORK
from isolated import run_air
from gameplay_combat import GameplayCombat
from gameplay_energy import energy_state
from gameplay_competition import GameplayCompetition
from gameplay_roster import GameplayRosterEquipment
from gateway import load_game_config
from player_store import PlayerStore
from prepared_config import SOURCE
from squad_roster import normalize_equipment

APP = """<application xmlns="http://ns.adobe.com/air/application/51.4">
<id>org.lal.local.campaign.ID</id><versionNumber>1.0.0</versionNumber><filename>Play</filename>
<initialWindow><content>Play.swf</content><visible>false</visible></initialWindow></application>"""


def deploy(profile, route, kits):
    """Equip a fixed test bench. No progression or battle result is written here."""
    profile.update(team=[], squad_equips=[], avatars={}, my_equips={}, abyss_relics={})
    profile["attrs"]["team_num"] = 0
    formations = []
    for i, (cards, kit_id) in enumerate(zip(route["cards"], route["kits"], strict=True)):
        members = []
        rows = []
        for j, (number, form, lane, pos, lv, slv, *_) in enumerate(cards):
            rarity = route["rarity"][i][j] if "rarity" in route else 6
            aid = f"A_{number}_{rarity}"
            iid = f"{aid}|{i*6+j}"
            profile["avatars"][iid] = dict(id=iid, aid=aid, lv=lv, slv=slv, phase=0, morph=0,
                                          unlocked_forms=["spec1", "spec2"] if rarity == 6 else [],
                                          battle_form=("balanced", "spec1", "spec2")[form])
            if route.get("training") and route["training"][i]:
                profile["avatars"][iid].update(route["training"][i][j])
            members.append(iid)
            rows.append([iid, lane, pos])
        profile["team"].append(members + [None] * (6 - len(members)))
        formations.append(rows)
        kit = kits[kit_id]
        for key, relic in kit.get("relics", {}).items():
            rid = f"{i}-{key}"
            profile["abyss_relics"][rid] = dict(relic, id=rid)
        profile["my_equips"].update({f"{i}-{key}": copy.deepcopy(item)
                                     for key, item in kit["equipment"].items()})
        profile["squad_equips"].append([[f"{i}-{key}" if key else None for key in row]
                                        for row in kit["gear"]])
    while len(profile["team"]) < 3:
        profile["team"].append([None] * 6)
        profile["squad_equips"].append([])
    normalize_equipment(profile)
    if len(formations) == 1:
        return dict(team=formations[0], team_num=0)
    return dict(wave_teams=formations, squad_order=list(range(len(formations))))


def make_user(store, cid):
    uid = store.login("offline-campaign")["uid"]

    def start(p):
        p.update(lv=125, vip_lv=15, cid="M_060_5", hid=cid)
        p["attrs"]["dn"] = {}
        return p, {}

    store.atomic_update(uid, start)
    return uid


def native(cfg, user, jobs, tools):
    with tempfile.TemporaryDirectory(dir=WORK) as folder:
        dest = Path(folder)
        app = dest / "app"
        app.mkdir()
        shutil.copyfile(WORK / "Play.swf", app / "Play.swf")
        (app / "app.xml").write_text(APP.replace(".ID", "." + dest.name.replace("_", "")), "utf8")
        tables = {k: cfg.get(k) for k in ("system_simple", "avatar", "talent", "equip")}
        tables["skill"] = {k: v for k, v in cfg["skill"].items() if not k.startswith("S_ABYSS")}
        for job in jobs:
            for unit in job["start"]["orgin_team_a"]:
                for field in ("skill", "leader_skill", "passive_skill"):
                    skill = (unit.get(field) or {}).get("skid", "")
                    if skill.startswith("S_ABYSS"):
                        tables["skill"][skill] = cfg["skill"][skill]
        tables["combat_main"] = {x["start"]["cid"]: cfg["combat_main"][x["start"]["cid"]] for x in jobs}
        data = dict(user=user, jobs=jobs, cfg=tables)
        (app / "sample.json").write_text(json.dumps(data, ensure_ascii=False, default=str), "utf8")
        run_air([tools / "air-sdk/bin/adl64.exe", "-nodebug", "-profile", "extendedDesktop",
                 app / "app.xml", app], cwd=app, timeout=240 + 12*sum(len(j["seeds"]) for j in jobs))
        rows = [json.loads(line) for line in (dest / "native-results.jsonl").read_text("utf8").splitlines()]
        for row in rows:
            if row.get("error"):
                raise RuntimeError(row)
        if [(r["job"], r["trial"]) for r in rows] != [
                (i, k) for i, job in enumerate(jobs) for k in range(len(job["seeds"]))]:
            raise RuntimeError("AIR did not return every requested result")
        return rows


def case(cfg, cid, number, start, seeds):
    stage = cfg["combat_main"][cid]
    part = stage.get("waves", [stage])[number]
    return dict(stage={**part, "id": cid}, start=start, seeds=seeds)


def chain(doc, store, uid, selected, kits, args):
    combat = GameplayCombat(store, doc)
    power = GameplayCompetition(store, doc)._team_power
    for cid, team in selected.items():
        def swap(p):
            if p["hid"] != cid:
                raise RuntimeError(f"Unsolved stage {p['hid']} before {cid}")
            return p, deploy(p, team, kits)

        formation, _ = store.atomic_update(uid, swap)
        for attempt in range(1, args.attempts+1):
            energy = energy_state(store.profile_raw(uid), doc, store.clock.now())
            cost = int(doc["cfg"]["combat_main"][cid]["energy"])
            if energy["current"] < cost:
                if cost > energy["max"]:
                    raise RuntimeError("Stage costs more than natural energy cap")
                wait = (cost - energy["current"]) * energy["interval"] - energy["progress"]
                store.clock.advance(wait)  # This store uses a private in-memory SQLite database.
                print("Regenerated energy after", wait, "simulated seconds", flush=True)
            battle = combat.dispatch(uid, "user.pk_combat", dict(cid=cid, diff=1, **formation))
            for w, our_power in enumerate(team["power"]):
                if (power(battle["orgin_team_a"]), power(battle["orgin_team_b"])) != (our_power, team["enemies"][w]):
                    raise RuntimeError(f"Team power mismatch in {cid} wave {w+1}")
                job = case(doc["cfg"], cid, w, battle, [battle["seed"]])
                # An AIR startup timeout must not spend more energy, redraw
                # the opponent, or change the server-issued seed.
                try:
                    row, = native(doc["cfg"], store.profile_raw(uid), [job], args.tools)
                except subprocess.TimeoutExpired:
                    print(cid, "retrying timed-out wave", w+1, "same seed", battle["seed"], flush=True)
                    row, = native(doc["cfg"], store.profile_raw(uid), [job], args.tools)
                request = row["request"]
                assert request["fight_id"] == battle["fight_id"] and request["cid"] == cid
                try:
                    reply = combat.dispatch(uid, "user.pve_finish", request)
                except Exception:
                    path = WORK / f"{cid}-wave-{w+1}-rejected-{battle['seed']}.json"
                    path.write_text(json.dumps(request, ensure_ascii=False), "utf8")
                    print("Rejected AIR settlement saved to", path, flush=True)
                    raise
                print(cid, attempt, w+1, battle["seed"], row["winner"], row["round"], row["stars"],
                      store.profile_raw(uid)["hid"], flush=True)
                if row["winner"] != 1:
                    break
                if w+1 < len(team["power"]):
                    battle = reply["multi_wave"]["next_battle"]
            if row["winner"] == 1:
                break
        else:
            raise RuntimeError(f"Stopped at {cid} after {args.attempts} attempts")

def verify(doc, store, uid, selected, kits, args):
    combat = GameplayCombat(store, doc)
    roster = GameplayRosterEquipment.for_config(store, doc)
    power = GameplayCompetition(store, doc)._team_power
    cfg = doc["cfg"]
    for cid, team in selected.items():
        profile = store.profile_raw(uid)
        params = deploy(profile, team, kits)
        stage = cfg["combat_main"][cid]
        count = len(team["power"])
        waves = stage.get("waves", [stage])
        start_seed = args.seed if args.seed is not None else team["base"]
        trials = args.seeds or team.get("trials", 100)
        if args.trial and args.trial > trials:
            raise ValueError(f"{cid} only has {trials} trials")
        draws = random.Random(start_seed).sample(range(1, 2**31-1), count*trials)
        if count > 1:
            prepared, _ = combat._prepare_campaign_waves(
                profile, params, waves, cid, 1, draws[0], roster.battle_attributes)
            squads = prepared["teams"]
        else:
            from battle_engine import serialize_player_team
            squads = [serialize_player_team(cfg, profile, 0, params["team"], roster.battle_attributes)]
        jobs = []
        for w, own in enumerate(squads):
            _, a, b = combat._battle_wave(waves[w], cid, 1, False, own)
            actual = [power(a), power(b)]
            if actual != [team["power"][w], team["enemies"][w]]:
                raise ValueError(f"{cid} wave {w+1} power changed to {actual}")
            start = dict(cid=cid, diff=1, fight_id="replay", fight_kind="main_hard",
                         metadata=dict(cid=cid, diff=1), orgin_team_a=a, orgin_team_b=b)
            if count > 1:
                start["multi_wave"] = dict(index=w, count=count)
            seeds = draws[w*trials:(w+1)*trials]
            if team.get("offset"):
                seeds = random.Random(start_seed + w*team["offset"]).sample(range(1, 2**31-1), trials)
            if args.trial:
                seeds = [seeds[args.trial-1]]
            jobs.append(case(cfg, cid, w, start, seeds))
        if args.validate:
            print(cid, "verified", count, "wave formations and power values")
            continue
        rows = native(cfg, profile, jobs, args.tools)
        won = [{r["trial"] for r in rows if r["job"] == w and r["winner"] == 1} for w in range(count)]
        successes = sorted(k+1 for k in set.intersection(*won))
        suffix = ""
        if args.trial:
            successes = [args.trial] if successes else []
            suffix = f"-trial-{args.trial}"
        elif args.seed is not None:
            suffix = f"-seed-{args.seed}"
        print(cid, "power", team["power"], "waves", [len(x) for x in won], "full", len(successes),
              "/", len(jobs[0]["seeds"]), flush=True)
        (WORK / (cid + suffix + ".json")).write_text(json.dumps(dict(
            seeds=[j["seeds"] for j in jobs], won=successes, results=rows), ensure_ascii=False), "utf8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first", help="First elite stage, e.g. M_031_1")
    parser.add_argument("last", nargs="?")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--chain", action="store_true")
    mode.add_argument("--validate", action="store_true", help="Only check team assembly and power")
    mode.add_argument("--trial", type=int, help="Replay a single 1-based trial across all waves")
    parser.add_argument("--attempts", type=int, default=30)
    parser.add_argument("--seeds", type=int, help="Override the saved number of trials per stage")
    parser.add_argument("--seed", type=int)
    parser.add_argument("--tools", type=Path, default=TOOLS)
    args = parser.parse_args()
    if any(k is not None and k < 1 for k in (args.attempts, args.seeds, args.trial)):
        parser.error("Expected positive trial counts")
    if args.chain and (args.seed is not None or args.seeds is not None):
        parser.error("--chain always uses server-issued seeds")
    data = json.loads((HERE / "teams.json").read_text("utf8"))
    last = args.last or args.first
    selected = {k: v for k, v in data["stages"].items() if args.first <= k <= last}
    if not selected or args.first not in selected or last not in selected:
        parser.error("Requested stage missing from the tested lineup file")
    doc = load_game_config(SOURCE)
    db = sqlite3.connect(":memory:")
    try:
        store = PlayerStore(db, doc)
        uid = make_user(store, args.first)
        (chain if args.chain else verify)(doc, store, uid, selected, data["kits"], args)
    finally:
        db.close()


if __name__ == "__main__":
    main()
