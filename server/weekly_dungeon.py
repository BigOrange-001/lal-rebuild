"""Weekly three-stage encounters using the native activity battle and reward protocol."""
from datetime import timedelta

from game_calendar import local_datetime
from gameplay_common import equipment_exclusive_ids
from player_store import GameplayFault


# The stable ID is also the key used by existing activity score and gift panels.
CHAPTERS = (
    ("P_401", "山隘哨所", "拉莫斯", 200_000),
    ("P_402", "断桥防线", "塔里克", 350_000),
    ("P_403", "灰港封锁", "格雷福斯", 700_000),
    ("P_404", "废城铁壁", "墨菲特", 1_500_000),
    ("P_405", "沙海前锋", "希维尔", 10_000_000),
    ("P_406", "铸造区暴动", "布里茨", 15_000_000),
    ("P_407", "密林伏击", "奈德丽", 25_000_000),
    ("P_408", "沉船湾", "厄运小姐", 40_000_000),
    ("P_409", "地底回声", "扎克", 60_000_000),
    ("P_410", "暗影哨塔", "莫甘娜", 80_000_000),
    ("P_411", "裂隙要塞", "卡萨丁", 90_000_000),
    ("P_412", "流沙王庭", "阿兹尔", 100_000_000),
)
CHAPTER_IDS = frozenset(row[0] for row in CHAPTERS)
KIND = "weekly_dungeon"


def week_key(now):
    day = local_datetime(now)
    monday = (day - timedelta(days=day.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    return int(monday.timestamp())


def refresh(profile, now):
    records = profile.setdefault("records", {})
    week = week_key(now)
    if records.get(KIND) == week:
        return
    for chapter in CHAPTER_IDS:
        profile.get("combat_score", {}).get("ploy", {}).pop(chapter, None)
        profile.get("ploy_cids", {}).pop(chapter, None)
        for number in range(1, 4):
            cid = f"{chapter}_{number}"
            records.get("combat_ploy", {}).pop(cid, None)
            records.get("daily_stage_attempts", {}).get("combat_ploy", {}).pop(cid, None)
    claims = records.get("pass_battle_gift", {}).get("-1")
    if isinstance(claims, list):
        claims[:] = [chapter for chapter in claims if chapter not in CHAPTER_IDS]
    records[KIND] = week


def check_entry(profile, cid, now):
    refresh(profile, now)
    chapter, _, number = cid.rpartition("_")
    cleared = profile.get("ploy_cids", {}).get(chapter, [])
    if cid in cleared:
        raise GameplayFault("WeeklyAlreadyCleared", "本周已经通关该关卡。")
    if int(number) > 1 and f"{chapter}_{int(number) - 1}" not in cleared:
        raise GameplayFault("WeeklyStageLocked", "请先通关本周的上一关。")


def apply_weekly_dungeons(document):
    from campaign_expansion_106 import HEROES, MINIONS, fit_roster
    from equipment_elite_drop import policy_from_config
    from pve_formation import stagger_lane_offsets

    cfg = document["cfg"]
    chapters, stages = cfg["battle_ploy"], cfg["combat_ploy"]
    template = chapters["P_300"]
    gifts = cfg["pass_battle_gift"].setdefault("-1", {})
    blocked = set(equipment_exclusive_ids(cfg))
    equipment_policy = policy_from_config(cfg)
    ordinary_pools = equipment_policy['pools_by_quality']
    troops = list(MINIONS.values())
    for index, (chapter, title, boss, base_power) in enumerate(CHAPTERS):
        if chapter in chapters and chapters[chapter].get("activity_kind") != KIND:
            raise ValueError(f"Weekly dungeon chapter ID collision: {chapter}")
        chapters[chapter] = dict(template, id=chapter, name=title, combat=3,
                                 index=100 + index, activity_kind=KIND, status_activity=0,
                                 info="周一零点重置。每关每周可胜一次，三关九星可领章节宝箱。")
        gifts[chapter] = {"need_star": 9, "gift": {"coin": 200 + 50 * index}}
        for tier, label in enumerate(("前哨", "合围", "决战"), 1):
            cid = f"{chapter}_{tier}"
            power = base_power * 10 ** (tier - 1)
            companions = [HEROES[CHAPTERS[(index + tier + offset) % len(CHAPTERS)][2]]
                          for offset in range(4)]
            aids = [HEROES[boss], *companions, *(troops[(index + tier + i) % 4] for i in range(7))]
            team = [[aid, 99, 10, i % 3, .45 - .11 * (i // 3), int(i == 0), 0, 0, ""]
                    for i, aid in enumerate(aids)]
            stagger_lane_offsets(team)
            stats, actual = fit_roster(cfg, team, power)
            quality = min(6, tier + 1 + index // 5)
            candidates = cfg['equip'] if tier == 3 else ordinary_pools[str(quality)]
            pool = sorted(eid for eid in candidates if eid not in blocked
                          and cfg['equip'][eid]['quality'] == quality
                          and (cfg['equip'][eid]['type'] == 6) == (tier == 3))
            if not pool:
                raise ValueError(f"Empty weekly equipment pool for {cid}")
            coins = (index + 1) * (10, 20, 40)[tier - 1]
            stages[cid] = dict(id=cid, name=title + "·" + label, line=[3, ["m002", "m003", "m004"]],
                               team1=[], team2=team, win=[-2], energy=10, exp=0, gold=0, ulv=1,
                               limit=[1], pre=[], new_4attrs=[0]*4, equip_drop=[], index=tier,
                               indexID_s=tier, status_activity=0, activity_kind=KIND,
                               recommended_power=power, recommended_power_by_diff={"0": power},
                               enemy_snapshot_power=actual, enemy_unit_stats_by_diff={"0": stats},
                               reward={"coin": coins}, weekly_equips=pool, weekly_equip_count=2, sweep_disabled=True,
                               info=f"每周限通关一次。奖励{coins}金砖和两件{quality}星" + ("符印。" if tier == 3 else "装备。"),
                               reward_note=f"{coins}金砖，两件随机{quality}星" + ("符印" if tier == 3 else "装备"))
    for holder in (document, document.get("pve", {})):
        holder.update(battle_ploy=chapters, combat_ploy=stages)
