import json
from fractions import Fraction
from pathlib import Path

from ..const.filepath import (
    ACTIVITY_TABLE,
    ITEM_TABLE,
    OPENING_STAGE_DROP_CALIBRATION,
    OPENING_STAGE_DROP_DEFAULTS,
    RETRO_TABLE,
    STAGE_TABLE,
    ZONE_TABLE,
)
from ..tool.stage_drop_defaults import drop_class_key
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from .hand_table import BAND_NAMES, HAND_SECTIONS, fixed_gold_row_present, hand_section
from ..user.profile_cosmetics import (
    COSMETIC_TYPES,
    CosmeticGrantResult,
    grant_opening_cosmetic,
)
from ..side_story.events import (
    CURRENT_ACTIVITY,
    activity_token_ids,
    first_clear_tokens,
    grant_side_story_token,
    has_complete_token_row,
    is_side_story_token,
    rule_token_count,
    side_story_battle_token,
    side_story_stage_activity,
)


STAGE_DROPS_PATH = Path("admin_data/stage_drops.json")
DROP_BANDS = BAND_NAMES
FIRST_CLEAR_NO_STAGE = "首通代币表项的关卡不在当前关卡表。"
FIRST_CLEAR_NO_TOKEN = "首通代币表项的关卡没有对应活动代币的首通掉落。"
GOLD_NO_CONFIG = "龙门币表项的关卡不在当前关卡表，或区域、固定龙门币掉落与当前关卡表不符。"
DROP_CHANNELS = {
    "NORMAL": "rewards",
    "ADDITIONAL": "additionalRewards",
    "SPECIAL": "unusualRewards",
}
STATUS_REWARD_FIELDS = {
    "GOLD": "gold",
    "DIAMOND_SHD": "diamondShard",
    "TKT_RECRUIT": "recruitLicense",
    "TKT_INST_FIN": "instantFinishTicket",
    "TKT_GACHA": "gachaTicket",
    "TKT_GACHA_10": "tenGachaTicket",
    "CLASSIC_TKT_GACHA": "classicGachaTicket",
    "CLASSIC_TKT_GACHA_10": "classicTenGachaTicket",
    "HGG_SHD": "hggShard",
    "LGG_SHD": "lggShard",
    "CLASSIC_SHD": "classicShard",
}


def grant_battle_item(player_data, item, enforce_furniture_cap=True, activity_id=CURRENT_ACTIVITY):
    item_type, item_id, count = item["type"], item["id"], item["count"]
    if item_type == "ACTIVITY_ITEM":
        return grant_side_story_token(player_data, item_id, count, activity_id)
    if item_type in COSMETIC_TYPES:
        return count > 0 and grant_opening_cosmetic(
            player_data, item_type, item_id, int(faketime()), source="battle"
        ) is CosmeticGrantResult.GRANTED

    status = player_data["status"]
    if item_type in STATUS_REWARD_FIELDS:
        status[STATUS_REWARD_FIELDS[item_type]] += count
    elif item_type == "DIAMOND":
        status["androidDiamond"] += count
        status["iosDiamond"] += count
    elif item_type in ("MATERIAL", "CARD_EXP"):
        inventory = player_data["inventory"]
        inventory[item_id] = count + (inventory[item_id] if item_id in inventory else 0)
    elif item_type == "FURN":
        from ..building.rooms import add_opening_furniture

        furniture = player_data["building"]["furniture"]
        if not enforce_furniture_cap:
            if item_id in furniture:
                furniture[item_id]["count"] += count
            else:
                furniture[item_id] = {"count": count, "inUse": 0}
        elif not add_opening_furniture(furniture, item_id, count):
            return False
    else:
        return False
    return True


def load_stage_drop_multiplier():
    try:
        settings = json.loads(STAGE_DROPS_PATH.read_bytes())
    except FileNotFoundError:
        return Fraction(1)
    return Fraction(str(settings["multiplier"]))


def scaled_drop_count(count, multiplier, rng):
    whole, remainder = divmod(count * multiplier, 1)
    return whole + int(remainder > 0 and rng.random() < float(remainder))


def drop_calibration_key(drop):
    return f'{drop["dropType"]}/{drop["id"]}'


def drop_calibration_stage_key(stage):
    stage_id = stage["stageId"]
    return f"{stage_id}_perm" if stage["zoneId"].startswith("permanent_") else stage_id


def calibration_window_matches(stage_key, entry):
    if "stageWindow" not in entry:
        return True
    windows = const_json_loader[STAGE_TABLE]["stageValidInfo"]
    if stage_key not in windows:
        return False
    window = windows[stage_key]
    return [window["startTs"], window["endTs"]] == entry["stageWindow"].copy()


def calibration_matches(stage_key, drop, entry, items):
    item_id = drop["id"]
    return (
        calibration_window_matches(stage_key, entry)
        and drop["type"] == entry["type"] and drop["occPercent"] == entry["band"]
        and item_id in items and items[item_id]["itemType"] == entry["type"]
    )


def stage_calibration(stage_key):
    stages = const_json_loader[OPENING_STAGE_DROP_CALIBRATION]["stages"]
    return stages[stage_key].copy() if stage_key in stages else {}


def matching_calibration_entry(stage_key, drop, calibration):
    entry = calibration.get(drop_calibration_key(drop))
    if entry is None or not calibration_matches(stage_key, drop, entry, const_json_loader[ITEM_TABLE]["items"]):
        return None
    return entry


def band_drop_chance(drop):
    band = drop["occPercent"]
    if band == "ALWAYS":
        drop["dropType"], drop["type"], drop["id"]
        return Fraction(1)
    key = drop_class_key(drop, const_json_loader[ITEM_TABLE]["items"])
    classes = const_json_loader[OPENING_STAGE_DROP_DEFAULTS]["classes"]
    if key in classes:
        chance = classes[key]["chance"]
        return Fraction(chance[0], chance[1])
    rules = hand_section("defaultRules")
    chance = rules["bandChance"][band] if band in rules["bandChance"] else None
    if band == "SOMETIMES" and drop["dropType"] in rules["sometimesByChannel"]:
        chance = rules["sometimesByChannel"][drop["dropType"]]
    return Fraction(chance[0], chance[1]) if chance is not None else Fraction(0)


def calibration_pair(pair, field):
    if not isinstance(pair, (list, tuple)) or len(pair) != 2:
        raise ValueError(f"invalid calibration {field}")
    first, second = pair
    if type(first) is not int or type(second) is not int:
        raise ValueError(f"invalid calibration {field}")
    return first, second


def calibration_range(entry):
    lower, upper = calibration_pair(entry["range"], "range")
    if not 0 <= lower <= upper:
        raise ValueError("invalid calibration range")
    return lower, upper


def calibration_counts(entry):
    counts = entry["counts"]
    if not isinstance(counts, (list, tuple)):
        raise ValueError("invalid calibration counts")
    seen = set()
    total = 0
    for pair in counts:
        count, weight = calibration_pair(pair, "counts")
        if count < 0 or weight < 1 or count in seen:
            raise ValueError("invalid calibration counts")
        seen.add(count)
        total += weight
    if not total:
        raise ValueError("calibration weights sum to zero")
    return counts, total


def calibration_mean(entry):
    field = "mean" if "mean" in entry else "sample"
    quantity, times = calibration_pair(entry[field], field)
    if quantity < 0 or times < 1:
        raise ValueError(f"invalid calibration {field}")
    value = Fraction(quantity, times)
    if field == "mean" and value.denominator != times:
        raise ValueError("calibration mean must be reduced")
    return value


def draw_calibration_entry(entry, rng, multiplier):
    if "range" in entry:
        lower, upper = calibration_range(entry)
        count = lower if lower == upper else rng.randint(lower, upper)
        return scaled_drop_count(count, multiplier, rng)
    if "counts" in entry:
        counts, total = calibration_counts(entry)
        draw = rng.randrange(total)
        for count, weight in counts:
            if draw < weight:
                return scaled_drop_count(count, multiplier, rng)
            draw -= weight
    return scaled_drop_count(calibration_mean(entry), multiplier, rng)


def calibrated_drop_count(stage_id, drop, rng, multiplier, calibration):
    entry = matching_calibration_entry(stage_id, drop, calibration)
    if entry is not None:
        return draw_calibration_entry(entry, rng, multiplier)


def first_clear_overlay_items():
    """Items for first-clear token entries the stage table contradicts or the rule already gives, and stages that would grant none."""
    stages = const_json_loader[STAGE_TABLE]["stages"]
    zones = const_json_loader[ACTIVITY_TABLE]["zoneToActivity"]
    tokens = activity_token_ids()
    listed = first_clear_tokens()["stages"]
    issues = []
    for stage_id, entry in listed:
        count = entry["count"]
        stage = stages[stage_id] if stage_id in stages else None
        if stage is None:
            reason = FIRST_CLEAR_NO_STAGE
        elif stage["zoneId"] not in zones or not has_complete_token_row(stage, tokens.get(zones[stage["zoneId"]])):
            reason = FIRST_CLEAR_NO_TOKEN
        elif entry["code"] != stage["code"]:
            reason = "首通代币表项的关卡代码与当前关卡表不符。"
        elif type(count) is not int or count <= 0:
            reason = "首通代币表项的数量不是正整数。"
        elif count == rule_token_count(stage):
            reason = "首通代币表项与规则给出的数量相同，可删除。"
        else:
            continue
        issues.append({"id": f"first-clear-token:{stage_id}", "state": "off", "reason": reason})
    for stage_id, stage in stages:
        activity_id = side_story_stage_activity(stage_id, 0)
        if (activity_id is not None and stage_id not in listed
                and has_complete_token_row(stage, tokens.get(activity_id)) and rule_token_count(stage) <= 0):
            issues.append({
                "id": f"first-clear-token:{stage_id}", "state": "off",
                "reason": "关卡有首通代币掉落，但规则给出的数量为 0 且首通代币表没有例外。",
            })
    return issues


def _stage_configs(stage_id):
    """The stage's configs in the stage table, then the retro table."""
    tables = (const_json_loader[STAGE_TABLE]["stages"], const_json_loader[RETRO_TABLE]["stageList"])
    return [table[stage_id] for table in tables if stage_id in table]


def _first_matching_gold_config(stage_id, entry):
    for config in _stage_configs(stage_id):
        if ("zoneId" not in entry or entry["zoneId"] == config["zoneId"]) and fixed_gold_row_present(config):
            return config
    return None


def _first_guard_config(stage_id):
    return next((config for config in _stage_configs(stage_id) if fixed_gold_row_present(config)), None)


def _gold_stage_ids():
    ids = {}
    for table in (const_json_loader[STAGE_TABLE]["stages"], const_json_loader[RETRO_TABLE]["stageList"]):
        for stage_id, _ in table:
            ids[stage_id] = None
    return list(ids)


def _gold_entry_matches(entries, stage_id):
    return stage_id in entries and _first_matching_gold_config(stage_id, entries[stage_id]) is not None


def stage_gold_overlay_items():
    """Items for stage-gold entries the stage table contradicts or the client already gives, and fixed-LMD stages with no value."""
    gold = hand_section("stageGold")
    entries, by_ap = gold["stages"], gold["rule"]["byApCost"]
    issues = {}
    for stage_id, entry in entries:
        config = _first_matching_gold_config(stage_id, entry)
        if config is None:
            issues[stage_id] = GOLD_NO_CONFIG
        elif entry["code"] != config["code"]:
            issues[stage_id] = "龙门币表项的关卡代码与当前关卡表不符。"
        elif entry["total"] == int(config["goldGain"] * 1.2):
            issues[stage_id] = "龙门币表项与客户端表给出的数量相同，可删除。"
    for table in (const_json_loader[STAGE_TABLE]["stages"], const_json_loader[RETRO_TABLE]["stageList"]):
        for stage_id, config in table:
            if (config["stageType"] in ("MAIN", "SUB") and config["goldGain"] == 0
                    and str(config["apCost"]) not in by_ap and fixed_gold_row_present(config)
                    and not _gold_entry_matches(entries, stage_id)):
                issues.setdefault(stage_id, "关卡有固定龙门币掉落，但理智档没有规则值，且龙门币表没有表项。")
    return [{"id": f"stage-gold:{stage_id}", "state": "off", "reason": issues[stage_id]} for stage_id in sorted(issues)]


def hand_overrides():
    """Items for stages whose hand LMD total applies over the client's goldGain amount."""
    gold = hand_section("stageGold")
    entries, bonus = gold["stages"], gold["rule"]["goldGainBonus"]
    totals = {}
    for stage_id, entry in entries:
        config = _first_matching_gold_config(stage_id, entry)
        if config is not None and config["goldGain"] > 0:
            totals[stage_id] = (entry["total"], config["goldGain"])
    for stage_id in _gold_stage_ids():
        config = _first_guard_config(stage_id)
        if (config is not None and not _gold_entry_matches(entries, stage_id)
                and config["stageType"] in ("MAIN", "SUB") and config["goldGain"] > 0
                and str(config["goldGain"]) in bonus):
            totals[stage_id] = (int(config["goldGain"] * 1.2) + bonus[str(config["goldGain"])], config["goldGain"])
    return [
        {
            "id": f"stage-gold:{stage_id}", "state": "on",
            "reason": f"手动表三星龙门币 {total}，客户端表 {int(gold_gain * 1.2)}。",
        }
        for stage_id, (total, gold_gain) in sorted(totals.items())
    ]


def _stage_gold_review():
    gold = hand_section("stageGold")
    entries, bonus = gold["stages"], gold["rule"]["goldGainBonus"]
    items = {}
    for stage_id, entry in entries:
        if _first_matching_gold_config(stage_id, entry) is None:
            items[f"hand-only:{stage_id}"] = GOLD_NO_CONFIG
    for stage_id in _gold_stage_ids():
        config = _first_guard_config(stage_id)
        if (config is not None and not _gold_entry_matches(entries, stage_id) and config["goldGain"] > 0
                and not (config["stageType"] in ("MAIN", "SUB") and str(config["goldGain"]) in bonus)):
            items[f"built-in-only:{stage_id}"] = "客户端表有固定龙门币掉落，手动表没有该关卡，按客户端 goldGain × 1.2 发放。"
    return items


def _first_clear_review():
    stages = const_json_loader[STAGE_TABLE]["stages"]
    zones = const_json_loader[ACTIVITY_TABLE]["zoneToActivity"]
    tokens = activity_token_ids()
    listed = first_clear_tokens()["stages"]
    items = {}
    for stage_id, _ in listed:
        stage = stages[stage_id] if stage_id in stages else None
        if stage is None:
            items[f"hand-only:{stage_id}"] = FIRST_CLEAR_NO_STAGE
        elif stage["zoneId"] not in zones or not has_complete_token_row(stage, tokens.get(zones[stage["zoneId"]])):
            items[f"hand-only:{stage_id}"] = FIRST_CLEAR_NO_TOKEN
    ruled = {}
    for stage_id, stage in stages:
        activity_id = side_story_stage_activity(stage_id, 0)
        if activity_id is not None and stage_id not in listed and has_complete_token_row(stage, tokens.get(activity_id)):
            ruled[activity_id] = ruled.get(activity_id, 0) + 1
    for activity_id, count in ruled.items():
        items[f"built-in-only:{activity_id}"] = f"活动 {activity_id} 有 {count} 个关卡的首通代币数量由规则给出，手动表没有表项。"
    return items


def _default_rules_review():
    items_table = const_json_loader[ITEM_TABLE]["items"]
    classes = const_json_loader[OPENING_STAGE_DROP_DEFAULTS]["classes"]
    items = {}
    seen = set()
    for table in (const_json_loader[STAGE_TABLE]["stages"], const_json_loader[RETRO_TABLE]["stageList"]):
        for _, stage in table:
            stage_key = drop_calibration_stage_key(stage)
            if stage_key in seen:
                continue
            seen.add(stage_key)
            drops = stage["stageDropInfo"]
            if not drops:
                continue
            calibration = stage_calibration(stage_key)
            item_entries = matching_item_entries(stage, drops, stage_key, calibration)
            for drop, is_chip_drop in display_drops(stage, drops):
                if (is_chip_drop or drop["occPercent"] == "ALWAYS" or drop["id"] in item_entries
                        or drop_class_key(drop, items_table) in classes
                        or matching_calibration_entry(stage_key, drop, calibration) is not None):
                    continue
                items[f"built-in-only:{stage_key}/{drop['dropType']}/{drop['id']}"] = "掉落行没有校正行和默认类，按档位默认概率发放。"
    return items


def hand_review():
    """Hand entries the built-in tables lack and built-in rows the hand sections lack, minus each section's confirmed ids."""
    builders = {"firstClearTokens": _first_clear_review, "stageGold": _stage_gold_review, "defaultRules": _default_rules_review}
    unconfirmed, stale, confirmed_count = [], [], 0
    for name in HAND_SECTIONS:
        items = builders[name]()
        confirmed = {record["id"] for _, record in hand_section(name)["confirmed"]}
        for item_id in sorted(items):
            if item_id in confirmed:
                confirmed_count += 1
            else:
                unconfirmed.append({"section": name, "id": item_id, "reason": items[item_id]})
        stale.extend(
            {"section": name, "id": item_id, "reason": "已确认记录没有对应项目，可删除。"}
            for item_id in sorted(confirmed - items.keys())
        )
    return {"unconfirmed": unconfirmed, "confirmed": confirmed_count, "stale": stale}


def drop_calibration_overlay_items():
    stages = const_json_loader[STAGE_TABLE]["stages"]
    retro = const_json_loader[RETRO_TABLE]["stageList"]
    items = const_json_loader[ITEM_TABLE]["items"]
    issues = []
    for stage_key, entries in const_json_loader[OPENING_STAGE_DROP_CALIBRATION]["stages"]:
        stage_id = stage_key.removesuffix("_perm")
        source = retro if stage_key != stage_id else stages
        stage = source[stage_id] if stage_id in source else None
        stage_drops = stage["stageDropInfo"] if stage else None
        details = stage_drops["displayDetailRewards"] if stage_drops else None
        display = {drop_calibration_key(drop): drop for _, drop in details or ()}
        item_matches = matching_item_entries(stage, stage_drops, stage_key, entries.copy()) if stage_drops else {}
        for key, entry in entries:
            if key.startswith("ITEM/"):
                applies = key[5:] in item_matches
            else:
                applies = key in display and calibration_matches(stage_key, display[key], entry, items)
            if not applies:
                issues.append({
                    "id": f"stage-drop:{stage_key}/{key}", "state": "off",
                    "reason": "关卡掉落校正项与当前官方关卡或物品表不符。",
                })
    return issues + first_clear_overlay_items() + stage_gold_overlay_items()


def display_drop_count(stage_id, drop, rng, multiplier=1, *, calibration=None):
    if calibration is None:
        calibration = stage_calibration(stage_id)
    calibrated = calibrated_drop_count(stage_id, drop, rng, multiplier, calibration)
    if calibrated is not None:
        return calibrated
    return scaled_drop_count(band_drop_chance(drop), multiplier, rng)


def expected_calibration_entry(entry):
    if "range" in entry:
        lower, upper = calibration_range(entry)
        return Fraction(lower + upper, 2)
    if "counts" in entry:
        counts, total = calibration_counts(entry)
        return Fraction(sum(count * weight for count, weight in counts), total)
    return calibration_mean(entry)


def expected_drop_count(stage_key, drop, *, calibration):
    drop["type"]  # settlement reads it for every row, so a row without it fails here too
    entry = matching_calibration_entry(stage_key, drop, calibration)
    return band_drop_chance(drop) if entry is None else expected_calibration_entry(entry)


def display_drops(stage, drops, activity_id=CURRENT_ACTIVITY):
    weekly = const_json_loader[ZONE_TABLE]["weeklyAdditionInfo"]
    zone_id = stage["zoneId"]
    is_chip_stage = zone_id in weekly and weekly[zone_id]["type"] == "EVOLVE"
    for _, drop in drops["displayDetailRewards"] or ():
        drop_type, item_type = drop["dropType"], drop["type"]
        if drop_type not in DROP_CHANNELS or is_side_story_token(stage, drop, activity_id):
            continue
        if item_type == "GOLD" and stage["goldGain"]:
            continue
        yield drop, is_chip_stage and drop_type == "NORMAL" and drop["occPercent"] == "USUAL"


def matching_item_entries(stage, drops, stage_key, calibration, activity_id=CURRENT_ACTIVITY):
    item_entries = {key[5:]: entry for key, entry in calibration.items() if key.startswith("ITEM/")}
    if not item_entries:
        return {}
    item_drops = {}
    for drop, is_chip_drop in display_drops(stage, drops, activity_id):
        item_id = drop["id"]
        if not is_chip_drop and item_id in item_entries:
            item_drops.setdefault(item_id, []).append(drop)

    items = const_json_loader[ITEM_TABLE]["items"]
    matches = {}
    for item_id, rows in item_drops.items():
        entry = item_entries[item_id]
        item_type = entry["type"]
        bands = {drop["dropType"]: drop["occPercent"] for drop in rows}
        if (bands == entry["bands"].copy()
                and all(drop["type"] == item_type for drop in rows)
                and item_id in items and items[item_id]["itemType"] == item_type
                and calibration_window_matches(stage_key, entry)):
            matches[item_id] = entry
    return matches


def draw_item_calibration(item_id, entry, rng, multiplier):
    count = draw_calibration_entry(entry, rng, 1)
    caps = entry["caps"]
    floors = entry["floors"]
    bands = entry["bands"]
    allocated = {channel: 0 for channel in DROP_CHANNELS if channel in caps}
    for channel in allocated:
        if count and bands[channel] == "ALWAYS":
            allocated[channel] = 1
            count -= 1
    for channel in allocated:
        units = min(count, floors[channel] - allocated[channel])
        allocated[channel] += units
        count -= units

    fallback = max(allocated, key=lambda channel: caps[channel])
    for _ in range(count):
        candidates = [(channel, weight) for channel, weight in entry["split"] if allocated[channel] < caps[channel]]
        if not candidates:
            allocated[fallback] += 1
            continue
        draw = rng.randrange(sum(weight for _, weight in candidates))
        for channel, weight in candidates:
            if draw < weight:
                allocated[channel] += 1
                break
            draw -= weight
    for channel, units in allocated.items():
        if units and (scaled := scaled_drop_count(units, multiplier, rng)) > 0:
            yield DROP_CHANNELS[channel], {"id": item_id, "type": entry["type"], "count": scaled}


def repeatable_battle_drops(stage, completed, rng, multiplier=1, battle_times=1, activity_id=CURRENT_ACTIVITY):
    stage_key = drop_calibration_stage_key(stage)
    calibration = stage_calibration(stage_key)
    if battle_times == 1:
        yield from single_battle_drops(stage, completed, rng, multiplier, stage_key, calibration, activity_id)
        return

    combined = {}
    for _ in range(battle_times):
        for key, item in single_battle_drops(stage, completed, rng, multiplier, stage_key, calibration, activity_id):
            entry = (key, item["type"], item["id"])
            combined[entry] = combined.get(entry, 0) + item["count"]
    for (key, kind, item_id), count in combined.items():
        yield key, {"id": item_id, "type": kind, "count": count}


def single_battle_drops(stage, completed, rng, multiplier, stage_key, calibration, activity_id=CURRENT_ACTIVITY):
    drops = stage["stageDropInfo"]
    if not drops:
        return
    token = side_story_battle_token(stage, "NORMAL", activity_id)
    if token and (count := scaled_drop_count(token["count"], multiplier, rng)):
        yield "rewards", {**token, "count": count}
    reward_key = "completeRewards" if completed else "passRewards"
    if drops[reward_key] is not None:
        for item in drops[reward_key].copy():
            if is_side_story_token(stage, item, activity_id):
                continue
            if multiplier == 1 or item["type"] in COSMETIC_TYPES:
                yield "rewards", item
            elif count := scaled_drop_count(item["count"], multiplier, rng):
                yield "rewards", {**item, "count": count}
        return

    item_entries = matching_item_entries(stage, drops, stage_key, calibration, activity_id)
    drawn_items = set()
    chip_drops = []
    deferred_cosmetics = []
    for drop, is_chip_drop in display_drops(stage, drops, activity_id):
        drop_type, item_id, item_type = drop["dropType"], drop["id"], drop["type"]
        if is_chip_drop:
            if item_type in COSMETIC_TYPES:
                deferred_cosmetics.append(drop)
            else:
                chip_drops.append({"id": item_id, "type": item_type, "count": 1})
            continue
        if item_id in item_entries:
            if item_id not in drawn_items:
                yield from draw_item_calibration(item_id, item_entries[item_id], rng, multiplier)
                drawn_items.add(item_id)
            continue
        drop_multiplier = 1 if item_type in COSMETIC_TYPES else multiplier
        count = display_drop_count(stage_key, drop, rng, drop_multiplier, calibration=calibration)
        if count:
            yield DROP_CHANNELS[drop_type], {
                "id": item_id, "type": item_type, "count": count,
            }
    if chip_drops and multiplier == 1:
        yield "rewards", rng.choice(chip_drops)
    elif chip_drops:
        # Share whole sets evenly and draw any remaining chips without replacement.
        guaranteed, remainder = divmod(multiplier, len(chip_drops))
        extra_count = scaled_drop_count(remainder, 1, rng)
        extra = set(rng.sample(range(len(chip_drops)), extra_count)) if extra_count else set()
        for index, item in enumerate(chip_drops):
            count = guaranteed + int(index in extra)
            if count:
                yield "rewards", {**item, "count": count}

    # Roll cosmetics after selecting chips to preserve the ordinary chip draw.
    for drop in deferred_cosmetics:
        count = display_drop_count(stage_key, drop, rng, calibration=calibration)
        if count:
            yield "rewards", {"id": drop["id"], "type": drop["type"], "count": count}


def expected_battle_drops(stage, *, completed=True):
    stage_key = drop_calibration_stage_key(stage)
    calibration = stage_calibration(stage_key)
    drops = stage["stageDropInfo"]
    if not drops:
        return {}
    expected = {}

    def add(item_id, count):
        expected[item_id] = expected.get(item_id, Fraction(0)) + count

    token = side_story_battle_token(stage, "NORMAL")
    if token:
        add(token["id"], token["count"])
    reward_key = "completeRewards" if completed else "passRewards"
    if drops[reward_key] is not None:
        for item in drops[reward_key].copy():
            if not is_side_story_token(stage, item):
                add(item["id"], item["count"])
        return {item_id: count for item_id, count in expected.items() if count}

    item_entries = matching_item_entries(stage, drops, stage_key, calibration)
    counted_items = set()
    chip_ids = []
    deferred_cosmetics = []
    for drop, is_chip_drop in display_drops(stage, drops):
        item_id, item_type = drop["id"], drop["type"]
        if is_chip_drop:
            if item_type in COSMETIC_TYPES:
                deferred_cosmetics.append(drop)
            else:
                chip_ids.append(item_id)
            continue
        if item_id not in item_entries:
            add(item_id, expected_drop_count(stage_key, drop, calibration=calibration))
        elif item_id not in counted_items:
            add(item_id, expected_calibration_entry(item_entries[item_id]))
            counted_items.add(item_id)
    for item_id in chip_ids:
        add(item_id, Fraction(1, len(chip_ids)))
    for drop in deferred_cosmetics:
        add(drop["id"], expected_drop_count(stage_key, drop, calibration=calibration))
    return {item_id: count for item_id, count in expected.items() if count}
