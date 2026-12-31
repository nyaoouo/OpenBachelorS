from decimal import Decimal
from math import isfinite

from ....util import run_random as random
from ....const.filepath import CHARACTER_TABLE, SANDBOX_PERM_TABLE
from ....push_message import push
from ....util.const_json_loader import const_json_loader
from ....util.faketime import faketime
from ....util.helper import decode_battle_log
from ....crisis_v2.snapshot import _selected_assist
from ....mission.missions import apply_mission_changes
from ....quest.stage import COMPLETE, FAILED, PASSED
from ..topics import (
    reclamation_available,
    reclamation_topics,
    refresh_opening_reclamation,
)
from ..medals import refresh_opening_reclamation_medals
from .achievements import PROCESSED_GOODS, record_opening_reclamation_expedition_tasks
from .dispatch import (
    EXPEDITION_KEY,
    _dispatched_ids,
    dispatch_candidates,
    dispatch_choice,
    dispatch_day,
    dispatch_event,
)
from .flax import flax_credit
from .reserves import (
    CHAR_ASSIST,
    CHAR_LEADER,
    CHAR_OWNED,
    CHAR_TEMPORARY,
    draw_temporary,
    guest_operator,
    reserve_operator,
    reserve_recruits,
    shared_roster,
    temporary_offer,
)
from .story import project_progress, record_battle_talk, story_messages, story_snapshot
from .talent import talent_tech_runes
from .weather import expedition_forecast, weather_tech_runes
from ....util.run_random import bind_mode, restart_mode, uuid4
from ...run_economy import bind_economy
from ...run_economy_choice import new_run_tier


SELECT_BAND = 0
PREPARING = 1
BATTLING = 2
DAY_RESULT = 5
FINISH_REASON_QUIT = 4
DEFAULT_BAND = "band_farmer"
START_ROOM_MASK = 1
BAG_ITEM_GROUPS = {
    "COIN": "coin",
    "FOODMAT": "material",
    "SPECIALMAT": "material",
    "BUILDINGMAT": "material",
    "PRODUCT": "material",
    "BUILDING": "trap",
    "ANIMAL": "trap",
    "TACTICAL": "trap",
    "RELIC": "relic",
    "RECIPE": "recipe",
}


class ReclamationExpeditionError(ValueError):
    pass


def handle_opening_expedition(player, request, action):
    topic_id = request.get("topicId")
    if not isinstance(topic_id, str) or reclamation_topics().get(topic_id) != "SANDBOX_V3":
        return {"result": 1, "error": "Unknown expedition topic"}
    if not reclamation_available(player):
        return {"result": 1, "error": "Reclamation is locked"}

    timestamp = int(faketime())
    refresh_opening_reclamation(player, timestamp)
    sandbox = player["sandboxPerm"]
    theme = sandbox["template"]["SANDBOX_V3"][topic_id]
    summary = sandbox["summary"]["SANDBOX_V3"][topic_id]
    config = const_json_loader[SANDBOX_PERM_TABLE]["detail"]["SANDBOX_V3"][topic_id]
    extra = player.extra_save.save_obj
    metadata = extra.get(EXPEDITION_KEY, {})
    current = theme["current"]
    if current is None and action is create_game:
        restart_mode(player, topic_id)
    game = None if current is None else current["game"]
    bind_mode(player, topic_id, "base" if game is None else f"{game['idx']}:{game['day']}")
    bind_economy("sandbox_perm", topic_id, lambda: metadata.get("run", {}).get("economyTier"))
    before = story_snapshot(theme, config)
    try:
        response = action(player, request, theme, summary, config, metadata)
    except ReclamationExpeditionError as error:
        return {"result": 1, "error": str(error)}
    if not isinstance(response, dict):
        return response
    extra[EXPEDITION_KEY] = metadata
    if "error" in response:
        from .base import project_upgrade_conditions

        project_upgrade_conditions(theme, config, topic_id)
        return response.copy()
    project_progress(theme, config, topic_id, metadata, player["status"]["flags"])
    refresh_opening_reclamation_medals(player, timestamp, topic_id=topic_id)
    # The decorator adds request-specific messages. Do not write them into cached replies.
    reply = response.copy()
    push(reply, *story_messages(before, theme, config, topic_id))
    return reply


def _current(theme):
    current = theme["current"]
    if current is None:
        raise ReclamationExpeditionError("No active expedition")
    return current


def _node(config, node_id):
    nodes = config["mainMapData"]["nodes"]
    if not isinstance(node_id, str) or node_id not in nodes:
        raise ReclamationExpeditionError("Unknown expedition node")
    node = nodes[node_id]
    if not node["stageId"]:
        raise ReclamationExpeditionError("Node does not have an expedition")
    return node


def _stage(config, current):
    return config["stageData"][_node(config, current["nodeId"])["stageId"]]


def _room_neighbors(index):
    row, col = divmod(index, 3)
    if row:
        yield index - 3, "top"
    if row < 2:
        yield index + 3, "bottom"
    if col:
        yield index - 1, "left"
    if col < 2:
        yield index + 1, "right"


def _explore_map(config, pool_id):
    pools = config["randomMapPool"]
    if pool_id in pools:
        elements = pools[pool_id]["elements"].copy()
    elif pool_id == "subStagePool_all":
        # RA-SUB-1 refers to the union, without a separate all-map pool.
        elements = {key: row.copy() for _, pool in pools for key, row in pool["elements"]}
    else:
        raise ReclamationExpeditionError(f"Expedition map pool is missing: {pool_id}")

    rooms = config["subStageData"]
    starts = [key for key in elements if key in rooms and rooms[key]["typeMask"] & START_ROOM_MASK]
    if not starts:
        raise ReclamationExpeditionError(f"Expedition map has no starting room: {pool_id}")
    start = random.randrange(9)
    layout = {start: random.choice(starts)}
    # Reserve a route to every cell before choosing rooms with blocked exits.
    frontier = [(start, i, d) for i, d in _room_neighbors(start) if elements[layout[start]][d]]
    exits = {start: []}
    links = []
    while frontier:
        source, target, direction = frontier.pop(random.randrange(len(frontier)))
        if target in exits:
            continue
        links.append((source, target, direction))
        exits[source].append(direction)
        exits[target] = []
        frontier.extend((target, i, d) for i, d in _room_neighbors(target) if i not in exits)
    if len(exits) != 9:
        raise ReclamationExpeditionError(f"Expedition map cannot connect nine rooms: {pool_id}")
    for source, target, direction in links:
        options = {
            key: weight for key, weight in elements[layout[source]][direction].items()
            if weight > 0 and key in elements and key in rooms and key not in layout.values()
            and all(elements[key][outgoing] for outgoing in exits[target])
        }
        if not options:
            raise ReclamationExpeditionError(f"Expedition map has no room for cell {target}: {pool_id}")
        layout[target] = random.choices(list(options), weights=list(options.values()))[0]
    return [layout[index] for index in range(9)], [start]


def _map_for_stage(config, stage_id):
    stories = config["storyStageData"]
    if stage_id in stories:
        story = stories[stage_id]
        stages = story["subStageIdList"].copy()
        initial = story["initialSubStageIndexList"].copy()
    else:
        stages, initial = _explore_map(config, config["exploreStageData"][stage_id]["subStagePoolId"])
    return {"subStage": stages, "initIndex": initial, "unlockIndex": initial.copy()}


def _shop_for_stage(config, stage_id, shop_type):
    shops = config["stageShopListData"]
    if stage_id not in shops:
        return ""
    return next((shop["shopId"] for _, shop in shops[stage_id] if shop["shopType"] == shop_type), "")


def bag_item_group(item_id):
    table = const_json_loader[SANDBOX_PERM_TABLE]["itemData"]
    return BAG_ITEM_GROUPS.get(table[item_id]["itemType"]) if item_id in table else None


def _bag(rows, config):
    constants = config["gameConst"]
    result = {
        "coin": {
            constants["dayPassRecruitRefreshItemId"]: 0,
            constants["aestheticsRewardItem"]: 0,
        },
        "material": {},
        "relic": [],
        "recipe": [],
        "trap": {},
    }
    for row in rows:
        item_id = row["itemId"]
        amount = row["cnt"]
        group = bag_item_group(item_id)
        if amount <= 0 or group is None:
            continue
        items = result[group]
        if group in ("relic", "recipe"):
            if item_id not in items:
                items.append(item_id)
        else:
            items[item_id] = items.get(item_id, 0) + amount
    return result


def create_game(player, request, theme, summary, config, metadata):
    from .base import crop_runes
    from .progress import (
        battle_shop_effect, expedition_garrison, initial_tech_items, node_available, project_bands,
        project_difficulties,
    )

    node = _node(config, request.get("nodeId"))
    node_id = node["nodeId"]
    stage_id = node["stageId"]
    default = config["gameConst"]["defaultDifficultyId"]
    difficulty = request.get("difficultyId") or default
    current = theme["current"]
    if current is not None:
        game = current["game"]
        saved_difficulty = (game["difficultyId"] if "difficultyId" in game else None) or default
        if current["nodeId"] == node_id and saved_difficulty == difficulty:
            if "state" in current and current["state"] == PREPARING:
                from .shop import open_rest_shop

                open_rest_shop(config, current, metadata["run"])
            return {}
        raise ReclamationExpeditionError("Finish the active expedition first")

    progress = theme["map"]["node"]
    if not node_available(theme, config, node):
        raise ReclamationExpeditionError("Expedition node is locked")
    difficulties = config["exploreStageDifficultyData"]
    if not isinstance(difficulty, str) or difficulty not in difficulties:
        raise ReclamationExpeditionError("Unknown expedition difficulty")
    if difficulty != default:
        variations = config["exploreStageData"]
        unlocked = theme["dungeon"]["difficulty"] if "dungeon" in theme else {}
        if (
            stage_id not in variations
            or difficulties[difficulty]["difficultyLevel"] > variations[stage_id]["stageDifficultyMax"]
            or difficulty not in unlocked or unlocked[difficulty]["state"] not in (1, 2)
        ):
            raise ReclamationExpeditionError("Expedition difficulty is locked")

    stage = config["stageData"][stage_id]
    index = metadata.get("index", 0) + 1
    mode_id = theme["game"]["modeId"]
    if mode_id not in config["modeDatas"]:
        raise ReclamationExpeditionError("Unknown expedition mode")
    initial = [
        {"itemId": row["itemId"], "cnt": row["count"]}
        for _, row in stage["initialItemData"] or ()
    ]
    initial.extend(initial_tech_items(theme, config))
    unlocked_tech = set(theme["tech"]["unlock"].copy())
    # The client adds the runes of the mode, the difficulty and the weather itself.
    runes = [*crop_runes(theme), *weather_tech_runes(unlocked_tech), *talent_tech_runes(unlocked_tech)]
    defend, supplies = expedition_garrison(player, theme, config, node)
    shop_discount, shop_stock, shop_rate, task_refresh = battle_shop_effect(unlocked_tech)
    theme["current"] = {
        "nodeId": node_id, "state": SELECT_BAND,
        "game": {
            "idx": index, "openTs": int(faketime()), "difficultyId": difficulty,
            "npcInstId": -1, "day": 1, "weather": "weather_normal", "windDir": 0,
            "power": 0, "pros": 0, "aesth": 0, "success": False,
        },
        "band": {"id": "", "level": 0},
        "map": _map_for_stage(config, stage_id),
        "troop": {
            "slots": [], "chars": {}, "food": {}, "maxRecruit": stage["squadMax"],
            "canRecruit": stage["initialRecruitNum"], "currentRecruit": [],
            "removeChar": [], "defend": defend, "refreshPrice": 0,
        },
        "bag": _bag([*initial, *supplies], config),
        "shop": {
            "shopId": _shop_for_stage(config, stage_id, "REST"),
            "slots": [], "recruit": {"show": False, "price": 0},
            "refreshPrice": 0, "sellPrice": {}, "showBattleShop": True,
        },
        "save": None, "dailyReport": None, "event": None,
        "effect": {
            "rune": runes, "shopRefreshDiscount": shop_discount,
            "shopRefreshFree": int("sandbox_2_tech_resource_16" in unlocked_tech),
            "shopSlotAdd": len(unlocked_tech & {"sandbox_2_tech_resource_4", "sandbox_2_tech_resource_12"}),
            "shopStockAdd": shop_stock, "shopDiscountRate": shop_rate,
            "gapGainItem": {}, "recipeRefreshDiscount": 0, "productAdd": {},
            "trapDrop": {}, "buildReturn": {}, "taskRefreshAdd": task_refresh,
            "initGainItem": {}, "rookieCharIds": [], "sellPrice": {},
        },
    }
    if node_id not in progress or progress[node_id]["state"] == 0:
        progress[node_id] = {"state": 1}
    summary["inCurrent"] = True
    metadata.pop("settlement", None)
    metadata.update(index=index, run={
        "modeId": mode_id, "processedGoods": {}, "economyTier": new_run_tier("sandbox_perm"),
    })
    project_bands(theme, config, metadata)
    project_difficulties(theme, config, metadata)
    return {}


def choose_band(player, request, theme, summary, config, metadata):
    from .progress import apply_band
    from .shop import open_rest_shop

    current = _current(theme)
    band_id = request.get("bandId")
    if current["state"] == PREPARING and band_id == current["band"]["id"]:
        open_rest_shop(config, current, metadata["run"])
        return {}
    if current["state"] != SELECT_BAND:
        raise ReclamationExpeditionError("Expedition is already prepared")
    node = _node(config, current["nodeId"])
    available = config["modeType2BandIdListMap"][node["nodeType"]].copy()
    bands = theme["band"] if "band" in theme else {}
    if band_id not in available or (
        band_id != DEFAULT_BAND and (band_id not in bands or bands[band_id]["level"] < 1)
    ):
        raise ReclamationExpeditionError("Expedition band is locked")
    level = max(1, bands[band_id]["level"]) if band_id in bands else 1
    current["band"] = {"id": band_id, "level": level}
    apply_band(current, config, band_id, level)
    run = metadata["run"]
    run["startingRelics"] = len(current["bag"]["relic"])
    run["startingRecipes"] = len(current["bag"]["recipe"])
    if band_id == "band_slaveholder":
        troop = current["troop"]
        owned_ids = {char["charId"] for _, char in player["troop"]["chars"]}
        reserve_ids, ordinary_slots = reserve_recruits(
            level, troop["canRecruit"], troop["maxRecruit"], owned_ids, random,
        )
        run["reserveCharIds"] = list(reserve_ids)
        current["effect"]["rookieCharIds"] = list(reserve_ids)
        troop["canRecruit"] = ordinary_slots
    current["state"] = PREPARING
    open_rest_shop(config, current, run)
    return {}


def _preparing(theme, daily):
    current = _current(theme)
    if current["state"] != PREPARING or (current["game"]["day"] > 1) != daily:
        raise ReclamationExpeditionError("Expedition is not recruiting")
    return current


def _require_no_pending_dispatch(run):
    dispatch = run.get("dispatch")
    if dispatch is not None and "reply" not in dispatch:
        raise ReclamationExpeditionError("Resolve the expedition dispatch first")


def _dispatch_candidates(player, current, run):
    owned = player["troop"]["chars"].copy()
    table = const_json_loader[CHARACTER_TABLE]
    characters = {
        char_id: {"profession": table[char_id]["profession"]}
        for char_id in {char["charId"] for char in owned.values()} if char_id in table
    }
    troop = current["troop"]
    hired = {char["charId"] for _, char in troop["chars"]}
    defend = troop["defend"]
    garrison = [*defend["mainIds"].copy(), *defend["otherIds"].copy()]
    return dispatch_candidates(
        owned, characters, hired_char_ids=hired, garrison_ids=garrison,
        dispatched_ids=_dispatched_ids(run),
    )


def _blocked_recruits(current, run):
    troop = current["troop"]
    blocked = set(_dispatched_ids(run))
    if "defend" in troop:
        blocked.update(str(instance) for _, instance in troop["defend"]["otherIds"])
    return blocked


def free_recruits(troop):
    """Recruits left today: `canRecruit` is the total of the day, from which the client takes `currentRecruit`."""
    return min(troop["canRecruit"] - len(troop["currentRecruit"]), troop["maxRecruit"] - len(troop["slots"]))


def _append_recruits(troop, added):
    for _, char in added:
        troop["chars"][str(char["instId"])] = char
    troop["slots"] = [*troop["slots"].copy(), *(slot for slot, _ in added)]
    troop["currentRecruit"] = [
        *troop["currentRecruit"].copy(), *(char["instId"] for _, char in added),
    ]


def _recruit(player, current, metadata, selections, allowed_subclasses=None):
    run = metadata["run"]
    recruited = set(run.get("recruited", []))
    # Old saves retain run-local roster copies even without original instance IDs.
    owned = player["troop"]["chars"]
    hired_ids = {char["charId"] for _, char in current["troop"]["chars"]}
    troop = current["troop"]
    slot_count = len(troop["slots"])
    blocked = _blocked_recruits(current, run)
    leaders = {str(instance) for _, instance in troop["defend"]["mainIds"]} if "defend" in troop else set()
    if not isinstance(selections, list) or len(selections) > free_recruits(troop):
        raise ReclamationExpeditionError("Expedition recruitment limit reached")
    characters = const_json_loader[CHARACTER_TABLE]
    added = []
    for slot in selections:
        instance = str(slot.get("charInstId")) if isinstance(slot, dict) else ""
        if instance not in owned:
            raise ReclamationExpeditionError("Expedition requires an owned operator")
        char = owned[instance].copy()
        char_id = char["charId"]
        if instance in recruited or char_id in hired_ids:
            raise ReclamationExpeditionError("Operator is already recruited")
        if instance in blocked:
            raise ReclamationExpeditionError("Operator is already assigned")
        if (
            allowed_subclasses is not None and instance not in leaders
            and characters[char_id]["subProfessionId"] not in allowed_subclasses
        ):
            raise ReclamationExpeditionError("Operator is not on today's recruitment list")
        hired_ids.add(char_id)
        recruited.add(instance)
        new_id = slot_count + len(added) + 1
        char_type = CHAR_LEADER if instance in leaders else CHAR_OWNED
        added.append(({**slot, "charInstId": new_id}, {**char, "instId": new_id, "charType": char_type}))

    if added:
        _append_recruits(troop, added)
        run["recruited"] = sorted(recruited)


def _recruit_guest(troop, run, char_id, selection, char_type):
    _append_recruits(troop, [guest_operator(char_id, len(troop["slots"]) + 1, selection, char_type)])
    run["guests"] = run.get("guests", 0) + 1


def _requested_assist(player, current, run, selections, friend):
    """The support unit of the request, if it can join next to the selected operators."""
    assist = _selected_assist(friend, default_index=0)
    char_id = assist.get("charId") if isinstance(assist, dict) else None
    if not isinstance(char_id, str) or char_id not in shared_roster():
        raise ReclamationExpeditionError("Unknown support operator")
    owned, troop = player["troop"]["chars"], current["troop"]
    keys = [str(slot.get("charInstId")) for slot in selections if isinstance(slot, dict)]
    if char_id in run.get("reserveCharIds", ()) or any(
        key in owned and owned[key]["charId"] == char_id for key in keys
    ):
        raise ReclamationExpeditionError("Operator is already recruited")
    if len(selections) >= free_recruits(troop):
        raise ReclamationExpeditionError("Expedition recruitment limit reached")
    return assist


def init_recruit(player, request, theme, summary, config, metadata):
    current = _preparing(theme, daily=False)
    run = metadata["run"]
    selections = request.get("ownChars")
    friend = request.get("assistFriend")
    if not isinstance(selections, list) or not (selections or friend):
        raise ReclamationExpeditionError("Select at least one operator for the expedition")
    if "initialRoster" in run:
        if run["initialRoster"] == selections and run.get("initialAssist") == (friend or None):
            return {}
        raise ReclamationExpeditionError("Initial expedition recruitment is already complete")
    assist = _requested_assist(player, current, run, selections, friend) if friend else None
    _recruit(player, current, metadata, selections)
    run["initialRoster"] = selections
    troop = current["troop"]
    if assist:
        _recruit_guest(troop, run, assist["charId"], assist, CHAR_ASSIST)
        run["initialAssist"] = friend
    reserve_ids = run.get("reserveCharIds")
    if reserve_ids:
        start = len(troop["slots"]) + 1
        reserves = [reserve_operator(char_id, inst_id) for inst_id, char_id in enumerate(reserve_ids, start)]
        _append_recruits(troop, reserves)
    troop["canRecruit"] = 0
    return {}


def _daily_subclasses(player, current, constants, run):
    roster = player["troop"]["chars"]
    hired = {char["charId"] for _, char in current["troop"]["chars"]}
    blocked = _blocked_recruits(current, run)
    characters = const_json_loader[CHARACTER_TABLE]
    groups = {}
    for instance, char in roster:
        char_id = char["charId"]
        if char_id in hired or instance in blocked:
            continue
        info = characters[char_id]
        groups.setdefault(info["profession"], set()).add(info["subProfessionId"])
    selected = random.sample(sorted(groups), min(len(groups), constants["dayPassRecruitProfessionCount"]))
    subclasses = sorted(set().union(*(groups[profession] for profession in selected)))
    return random.sample(subclasses, min(len(subclasses), constants["dayPassRecruitSubProfessionCount"]))


def get_daily_recruits(player, request, theme, summary, config, metadata):
    current = _preparing(theme, daily=True)
    run = metadata["run"]
    _require_no_pending_dispatch(run)
    constants = config["gameConst"]
    prices = constants["dayPassRecruitRefreshCount"].copy()
    refresh = request.get("refresh") and free_recruits(current["troop"]) > 0

    if "dailySubclasses" not in run or refresh:
        subclasses = _daily_subclasses(player, current, constants, run)
        if refresh and "dailySubclasses" in run:
            times = run.get("refreshCount", 0)
            cost = prices[min(times, len(prices) - 1)]
            coins = current["bag"]["coin"]
            gold = constants["dayPassRecruitRefreshItemId"]
            amount = coins[gold] if gold in coins else 0
            if amount < cost:
                raise ReclamationExpeditionError("Not enough expedition gold to refresh recruitment")
            if cost:
                coins[gold] = amount - cost
            run["refreshCount"] = times + 1
            current["troop"]["refreshPrice"] = prices[min(times + 1, len(prices) - 1)]
        run["dailySubclasses"] = subclasses
        known = {
            char["charId"] for troop in (player["troop"], current["troop"]) for _, char in troop["chars"]
        }
        run["dailyTemporary"] = draw_temporary(constants["tempRecruitPercentage"], known, random)
    temporary = run.get("dailyTemporary")
    return {
        "subProfessionList": run["dailySubclasses"],
        "tempCharList": [temporary_offer(temporary)] if temporary else [], "rookieCharList": [],
    }


def daily_recruit(player, request, theme, summary, config, metadata):
    current = _preparing(theme, daily=True)
    run = metadata["run"]
    _require_no_pending_dispatch(run)
    selection = request.get("ownChar") or request.get("thirdChar")
    if isinstance(selection, dict) and selection in run.get("dailyRecruits", []):
        return {}
    if not request.get("ownChar") and isinstance(selection, dict):
        troop, char_id = current["troop"], run.get("dailyTemporary")
        if not char_id or selection.get("charId") != char_id:
            raise ReclamationExpeditionError("Operator is not on today's recruitment list")
        if free_recruits(troop) < 1:
            raise ReclamationExpeditionError("Expedition recruitment limit reached")
        _recruit_guest(troop, run, char_id, selection, CHAR_TEMPORARY)
        run["dailyTemporary"] = None
        run.setdefault("dailyRecruits", []).append(selection)
        return {}
    subclasses = run.get("dailySubclasses")
    if subclasses is None:
        subclasses = _daily_subclasses(player, current, config["gameConst"], run)
    _recruit(player, current, metadata, [selection], set(subclasses))
    run["dailySubclasses"] = subclasses
    run.setdefault("dailyRecruits", []).append(selection)
    return {}


def battle_start(player, request, theme, summary, config, metadata):
    current = _current(theme)
    run = metadata["run"]
    _require_no_pending_dispatch(run)
    pending = run.get("battle")
    stage = _stage(config, current)
    if current["state"] == BATTLING:
        if pending is not None:
            if pending["stageId"] != stage["stageId"] or pending["day"] != current["game"]["day"]:
                raise ReclamationExpeditionError("Expedition battle is no longer active")
            return pending["reply"]
        raise ReclamationExpeditionError("Expedition battle is missing")
    if current["state"] != PREPARING or not len(current["troop"]["slots"]):
        raise ReclamationExpeditionError("Expedition is not ready to start")
    battle_id = str(uuid4())
    stage_id = stage["stageId"]
    response = {
        "battleId": battle_id,
        "battleShopId": _shop_for_stage(config, stage_id, "BATTLE"),
    }
    run["battle"] = {
        "id": battle_id, "day": current["game"]["day"], "stageId": stage_id, "reply": response,
    }
    current["troop"]["currentRecruit"] = []
    current["troop"]["canRecruit"] = 0
    current["state"] = BATTLING
    return response


def _battle_snapshot(request, day):
    payload = request.get("sandboxV3Data")
    snapshot = payload.get("saveData") if isinstance(payload, dict) else None
    saved_day = snapshot.get("day", day) if isinstance(snapshot, dict) else None
    if type(saved_day) is not int or saved_day != day:
        raise ReclamationExpeditionError("Expedition snapshot does not match the current day")
    for key in ("powerValue", "prosperity", "aesthetics"):
        value = snapshot.get(key)
        if type(value) not in (int, float) or value < 0 or (type(value) is float and not isfinite(value)):
            raise ReclamationExpeditionError("Invalid expedition snapshot totals")
    item_rows = snapshot.get("itemSave", [])
    if not isinstance(item_rows, list) or any(
        not isinstance(row, dict) or not isinstance(row.get("itemId"), str)
        or type(row.get("cnt")) is not int or row["cnt"] < 0 for row in item_rows
    ):
        raise ReclamationExpeditionError("Invalid expedition snapshot items")
    return payload, snapshot


def battle_finish(player, request, theme, summary, config, metadata):
    from .player_summary import record_buildings

    current = _current(theme)
    run = metadata["run"]
    try:
        decoded = decode_battle_log(player, request.get("data"))
    except (TypeError, ValueError):
        raise ReclamationExpeditionError("Invalid expedition battle report") from None
    if (
        not isinstance(decoded, dict) or type(decoded.get("completeState")) is not int
        or decoded["completeState"] not in (FAILED, PASSED, COMPLETE)
    ):
        raise ReclamationExpeditionError("Invalid expedition battle result")

    battle_id = decoded.get("battleId")
    last = run.get("lastBattle")
    if last and battle_id == last["id"]:
        return {}
    pending = run.get("battle")
    if (
        current["state"] != BATTLING or pending is None
        or battle_id != pending["id"] or current["game"]["day"] != pending["day"]
        or decoded.get("stageId", pending["stageId"]) != pending["stageId"]
    ):
        raise ReclamationExpeditionError("Expedition battle is no longer active")

    day = pending["day"]
    stage = _stage(config, current)
    if stage["stageId"] != pending["stageId"]:
        raise ReclamationExpeditionError("Expedition battle is no longer active")
    if not 1 <= day <= stage["maxDay"]:
        raise ReclamationExpeditionError("Expedition day limit reached")
    payload, snapshot = _battle_snapshot(request, day)
    indices = snapshot.get("unlockIndex")
    if indices is None and "roomSave" in snapshot:
        rooms = snapshot["roomSave"]
        if not isinstance(rooms, list) or any(not isinstance(room, dict) for room in rooms):
            raise ReclamationExpeditionError("Invalid expedition room snapshot")
        indices = [room.get("index") for room in rooms]
    if indices is not None and (
        not isinstance(indices, list) or any(
            type(index) is not int or not 0 <= index < len(current["map"]["subStage"])
            for index in indices
        )
    ):
        raise ReclamationExpeditionError("Invalid expedition room snapshot")

    power = snapshot["powerValue"]
    target_met = power >= stage["targetPowerValue"]
    give_up = payload.get("giveUp")
    statis = payload.get("statis")
    finish_reason = statis.get("finishType") if isinstance(statis, dict) else None
    # The V3 immediate-settlement action reports QUIT even when the target was reached.
    completed = not give_up and (
        decoded["completeState"] != FAILED
        or (
            target_met and type(give_up) is int and give_up == 0
            and type(finish_reason) is int and finish_reason == FINISH_REASON_QUIT
        )
    )
    success = completed and target_met
    can_continue = bool(
        completed and not success and day < stage["maxDay"]
        and power >= stage["dayTargetValues"][day - 1]
    )
    completed_tasks = set()
    if completed:
        completed_tasks = record_opening_reclamation_expedition_tasks(config, stage, run, statis, day)
    if payload.get("giveUp"):
        run.pop("flaxCredit", None)
    elif credit := flax_credit(
        config, statis, current["nodeId"], completed_tasks,
        can_continue=can_continue, success=success, credited=run.get("flaxCredit", 0),
    ):
        run["flaxCredit"] = run.get("flaxCredit", 0) + credit
    game = current["game"]
    report = None
    if can_continue:
        weather, run["nextWindDir"] = expedition_forecast(config)
        factor = config["paramData"][stage["statParams"]]["aesthParams"][str(day)]
        report = {
            "gainPower": int(power - game["power"]),
            "pros": int(snapshot["prosperity"]),
            "aesth": int(snapshot["aesthetics"]),
            "aesthCoin": int(Decimal(str(snapshot["aesthetics"])) * Decimal(str(factor))),
            "weather": weather or game["weather"],
        }
    current["dailyReport"] = report
    game["power"] = power
    game["pros"] = snapshot["prosperity"]
    game["aesth"] = snapshot["aesthetics"]
    game["success"] = success
    # A supplied snapshot replaces old keys. OverlayJson normally merges dictionaries.
    if "save" not in current or current["save"] is None:
        current["save"] = snapshot
    else:
        apply_mission_changes(current["save"], current["save"].copy(), snapshot)
    if "itemSave" in snapshot:
        bag = current["bag"]
        apply_mission_changes(bag, bag.copy(), _bag(snapshot["itemSave"], config))
    if indices is not None:
        current["map"]["unlockIndex"] = list(dict.fromkeys([*current["map"]["unlockIndex"].copy(), *indices]))
    current["state"] = DAY_RESULT
    run.setdefault("weatherByDay", {})[str(day)] = game["weather"]
    run["lastBattle"] = {
        "id": battle_id, "day": day, "terminal": not can_continue,
        "success": success, "finishedTs": int(faketime()),
        "stageId": stage["stageId"],
        **{key: payload[key] for key in ("giveUp", "npcOutput", "boxDrop", "statis") if key in payload},
    }
    if not give_up and isinstance(statis, dict):
        shop_cost = statis.get("shopCostGold")
        if type(shop_cost) is int and shop_cost > 0:
            run["goldSpent"] = run.get("goldSpent", 0) + shop_cost
    lucky = payload.get("boxDrop")
    if not give_up and type(lucky) is int and lucky > 0:
        run["luckyDrops"] = min(run.get("luckyDrops", 0) + lucky, config["gameConst"]["luckyRewardMax"])
    built = statis.get("buildItem") if isinstance(statis, dict) else None
    if (
        not give_up and isinstance(built, dict)
        and stage["stageId"] in config["exploreStageData"]
    ):
        totals = run.get("processedGoods", {}).copy()
        record_buildings(run, config, built)
        for item_id in PROCESSED_GOODS:
            count = built.get(item_id)
            if type(count) is int and count > 0:
                totals[item_id] = totals.get(item_id, 0) + count
        run["processedGoods"] = totals
    record_battle_talk(run, payload)
    run.pop("battle", None)
    return {}


def restore_old_expedition(player):
    """Give an expedition of a release up to 2026-12-12 the data that its next step needs."""
    # These parts are missing until the player first opens the mode.
    sandbox = player["sandboxPerm"] if "sandboxPerm" in player else {}
    templates = sandbox["template"] if "template" in sandbox else {}
    for topic_id, theme in templates["SANDBOX_V3"] if "SANDBOX_V3" in templates else ():
        current = theme["current"] if "current" in theme else None
        if current is None:
            continue
        metadata = player.extra_save.save_obj.setdefault(EXPEDITION_KEY, {})
        game = current["game"]
        if "run" not in metadata:
            metadata["run"] = {"processedGoods": {}}
            if current["state"] in (BATTLING, DAY_RESULT) and not game["success"]:
                # The first releases kept no battle outcome, so the day is played again.
                current["state"] = PREPARING
            continue
        run = metadata["run"]
        last = run.get("lastBattle")
        if current["state"] != DAY_RESULT or not last or last["terminal"] or "nextWindDir" in run:
            continue
        config = const_json_loader[SANDBOX_PERM_TABLE]["detail"]["SANDBOX_V3"][topic_id]
        day = game["day"]
        weather, wind = expedition_forecast(config)
        report = current["dailyReport"] if "dailyReport" in current else None
        if report is None:
            factor = config["paramData"][_stage(config, current)["statParams"]]["aesthParams"][str(day)]
            current["dailyReport"] = {
                "gainPower": int(last.get("gainPower", game["power"])),
                "pros": int(game["pros"]),
                "aesth": int(game["aesth"]),
                "aesthCoin": int(Decimal(str(game["aesth"])) * Decimal(str(factor))),
                "weather": weather or game["weather"],
            }
        elif report["weather"] != weather:
            wind = 0
        run["nextWindDir"] = wind


def next_day(player, request, theme, summary, config, metadata):
    current = _current(theme)
    run = metadata["run"]
    game = current["game"]
    day = game["day"]
    previous = run.get("lastBattle")
    if current["state"] == PREPARING and previous and day == previous["day"] + 1:
        return {}
    stage = _stage(config, current)
    if (
        current["state"] != DAY_RESULT or not previous or previous["day"] != day
        or previous["terminal"] or day >= stage["maxDay"]
        or previous.get("stageId", stage["stageId"]) != stage["stageId"]
        or current["dailyReport"] is None or "nextWindDir" not in run
    ):
        raise ReclamationExpeditionError("Expedition cannot continue to the next day")
    troop = current["troop"]
    game["day"] = day + 1
    game["weather"] = current["dailyReport"]["weather"]
    game["windDir"] = run.pop("nextWindDir")
    current["state"] = PREPARING
    troop["canRecruit"] = max(
        0, min(stage["dayPassRecruitNum"], troop["maxRecruit"] - len(troop["slots"]))
    )
    troop["currentRecruit"] = []
    troop["refreshPrice"] = 0
    for field in ("dailySubclasses", "dailyTemporary", "refreshCount", "dailyRecruits"):
        run.pop(field, None)
    from .shop import _add_to_bag, open_rest_shop

    rest_income = current["dailyReport"]["aesthCoin"]
    if current["band"]["id"] == "band_urbanplanner" and current["band"]["level"] >= 3:
        rest_income += 5
    if rest_income:
        bag = current["bag"].copy()
        _add_to_bag(bag, config["gameConst"]["aestheticsRewardItem"], rest_income)
        current["bag"] = bag
    open_rest_shop(config, current, run)
    if current["event"] is None and dispatch_day(day + 1, game["power"], previous, stage=stage):
        event = dispatch_event(
            config, _dispatch_candidates(player, current, run), node_id=current["nodeId"], day=day + 1,
        )
        current["event"] = event
        run["dispatch"] = {"day": day + 1}
    return {}


def event_choice(player, request, theme, summary, config, metadata):
    from .shop import _add_to_bag

    current = _current(theme)
    run = metadata["run"]
    dispatch = run.get("dispatch")
    if dispatch is None:
        raise ReclamationExpeditionError("No active expedition dispatch")
    choice_id, char_list = request.get("choiceId"), request.get("charList")
    if char_list is None and "charList" in request:
        # The client sends null for a choice that requires no operators.
        char_list = []
    if "reply" in dispatch:
        if (
            choice_id == dispatch["choiceId"] and isinstance(char_list, list)
            and sorted(map(str, char_list)) == sorted(dispatch["charInstIds"])
        ):
            return dispatch["reply"]
        raise ReclamationExpeditionError("Expedition dispatch is already resolved")

    event = current["event"]
    if current["state"] != PREPARING or current["game"]["day"] != dispatch["day"] or event is None:
        raise ReclamationExpeditionError("Expedition dispatch is unavailable")
    offer = next((choice for _, choice in event["choices"] if choice["choiceId"] == choice_id), None)
    if offer is None or not offer["available"]:
        raise ReclamationExpeditionError("Unknown or unavailable expedition dispatch choice")
    choice = dispatch_choice(
        config, _dispatch_candidates(player, current, run), choice_id, char_list,
        scene_id=event["sceneId"],
    )
    if choice is None:
        raise ReclamationExpeditionError("Expedition dispatch requires eligible operators")

    items = offer["rewardItemList"].copy()
    if items:
        from ..player_summary import count_item

        bag = current["bag"].copy()
        for item in items:
            _add_to_bag(bag, item["id"], item["count"])
            count_item(run, "resources", item["id"], item["count"])
        current["bag"] = bag
    reply = {"items": items, "finish": True}
    if choice["charInstIds"]:
        run.setdefault("dispatchedIds", []).extend(choice["charInstIds"])
        run["dispatches"] = run.get("dispatches", 0) + 1
    dispatch.update(choiceId=choice_id, charInstIds=choice["charInstIds"], reply=reply)
    current["event"] = None
    # Republish the day so the response leaves dispatch for the right rest phase.
    current["state"] = PREPARING
    current["game"]["day"] = dispatch["day"]
    return reply


def give_up_game(player, request, theme, summary, config, metadata):
    if theme["current"] is not None:
        theme["current"] = None
        summary["inCurrent"] = False
    metadata.pop("run", None)
    return {}
