from ..const.filepath import ACTIVITY_TABLE
from .const_json_loader import const_json_loader


TERRA_MEAL_ID = "act36side"
TERRA_MEAL_TYPE = "TYPE_ACT36SIDE"
HANDBOOK_COMPLETE = 1
HANDBOOK_CLAIMED = 2


def terra_meal_config():
    return const_json_loader[ACTIVITY_TABLE]["activity"][TERRA_MEAL_TYPE][TERRA_MEAL_ID]


def terra_meal_handbook(player_data):
    activities = player_data["activity"]
    if TERRA_MEAL_TYPE not in activities:
        activities[TERRA_MEAL_TYPE] = {}
    meals = activities[TERRA_MEAL_TYPE]
    if TERRA_MEAL_ID not in meals:
        meals[TERRA_MEAL_ID] = {}
    state = meals[TERRA_MEAL_ID]
    if "dexNav" not in state:
        state["dexNav"] = {"enemySlot": {}, "food": {}, "rewardState": 0}
    handbook = state["dexNav"]
    if handbook["rewardState"] == 0:
        config = terra_meal_config()
        count = sum(key in config["enemyHandbookData"] for key, _ in handbook["enemySlot"])
        count += sum(key in config["tokenHandbookData"] for key, _ in handbook["food"])
        if count >= config["constData"]["rewardReceiveNumber"]:
            handbook["rewardState"] = HANDBOOK_COMPLETE
    return handbook


def _enemy_handbook_id(enemy, entries):
    short_name = enemy.split("_", 2)[-1]
    exact = f"handbook_enemy_{short_name}"
    if exact in entries:
        return exact
    variant = f"handbook_enemy_{short_name.partition('_')[0]}"
    return variant if variant in entries else None


def _acquired_food(stats, entries):
    counters = stats.get("extraBattleInfo")
    if not isinstance(counters, dict):
        return set()
    food = set()
    for counter, count in counters.items():
        category, _, subject = counter.partition(",")
        unit, _, action = subject.partition(",")
        if category == "SIMPLE" and action == "act36side_gain" and type(count) is int and count > 0:
            entry = f"handbook_token_{unit.split('_', 2)[-1]}"
            if entry in entries:
                food.add(entry)
    return food


def record_terra_meal_handbook(player_data, attempt, summary, response):
    from .opening_enemy_archive import battle_enemy_encounters
    from .opening_equipment import opening_battle_stats
    from .opening_side_story import side_story_battle_activity

    if attempt["practice"] or attempt["completeState"] < 2 or side_story_battle_activity(attempt) != TERRA_MEAL_ID:
        return
    config = terra_meal_config()
    enemy_entries = config["enemyHandbookData"]
    enemies = {entry for enemy in battle_enemy_encounters(summary) if (entry := _enemy_handbook_id(enemy, enemy_entries))}
    food = _acquired_food(opening_battle_stats(summary), config["tokenHandbookData"])
    handbook = terra_meal_handbook(player_data)
    new_enemies = sorted(enemies.difference(key for key, _ in handbook["enemySlot"]))
    new_food = sorted(food.difference(key for key, _ in handbook["food"]))
    if new_enemies or new_food:
        for key in new_enemies:
            handbook["enemySlot"][key] = True
        for key in new_food:
            handbook["food"][key] = True
        terra_meal_handbook(player_data)
        response.setdefault("pushMessage", []).append({
            "path": "act36sideUnlockHandBook", "payload": {"enemy": new_enemies, "food": new_food}
        })


def claim_terra_meal_handbook(player_data, activity_id, timestamp):
    from .opening_mission import grant_mission_reward
    from .opening_side_story import side_story_can_enter, side_story_rewards_open

    if (
        activity_id != TERRA_MEAL_ID or not side_story_can_enter(player_data)
        or not side_story_rewards_open(timestamp, activity_id)
    ):
        return []
    handbook = terra_meal_handbook(player_data)
    if handbook["rewardState"] != HANDBOOK_COMPLETE:
        return []
    rewards = []
    grant_mission_reward(player_data, {"id": "4002", "type": "DIAMOND", "count": 1}, rewards)
    handbook["rewardState"] = HANDBOOK_CLAIMED
    return rewards
