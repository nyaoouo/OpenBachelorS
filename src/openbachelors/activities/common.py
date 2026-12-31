from collections import Counter
from functools import cache, wraps

from ..const.filepath import ACTIVITY_TABLE, BUILDING_DATA, DISPLAY_META_TABLE, GACHA_TABLE, STAGE_TABLE
from ..limit_reset import set_back
from ..util.const_json_loader import const_json_loader
from ..mission.missions import (
    CONSUMABLE_REWARDS,
    ITEM_TABLE,
    OPENING_RENAME_CARD_IDS,
    STATUS_REWARDS,
    grant_mission_consumable,
    grant_mission_reward,
    mission_day,
)
from ..user.profile_cosmetics import COSMETIC_TYPES
from .base import in_window, table_rows


# Types grant_mission_reward pays correctly; gacha tickets and activity tokens are not among them.
PLAIN_REWARDS = (
    COSMETIC_TYPES | (CONSUMABLE_REWARDS - {"RENAMING_CARD"}) | STATUS_REWARDS.keys()
    | {"CARD_EXP", "CHAR", "CHAR_SKIN", "DIAMOND", "MATERIAL", "UNI_COLLECTION"}
)
GALLERY_REWARDS = {"MAGAZINE_LEAF": ("magazineLeafData", "leafMap"), "STICKER": ("stickerData", "stickerMap")}
# Pool-bound tickets: held in `consumable` until the end their gacha_table row gives.
TICKET_REWARDS = {"LIMITED_TKT_GACHA_10", "LINKAGE_TKT_GACHA", "LINKAGE_TKT_GACHA_10"}
TICKET_TABLES = ("limitTenGachaItem", "linkageGachaItem")
# Status of one claim in the client's sign-in histories.
CLAIMED, CLAIMABLE = 0, 1
COUNTED_DAYS = "opening_activity_checkin_day"


def require_battle_window(player_data, activity_id, activity_ids, closed):
    """Require an active battle period and return the time used for the check."""
    from ..content.requests import refused
    from ..side_story.events import current_side_story_battle_end, side_story_can_enter, side_story_rewards_open
    from ..util.faketime import faketime

    now = int(faketime())
    end = current_side_story_battle_end(activity_id) if activity_id in activity_ids else None
    if end is None or now > end or not side_story_rewards_open(now, activity_id) or not side_story_can_enter(player_data):
        raise refused(closed)
    return now


def update_medal_counter(player_data, activity, rule, count, target, timestamp):
    from ..medals.activity import award_opening_side_story_medal
    from ..medals.activity_battle import publish_counter_progress

    if count < target:
        publish_counter_progress(player_data, activity, rule, timestamp, count, target)
    else:
        award_opening_side_story_medal(player_data, rule, timestamp, activity_id=activity["id"])


def count_medal(player_data, activity_id, template, count, timestamp, *, target_index=1):
    """Update medals whose template compares one shared count with a table threshold."""
    from ..medals.activity import medal_activity_basic
    from ..medals.activity_battle import battle_medal_rules

    activity = medal_activity_basic(activity_id)
    for rule in battle_medal_rules(activity, {template}):
        update_medal_counter(player_data, activity, rule, count, int(rule["unlockParam"][target_index]), timestamp)


@cache
def stage_locks():
    return {fog["stageId"]: fog for _, fog in const_json_loader[STAGE_TABLE]["stageFogInfo"]}


def unlock_with_item(player_data, stage_id, closed, missing, *, lock_id=None):
    """Consume a fog key only for a new stage whose predecessor is cleared."""
    from ..quest.stage import _new_opening_stage_record, has_cleared_opening_stage
    from ..side_story.events import side_story_stage_is_open
    from ..util.faketime import faketime

    stages = player_data["dungeon"]["stages"]
    # An original and its rerun can have different locks for the same stage.
    fog = stage_locks().get(stage_id) if lock_id is None else const_json_loader[STAGE_TABLE]["stageFogInfo"][lock_id]
    if fog is None or not side_story_stage_is_open(const_json_loader[STAGE_TABLE]["stages"][stage_id], int(faketime())):
        return closed
    if stage_id in stages:
        return None
    if not has_cleared_opening_stage(player_data, fog["preposedStageId"]):
        return "请先通关前置关卡"
    item, cost = fog["unlockItemId"], fog["unlockItemNum"]
    inventory = player_data["inventory"]
    if item not in inventory or inventory[item] < cost:
        return missing
    inventory[item] -= cost
    stages[stage_id] = _new_opening_stage_record(stage_id)
    return None


def battle_kills(summary):
    from ..stages.deep_sea import KILLED_COUNTERS, _counter_name
    from ..char_build.equipment import battle_stats

    rows = battle_stats(summary).get("enemyStats")
    counts = Counter()
    if isinstance(rows, list):
        for row in rows:
            if not isinstance(row, dict):
                continue
            key, value = row.get("Key"), row.get("Value")
            if (
                isinstance(key, dict) and isinstance(key.get("enemyId"), str)
                and type(value) is int and value > 0 and _counter_name(key.get("counterType")) in KILLED_COUNTERS
            ):
                counts[key["enemyId"]] += value
    return counts


def condition_stats(summary):
    from ..stages.deep_sea import _extra_counts

    stats = Counter(_extra_counts(summary) or {})
    for enemy, total in battle_kills(summary).items():
        stats[enemy, "killed"] = max(stats[enemy, "killed"], total)
    return stats


def support_probe(probe):
    """Keep an activity closed when its table data cannot be read."""
    @wraps(probe)
    def supported(activity_id: str) -> bool:
        try:
            return probe(activity_id)
        except (AttributeError, KeyError, TypeError, ValueError):
            return False
    return supported


def table_row(activity_type: str, activity_id: str) -> dict:
    return const_json_loader[ACTIVITY_TABLE]["activity"][activity_type][activity_id].copy()


def dyn_row(activity_id: str) -> dict:
    """The page data of the types that activity_table keeps in dynActs."""
    return const_json_loader[ACTIVITY_TABLE]["dynActs"][activity_id].copy()


def rewards_supported(rewards: list) -> bool:
    """Whether every entry of a plain reward list can be granted."""
    return bool(rewards) and all(_reward_supported(reward) for reward in rewards)


def _ticket_expiry(item_id):
    table = const_json_loader[GACHA_TABLE]
    return next((row["endTime"] for name in TICKET_TABLES for _, row in table[name] if row["itemId"] == item_id), None)


def _reward_supported(reward):
    kind, item_id, count = reward["type"], reward["id"], reward["count"]
    if type(count) is not int or count < 1:
        return False
    if kind == "ITEM_PACK":
        content = const_json_loader[ITEM_TABLE]["itemPackInfos"][item_id]["content"].copy()
        # grant_mission_reward unpacks on its own and would put a ticket into the inventory.
        return rewards_supported(content) and not any(entry["type"] in TICKET_REWARDS for entry in content)
    if kind in TICKET_REWARDS:
        return _ticket_expiry(item_id) is not None
    if kind == "FURN":
        return item_id in const_json_loader[BUILDING_DATA]["customData"]["furnitures"]
    if kind == "RENAMING_CARD":
        return item_id in OPENING_RENAME_CARD_IDS
    if kind in GALLERY_REWARDS:
        section, table = GALLERY_REWARDS[kind]
        return item_id in const_json_loader[DISPLAY_META_TABLE][section][table]
    return kind in PLAIN_REWARDS


def saved_state(player_data, activity_type: str, activity_id: str):
    """The saved entry of one activity, added empty; a graduated save already holds an empty one."""
    activities = player_data["activity"]
    if activity_type not in activities:
        activities[activity_type] = {}
    if activity_id not in activities[activity_type]:
        activities[activity_type][activity_id] = {}
    return activities[activity_type][activity_id]


def open_state(player_data, activity_type: str, supported, activity_id, timestamp: int):
    """The saved state a claim may change, or None outside opening mode, the window or the supported data."""
    rows = table_rows()
    if (
        not player_data.is_opening or not isinstance(activity_id, str) or activity_id not in rows
        or rows[activity_id]["type"] != activity_type or not in_window(rows[activity_id], timestamp)
        or not supported(activity_id)
    ):
        return None
    activities = player_data["activity"]
    if activity_type in activities and activity_id in activities[activity_type]:
        return activities[activity_type][activity_id]


def signed_days(player_data, activity_id: str, history: list, total: int, timestamp: int) -> list:
    """`history` with one more claimable day on the first visit of a game day; a skipped day costs no reward."""
    counted = player_data.extra_save.save_obj.setdefault(COUNTED_DAYS, {})
    day = mission_day(timestamp)
    if len(history) < total and (not history or day > counted.get(activity_id, -1)):
        counted[activity_id] = day
        return history + [CLAIMABLE]
    return history


def reset_signed_day(player_data, activity_id: str, timestamp: int) -> None:
    """Make the last sign-in an earlier day's, so the next one opens."""
    set_back(player_data.extra_save.save_obj.get(COUNTED_DAYS, {}), activity_id, mission_day(timestamp))


def grant(player_data, rewards: list, expiry: dict) -> list:
    """Grant a claimed reward list; `expiry` holds the event's own AP supply expiry times."""
    items = []
    for reward in rewards:
        if reward["type"] in TICKET_REWARDS:
            grant_mission_consumable(player_data, reward["id"], reward["count"], _ticket_expiry(reward["id"]))
            items.append({"type": reward["type"], "id": reward["id"], "count": reward["count"]})
            continue
        if reward["id"] in expiry:
            reward = {**reward, "ts": expiry[reward["id"]]}
        grant_mission_reward(player_data, reward, items)
    return items
