import json
from fractions import Fraction
from pathlib import Path

from ..const.filepath import ITEM_TABLE, OPENING_STAGE_DROP_CALIBRATION, RETRO_TABLE, STAGE_TABLE, ZONE_TABLE
from .const_json_loader import const_json_loader
from .faketime import faketime
from .opening_drop_refresh import refreshed_drop_stages
from .opening_profile_cosmetics import (
    COSMETIC_TYPES,
    CosmeticGrantResult,
    grant_opening_cosmetic,
)
from .opening_side_story import grant_side_story_token, is_side_story_token, side_story_battle_token


STAGE_DROPS_PATH = Path("admin_data/stage_drops.json")
DROP_BANDS = {"ALMOST": 0.8, "USUAL": 0.5, "OFTEN": 0.15, "SOMETIMES": 0.1}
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


def grant_battle_item(player_data, item, enforce_furniture_cap=True):
    item_type, item_id, count = item["type"], item["id"], item["count"]
    if item_type == "ACTIVITY_ITEM":
        return grant_side_story_token(player_data, item_id, count)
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
        from .opening_building import add_opening_furniture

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


def calibration_matches(stage_key, drop, entry, items):
    item_id = drop["id"]
    if "stageWindow" in entry:
        windows = const_json_loader[STAGE_TABLE]["stageValidInfo"]
        if stage_key not in windows:
            return False
        window = windows[stage_key]
        if [window["startTs"], window["endTs"]] != entry["stageWindow"].copy():
            return False
    return (
        drop["type"] == entry["type"] and drop["occPercent"] == entry["band"]
        and item_id in items and items[item_id]["itemType"] == entry["type"]
    )


def stage_calibration(stage_key):
    stages = const_json_loader[OPENING_STAGE_DROP_CALIBRATION]["stages"]
    packaged = stages[stage_key].copy() if stage_key in stages else {}
    refreshed = refreshed_drop_stages()
    if refreshed is None:
        return packaged
    # Curated quantities are independent of the active statistics snapshot.
    manual = {key: row for key, row in packaged.items() if "range" in row}
    return {**refreshed.get(stage_key, {}), **manual}


def calibrated_drop_count(stage_id, drop, rng, multiplier, calibration):
    entry = calibration.get(drop_calibration_key(drop))
    if entry is None or not calibration_matches(stage_id, drop, entry, const_json_loader[ITEM_TABLE]["items"]):
        return None
    if "range" in entry:
        lower, upper = entry["range"]
        count = lower if lower == upper else rng.randint(lower, upper)
        return scaled_drop_count(count, multiplier, rng)
    if "counts" in entry:
        counts = entry["counts"]
        draw = rng.randrange(sum(weight for _, weight in counts))
        for count, weight in counts:
            if draw < weight:
                return scaled_drop_count(count, multiplier, rng)
            draw -= weight
    quantity, times = entry["sample"]
    return scaled_drop_count(Fraction(quantity, times), multiplier, rng)


def drop_calibration_overlay_items():
    stages = const_json_loader[STAGE_TABLE]["stages"]
    retro = const_json_loader[RETRO_TABLE]["stageList"]
    items = const_json_loader[ITEM_TABLE]["items"]
    issues = []
    for stage_key, entries in const_json_loader[OPENING_STAGE_DROP_CALIBRATION]["stages"]:
        stage_id = stage_key.removesuffix("_perm")
        source = retro if stage_key != stage_id else stages
        stage_drops = source[stage_id]["stageDropInfo"] if stage_id in source else None
        details = stage_drops["displayDetailRewards"] if stage_drops else None
        display = {drop_calibration_key(drop): drop for _, drop in details or ()}
        for key, entry in entries:
            if key not in display or not calibration_matches(stage_key, display[key], entry, items):
                issues.append({
                    "id": f"stage-drop:{stage_key}/{key}", "state": "off",
                    "reason": "关卡掉落校正项与当前官方关卡或物品表不符。",
                })
    return issues


def display_drop_count(stage_id, drop, rng, multiplier=1, *, calibration=None):
    if calibration is None:
        calibration = stage_calibration(stage_id)
    calibrated = calibrated_drop_count(stage_id, drop, rng, multiplier, calibration)
    if calibrated is not None:
        return calibrated
    drop_type, band = drop["dropType"], drop["occPercent"]
    if band == "ALWAYS":
        return scaled_drop_count(1, multiplier, rng)
    chance = DROP_BANDS.get(band, 0)
    if band == "SOMETIMES":
        chance = {"ADDITIONAL": 0.25, "SPECIAL": 0.05}.get(drop_type, chance)
    return scaled_drop_count(Fraction(str(chance)), multiplier, rng)


def repeatable_battle_drops(stage, completed, rng, multiplier=1, battle_times=1):
    stage_key = drop_calibration_stage_key(stage)
    calibration = stage_calibration(stage_key)
    if battle_times == 1:
        yield from single_battle_drops(stage, completed, rng, multiplier, stage_key, calibration)
        return

    combined = {}
    for _ in range(battle_times):
        for key, item in single_battle_drops(stage, completed, rng, multiplier, stage_key, calibration):
            entry = (key, item["type"], item["id"])
            combined[entry] = combined.get(entry, 0) + item["count"]
    for (key, kind, item_id), count in combined.items():
        yield key, {"id": item_id, "type": kind, "count": count}


def single_battle_drops(stage, completed, rng, multiplier, stage_key, calibration):
    drops = stage["stageDropInfo"]
    if not drops:
        return
    token = side_story_battle_token(stage, "NORMAL")
    if token and (count := scaled_drop_count(token["count"], multiplier, rng)):
        yield "rewards", {**token, "count": count}
    reward_key = "completeRewards" if completed else "passRewards"
    if drops[reward_key] is not None:
        for item in drops[reward_key].copy():
            if is_side_story_token(stage, item):
                continue
            if multiplier == 1 or item["type"] in COSMETIC_TYPES:
                yield "rewards", item
            elif count := scaled_drop_count(item["count"], multiplier, rng):
                yield "rewards", {**item, "count": count}
        return

    weekly = const_json_loader[ZONE_TABLE]["weeklyAdditionInfo"]
    zone_id = stage["zoneId"]
    is_chip_stage = zone_id in weekly and weekly[zone_id]["type"] == "EVOLVE"
    chip_drops = []
    deferred_cosmetics = []
    for _, drop in drops["displayDetailRewards"] or ():
        drop_type, item_id, item_type = drop["dropType"], drop["id"], drop["type"]
        if drop_type not in DROP_CHANNELS or is_side_story_token(stage, drop):
            continue
        if item_type == "GOLD" and stage["goldGain"]:
            continue
        if is_chip_stage and drop_type == "NORMAL" and drop["occPercent"] == "USUAL":
            if item_type in COSMETIC_TYPES:
                deferred_cosmetics.append(drop)
            else:
                chip_drops.append({"id": item_id, "type": item_type, "count": 1})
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
