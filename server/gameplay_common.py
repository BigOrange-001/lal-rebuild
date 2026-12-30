"""Shared, transaction-local gameplay helpers."""
from __future__ import annotations
import random
import re
from game_calendar import LOCAL_TZ, game_day
from hero_workshop import allows_test_mail, ensure_regular_hero, is_workshop_offer
from inventory_locks import preset_ids
from player_store import GameplayFault

CURRENCIES = {"gold", "coin", "score", "medal", "mark"}


def record_coin_spend(profile, amount):
    """Count the gross brick cost once, even when the operation also grants bricks."""
    amount = int(amount)
    if amount > 0:
        attrs = profile.setdefault("attrs", {})
        attrs["spend_total"] = int(attrs.get("spend_total", 0)) + amount


def debit_wallet(profile, currency, amount):
    """Apply a validated purchase in the caller's profile transaction."""
    profile[currency] = int(profile.get(currency, 0)) - amount
    if currency == "coin":
        record_coin_spend(profile, amount)


MOD_HERO_SEQUENCE = "mod_avatar_next_seq"
_HERO_INSTANCE = re.compile(r"A_[0-9]+_[0-9]+\|([0-9]+)\Z")


def preserve_mod_hero_sequence(profile, config, history=(), *, minimum_next=0):
    """Reserve used instance suffixes inside the caller's profile transaction.

    The counter is player progress, rather than reversible Mod metadata. Once
    present it remains authoritative after disabling the last package. Vanilla
    saves without a counter retain their original allocation path.
    ``history`` can supply decoded receipt records when adopting an old save.
    """
    from mod_policy import runtime
    if MOD_HERO_SEQUENCE not in profile and not runtime(config):
        return None
    current = profile.get(MOD_HERO_SEQUENCE, 0)
    if type(current) is not int or not 0 <= current < 9_007_199_254_740_991:
        raise GameplayFault("InvalidProfile", "Mod hero instance sequence is invalid")

    def highest(value):
        if isinstance(value, str):
            match = _HERO_INSTANCE.fullmatch(value)
            return int(match.group(1)) if match else -1
        if isinstance(value, dict):
            return max((highest(item) for pair in value.items() for item in pair), default=-1)
        if isinstance(value, (list, tuple)):
            return max((highest(item) for item in value), default=-1)
        return -1

    # Scan all saved references once, before the first Mod mutation can remove
    # an instance. Thereafter the durable counter and current cards suffice.
    saved = profile if MOD_HERO_SEQUENCE not in profile else profile.get("avatars", {})
    if type(minimum_next) is not int or minimum_next < 0:
        raise GameplayFault("InvalidProfile", "Mod hero instance sequence seed is invalid")
    reserved = max(current, highest(saved) + 1, highest(history) + 1, minimum_next)
    if reserved >= 9_007_199_254_740_991:
        raise GameplayFault("HeroInstanceExhausted", "Hero instance sequence is exhausted")
    profile[MOD_HERO_SEQUENCE] = reserved
    return reserved


def next_hero_instance_id(profile, aid, config):
    sequence = preserve_mod_hero_sequence(profile, config)
    if sequence is None:
        sequence = max([int(value.get("id", "|0").rsplit("|", 1)[-1])
                        for value in profile.setdefault("avatars", {}).values()
                        if "|" in str(value.get("id", ""))] or [-1]) + 1
        # The last card can be sold, then bought back or promoted into the
        # same template. Its old preset and exploration HP belong to that copy.
        references = set(preset_ids(profile, "avatars"))
        exploration = profile.get("exploration")
        if isinstance(exploration, dict) and isinstance(exploration.get("health_ledger"), dict):
            references.update(exploration["health_ledger"])
        pending = profile.get("pending_limit_break")
        if isinstance(pending, dict) and isinstance(pending.get("candidate_ids"), list):
            references.update(iid for iid in pending["candidate_ids"] if isinstance(iid, str))
        reserved = {iid.rsplit("|", 1)[-1] for iid in references}
        while str(sequence) in reserved:
            sequence += 1
    else:
        profile[MOD_HERO_SEQUENCE] = sequence + 1
    return f"{aid}|{sequence}"


def equipment_instance_ids(profile):
    """Allocate the first free numbers, skipping missing items still named by presets."""
    owned = profile.setdefault("my_equips", {})
    reserved = set(preset_ids(profile, "my_equips"))
    index = 0
    while True:
        key = f"eq{index}"
        index += 1
        if key not in owned and key not in reserved:
            yield key


def skin_acquisition_blocked_ids(config=None):
    """Return the exact configured hero IDs blocked from new player grants."""
    cfg = config.get("cfg", config) if isinstance(config, dict) else {}
    simple = cfg.get("system_simple", {}) if isinstance(cfg, dict) else {}
    ids = simple.get("skin_acquisition_blocked_heroes", []) if isinstance(simple, dict) else []
    if not isinstance(ids, list) or any(not isinstance(aid, str) for aid in ids):
        raise GameplayFault("InvalidConfig", "Skin acquisition policy has an invalid ID list")
    return frozenset(ids)

def ensure_hero_acquirable(aid, config=None, *, allow_skin=False):
    """Check workshop exclusivity and skin restrictions before creating a hero instance."""
    from mod_policy import runtime, ensure_available
    if runtime(config):
        ensure_available(config, aid)
    ensure_regular_hero(config, aid)
    if allow_skin:
        return
    if aid in skin_acquisition_blocked_ids(config):
        raise GameplayFault("SkinAcquisitionRestricted", "This hero form is not available through player acquisition")

def _reward_hero_ids(reward):
    if not isinstance(reward, dict):
        return []
    found = []
    avatars = reward.get("avatar")
    if isinstance(avatars, dict):
        found.extend(str(aid) for aid in avatars)
    heroes = reward.get("heroes")
    if isinstance(heroes, list):
        found.extend(item.get("aid") for item in heroes if isinstance(item, dict) and isinstance(item.get("aid"), str))
    return found

def _reward_equip_ids(reward):
    if not isinstance(reward, dict):
        return []
    found = []
    items = reward.get("items")
    if isinstance(items, list):
        found.extend(item.get("eid") for item in items if isinstance(item, dict) and isinstance(item.get("eid"), str))
    equips = reward.get("equip")
    if isinstance(equips, dict):
        found.extend(str(eid) for eid in equips)
    return found

def equipment_exclusive_ids(config=None):
    """Return the configured exact gear IDs reserved for authorized mail."""
    cfg = config.get("cfg", config) if isinstance(config, dict) else {}
    simple = cfg.get("system_simple", {}) if isinstance(cfg, dict) else {}
    policy = simple.get("equipment_roll_policy", {}) if isinstance(simple, dict) else {}
    ids = policy.get("exclusive_ids", []) if isinstance(policy, dict) else []
    if not isinstance(ids, list) or any(not isinstance(eid, str) for eid in ids):
        raise GameplayFault("InvalidConfig", "Equipment exclusive policy has an invalid ID list")
    return frozenset(ids)

def grant_reward(profile, reward, config=None, *, allow_skin=False, allow_equipment_exclusive=False,
                 test_hero_claim=None, allow_test_hero_mail=False):
    """Apply positive currency/attribute rewards to a profile inside atomic_update."""
    if not isinstance(reward, dict):
        raise GameplayFault("InvalidReward", "Reward must be an object")
    from mod_policy import runtime, ensure_reward, reward_hero_ids
    if test_hero_claim is None:
        hero_mail = allow_test_hero_mail and set(reward) in ({"avatar"}, {"heroes"})
        for aid in reward_hero_ids(reward):
            if not (hero_mail and allows_test_mail(config, aid)):
                ensure_regular_hero(config, aid)
    elif (reward != {"heroes": [{"aid": test_hero_claim, "num": 1}]}
          or not is_workshop_offer(config, test_hero_claim)):
        raise GameplayFault("InvalidReward", "Invalid test hero claim reward")
    cfg = config.get("cfg", config) if isinstance(config, dict) else {}
    if runtime(config):
        # Saved rewards remain claimable when a source channel is disabled;
        # missing definitions freeze the claim without discarding its record.
        ensure_reward(config, reward)
        avatar_exp = reward.get("avatar_exp")
        if isinstance(avatar_exp, dict):
            owned = profile.get("avatars", {}).get(avatar_exp.get("hero_id"))
            if isinstance(owned, dict):
                from mod_policy import ensure_available
                ensure_available(config, owned.get("aid", avatar_exp["hero_id"]))
    if not isinstance(allow_skin, bool):
        raise GameplayFault("InvalidReward", "Skin acquisition override must be boolean")
    if not isinstance(allow_equipment_exclusive, bool):
        raise GameplayFault("InvalidReward", "Equipment acquisition override must be boolean")
    # Validate all hero IDs before applying any other reward field. This keeps
    # direct helper calls atomic as well as callers inside PlayerStore's SQL
    # transaction, even when the reward dictionary lists currency first.
    if not allow_skin:
        blocked = skin_acquisition_blocked_ids(cfg)
        denied = sorted(set(_reward_hero_ids(reward)) & blocked)
        if denied:
            raise GameplayFault("SkinAcquisitionRestricted", "This hero form is not available through player acquisition")
    if not allow_equipment_exclusive:
        denied = sorted(set(_reward_equip_ids(reward)) & set(equipment_exclusive_ids(cfg)))
        if denied:
            raise GameplayFault("ExclusiveEquipmentRestricted", "This equipment is available only through authorized mail")
    for key, value in reward.items():
        if key in CURRENCIES:
            if type(value) is not int or value < 0:
                raise GameplayFault("InvalidReward", "Currency rewards must be nonnegative integers")
            profile[key] = int(profile.get(key, 0)) + value
        elif key == "exp":
            if type(value) is not int or value < 0:
                raise GameplayFault("InvalidReward", "Player experience must be a nonnegative integer")
            simple = cfg.get("system_simple", {}) if isinstance(cfg, dict) else {}
            exp_cfg = simple.get("exp_config", [100, 1.2, 1, 125])
            cap = int(exp_cfg[3]) if len(exp_cfg) > 3 else 125
            level = max(1, int(profile.get("lv", 1)))
            total = int(profile.get("exp", 0)) + value
            up_exp = simple.get("up_exp", {})
            while level < cap:
                required = None
                override = up_exp.get(str(level + 1), up_exp.get(level + 1)) if isinstance(up_exp, dict) else None
                if type(override) in (int, float) and override > 0:
                    required = int(override)
                if required is None:
                    required = int(exp_cfg[0] * level * level + exp_cfg[1] * level + exp_cfg[2])
                if total < required:
                    break
                total -= required
                level += 1
            profile["lv"] = level
            profile["exp"] = total
        elif key == "attrs":
            if not isinstance(value, dict):
                raise GameplayFault("InvalidReward", "attrs reward must be an object")
            attrs = profile.setdefault("attrs", {})
            for attr, amount in value.items():
                if attr == "box_key":
                    current_box_key = attrs.get(attr, 0)
                    if not isinstance(current_box_key, dict):
                        if type(current_box_key) is not int or current_box_key < 0:
                            raise GameplayFault("InvalidReward", "Stored box_key must be a nonnegative count or native box/key map")
                        current_box_key = {
                            "box": {"num": 0, "last_time": None},
                            "key": {"num": current_box_key, "last_time": None},
                        }
                        attrs[attr] = current_box_key
                if attr in {"dust", "sp"}:
                    values = amount if isinstance(amount, list) else [amount]
                    simple = cfg.get("system_simple", {}) if isinstance(cfg, dict) else {}
                    talent_config = simple.get("talent_config") if isinstance(simple, dict) else None
                    color_count = max(4, len(talent_config)) if isinstance(talent_config, (list, tuple)) else 4
                    if attr == "sp" and not isinstance(talent_config, (list, tuple)):
                        color_count = 6
                    max_values = color_count if attr == "sp" else 4
                    if not 1 <= len(values) <= max_values or any(type(n) is not int or n < 0 for n in values):
                        raise GameplayFault("InvalidReward", "dust/sp rewards must fit configured colors and contain nonnegative integers")
                    current = attrs.get(attr, [0, 0, 0, 0])
                    if not isinstance(current, list): current = [int(current), 0, 0, 0]
                    current = current + [0] * max(0, max_values - len(current))
                    for i, n in enumerate(values): current[i] += n
                    attrs[attr] = current
                elif isinstance(amount, dict):
                    current = attrs.setdefault(attr, {})
                    if attr == "box_key":
                        for box_kind, count in amount.items():
                            if box_kind not in {"box", "key"} or type(count) is not int or count < 0:
                                raise GameplayFault("InvalidReward", "box_key rewards must map box/key to nonnegative integers")
                            entry = current.get(box_kind)
                            if not isinstance(entry, dict): entry = current[box_kind] = {"num": 0, "last_time": None}
                            entry["num"] = int(entry.get("num", 0)) + count
                            entry.setdefault("last_time", None)
                    else:
                        if not isinstance(current, dict): raise GameplayFault("InvalidReward", "Mapped attribute reward requires a mapped attribute")
                        for item_id, count in amount.items():
                            if type(count) is not int or count < 0: raise GameplayFault("InvalidReward", "Mapped attribute rewards must be nonnegative integers")
                            current[str(item_id)] = int(current.get(str(item_id), 0)) + count
                else:
                    if type(amount) is not int or amount < 0:
                        raise GameplayFault("InvalidReward", "Attribute rewards must be nonnegative integers")
                    current = attrs.get(attr, 0)
                    if attr == "box_key":
                        if amount == 0: continue
                        entry = current["key"]
                        if not isinstance(entry, dict): entry = current["key"] = {"num": 0, "last_time": None}
                        entry["num"] = int(entry.get("num", 0)) + amount
                        entry.setdefault("last_time", None)
                    elif isinstance(current, list):
                        if not current: current.append(0)
                        current[0] += amount
                    elif isinstance(current, dict):
                        if amount == 0: continue
                        raise GameplayFault("InvalidReward", "Mapped attribute reward requires a mapped amount")
                    else: attrs[attr] = int(current) + amount
        elif key in {"avatar_soul", "equip_soul"}:
            if not isinstance(value, dict): raise GameplayFault("InvalidReward", "Soul rewards must be keyed by configured ids")
            target = profile.setdefault(key, {})
            for item_id, amount in value.items():
                if type(amount) is not int or amount < 0: raise GameplayFault("InvalidReward", "Soul amounts must be nonnegative integers")
                target[str(item_id)] = int(target.get(str(item_id), 0)) + amount
        elif key == "culture_book":
            if type(value) is not int or value < 0: raise GameplayFault("InvalidReward", "Culture book reward must be a nonnegative integer")
            attrs = profile.setdefault("attrs", {}); attrs["culture_book"] = int(attrs.get("culture_book", 0)) + value
        elif key == "dn_stone":
            if type(value) is not int or value < 0: raise GameplayFault("InvalidReward", "Demon stone reward must be a nonnegative integer")
            attrs = profile.setdefault("attrs", {}); attrs["dn_stone"] = int(attrs.get("dn_stone", 0)) + value
        elif key == "avatar":
            if not isinstance(value, dict): raise GameplayFault("InvalidReward", "Avatar reward must map ids to counts")
            grant_reward(profile, {"heroes": [{"aid": str(aid), "num": int(amount)} for aid, amount in value.items()]},
                         config, allow_skin=allow_skin, allow_equipment_exclusive=allow_equipment_exclusive,
                         allow_test_hero_mail=allow_test_hero_mail)
        elif key == "equip":
            if not isinstance(value, dict): raise GameplayFault("InvalidReward", "Equipment reward must map ids to counts")
            grant_reward(profile, {"items":[{"eid":str(eid),"num":int(amount)} for eid,amount in value.items()]}, config, allow_skin=allow_skin, allow_equipment_exclusive=allow_equipment_exclusive)
        elif key == "heroes":
            definitions = cfg.get("avatar", {}) if isinstance(cfg, dict) else {}
            avatars = profile.setdefault("avatars", {})
            if not isinstance(value, list): raise GameplayFault("InvalidReward", "heroes reward must be an array of {aid,num} records")
            total = 0
            for item in value:
                if not isinstance(item, dict) or not isinstance(item.get("aid"), str): raise GameplayFault("InvalidReward", "Hero reward requires an aid")
                aid = item["aid"]; count = item.get("num", 1)
                if aid not in definitions: raise GameplayFault("UnknownAvatar", "Hero reward id is not configured: " + aid)
                if type(count) is not int or not 1 <= count <= 100: raise GameplayFault("InvalidReward", "Hero reward count must be 1 to 100")
                total += count
            attrs = profile.setdefault("attrs", {})
            from material_stacks import roster_slots, roster_slots_after
            # Untouched material copies share one slot per stack (material_stacks).
            current_count = roster_slots(profile)
            needed_count = roster_slots_after(profile, [(item["aid"], item.get("num", 1)) for item in value])
            stored_capacity = attrs.get("avatar_len", 0)
            if type(stored_capacity) is not int or stored_capacity < 0: stored_capacity = 0
            simple = cfg.get("system_simple", {}) if isinstance(cfg, dict) else {}
            len_cfg = simple.get("avatar_len", [0,20,100,1000,1]) if isinstance(simple, dict) else [0,20,1000,1000,1]
            configured_max = int(len_cfg[3]) if isinstance(len_cfg, (list,tuple)) and len(len_cfg) > 3 and type(len_cfg[3]) is int else 1000
            capacity = max(current_count, stored_capacity)
            if "avatar_len" not in attrs:
                capacity = max(capacity, configured_max)
            if needed_count > capacity:
                raise GameplayFault("AvatarCapacity", "Hero inventory has no free slots")
            attrs["avatar_len"] = capacity
            for item in value:
                aid = item["aid"]; count = item.get("num", 1)
                for _ in range(count):
                    iid = next_hero_instance_id(profile, aid, config)
                    avatars[iid] = {"id":iid,"aid":iid,"lv":1,"slv":1,"exp":0,"hp":0,"ap":0,"de_ph":0,"de_ma":0,"phase":0,"morph":0,"love_exp":0,"equips":[]}
            # Mail owns an existing transaction rather than atomic_update;
            # record acquisition at the shared grant source as well.
            from roguelite_abyss import normalize_account
            normalize_account(profile,cfg)
        elif key == "items":
            definitions = cfg.get("equip", {}) if isinstance(cfg, dict) else {}
            equipment = profile.setdefault("my_equips", {})
            if not isinstance(equipment, dict):
                raise GameplayFault("InvalidProfile", "Equipment inventory has an invalid shape")
            if not isinstance(value, list): raise GameplayFault("InvalidReward", "items reward must be an array of {eid,num} records")
            for item in value:
                if not isinstance(item, dict) or not isinstance(item.get("eid"), str): raise GameplayFault("InvalidReward", "Equipment reward requires an eid")
                eid = item["eid"]; count = item.get("num", 1)
                if eid not in definitions: raise GameplayFault("UnknownEquipment", "Equipment reward id is not configured: " + eid)
                if type(count) is not int or not 1 <= count <= 100: raise GameplayFault("InvalidReward", "Equipment reward count must be 1 to 100")
            simple = cfg.get("system_simple", {}) if isinstance(cfg, dict) else {}
            equip_cfg = simple.get("equip_config", [100]) if isinstance(simple, dict) else [100]
            capacity = int(equip_cfg[0]) if isinstance(equip_cfg, (list, tuple)) and equip_cfg and type(equip_cfg[0]) is int else 100
            from material_stacks import equipment_slots_after
            # Spare untouched skill books share one slot per stack (material_stacks).
            if equipment_slots_after(profile, definitions, [(item["eid"], item.get("num", 1)) for item in value]) > capacity:
                raise GameplayFault("EquipCapacity", "Equipment inventory has no free slots")
            # Validate the complete reward and available storage before mutating so
            # a multi-item bundle is all-or-nothing even for direct helper callers.
            instance_ids = equipment_instance_ids(profile)
            for item in value:
                eid = item["eid"]; count = item.get("num", 1)
                for _ in range(count):
                    key_id = next(instance_ids)
                    definition = definitions[eid]
                    is_book = int(definition.get("type", 0)) == 6
                    policy = simple.get("equipment_roll_policy", {}) if isinstance(simple, dict) else {}
                    exclusive = set(policy.get("exclusive_ids", [])) if isinstance(policy, dict) else set()
                    from equipment_growth_v2 import roll_for_new_item, stamp_new_affixes
                    equipment[key_id] = {"eid":eid,"lv":1,"slv":0,"sexp":0,"new_4attrs":{"hit":0,"flee":0,"crit":0,"tough":0},"halo":{"lv":0,"exp":0},"haloLv":0,"haloExp":0,"alchemy":[0,0],"rune_lv":0,"magic_stage5":0,"stat_roll_ppm":1_000_000 if is_book else roll_for_new_item(random.SystemRandom(), eid in exclusive),"equipment_v2_version":1,"wash_schema_version":1}
                    stamp_new_affixes(equipment[key_id], definition)
        elif key == "avatar_exp":
            if not isinstance(value, dict) or not isinstance(value.get("hero_id"), str) or type(value.get("amount")) is not int or value["amount"] < 0:
                raise GameplayFault("InvalidReward", "avatar_exp requires hero_id and a nonnegative amount")
            avatar = profile.setdefault("avatars", {}).get(value["hero_id"])
            if avatar is None: raise GameplayFault("UnknownAvatar", "Cannot award experience to an unknown avatar")
            avatar["exp"] = int(avatar.get("exp", 0)) + value["amount"]
        else:
            raise GameplayFault("UnsupportedReward", "Unsupported reward field: " + str(key))
    return profile
