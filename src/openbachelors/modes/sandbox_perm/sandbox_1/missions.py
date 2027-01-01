import re

from ....util import run_random as random
from ....const.filepath import CHARACTER_TABLE, SANDBOX_PERM_TABLE
from ....util.const_json_loader import const_json_loader
from ...run_economy import economy
from .economy import add_balance, add_food, economy_error, material_destination
from .progress import ASSESSMENT_KEY, record_v2_achievement, record_v2_decisions
from .story_progress import choose_story_event
from .town_mission import STONE_MISSION_NODE, TOWNS, station_opened


STONE_MISSION_READY_DAY = "opening_reclamation_v2_stone_mission_day"
TOWN_MISSION_DAYS = "opening_reclamation_v2_town_mission_days"
SUPPLY_GROUPS_PAID = "opening_reclamation_v2_supply_groups_paid"
EXPEDITION_YIELDS = "opening_reclamation_v2_expedition_yields"
_MISSION_SOURCE = "opening-stone-mission"  # Also recognizes pins saved by the single-town implementation.
_EXPEDITION = 10
_BANDIT = 3
_MINING_GUIDE = "sandbox_1_craft_13"
# Item type of the pool behind the words of a reward; no pool holds gathering tools.
_RANDOM_REWARDS = {
    "随机食品": "FOOD", "品质更好的随机食品": "FOOD",
    "随机支援道具": "TACTICAL", "低级支援道具": "TACTICAL", "高级支援道具": "TACTICAL",
    "随机设施": "BUILDING", "普通设施": "BUILDING", "较好的设施": "BUILDING",
}


def random_pool(detail, reward):
    kind, (low, high) = _RANDOM_REWARDS[reward], economy("reward.rarities")[reward]
    foods, traps = detail["foodData"], detail["itemTrapData"]
    return [
        key for key, item in const_json_loader[SANDBOX_PERM_TABLE]["itemData"]
        if key.startswith("sandbox_1_") and item["itemType"] == kind and low <= item["itemRarity"] <= high
        and (foods[key]["recipes"] if kind == "FOOD" else traps[key]["itemTag"] != "COLLECTION")
    ]


def expedition_ranges(detail, expedition_id):
    """Return (item pool, low, high) for every separate draw."""
    # Some expedition IDs name a different food than the actual return.
    if expedition_id not in detail["expeditionData"]:
        return
    desc = detail["expeditionData"][expedition_id]["desc"]
    _, _, reward = desc.strip().rstrip("。").partition("，获得")
    items = const_json_loader[SANDBOX_PERM_TABLE]["itemData"]
    names = {
        item["itemName"]: key for key, item in items
        if key.startswith("sandbox_1_") and item["itemType"] in ("BUILDINGMAT", "FOODMAT", "SPECIALMAT")
    }
    ranges = []
    for entry in re.split("[与、]", reward):
        match = re.fullmatch(r"([0-9]+)(?:-([0-9]+))?[份个](.+)", entry)
        if match and match[3] in _RANDOM_REWARDS and not match[2]:
            ranges.extend([(random_pool(detail, match[3]), 1, 1)] * int(match[1]))
        elif match and match[3] in names and match[2]:
            ranges.append(([names[match[3]]], int(match[1]), int(match[2])))
        else:
            return
    return ranges


def _draw_yield(theme, detail, node, expedition_id, rng=random):
    bag = theme["bag"]
    guided = "craft" in bag and _MINING_GUIDE in bag["craft"].copy()
    bonus = economy("expedition.guide_bonus").get(node) if guided else None
    amounts = {}
    for pool, low, high in expedition_ranges(detail, expedition_id) or ():
        item = rng.choice(pool)
        if bonus and bonus[0] == item:
            low, high = low + bonus[1], high + bonus[2]
        add_balance(amounts, item, rng.randint(low, high))
    return amounts


def _event_choice(world, request, dungeon="main"):
    node_id, event_id, choice_id = (
        request.get("nodeId"), request.get("eventId"), request.get("choiceId"),
    )
    if not all(isinstance(key, str) for key in (node_id, event_id, choice_id)):
        return None
    nodes = world.theme[dungeon]["event"]["node"]
    events = world.detail["eventData"]
    choices = world.detail["eventChoiceData"]
    if node_id not in nodes or event_id not in events or choice_id not in choices:
        return None
    scenes = world.detail["eventSceneData"]
    for _, event in nodes[node_id]:
        scene = event["scene"]
        if event["id"] == event_id and scene in scenes:
            if choice_id in scenes[scene]["choiceIds"].copy():
                return choices[choice_id]


def choose_event(world, request):
    from .encounters import choose_encounter
    from .rift import active_rift

    if active_rift(world):
        return choose_encounter(world, request, _event_choice(world, request, "rift")) or economy_error(
            "Unknown Reclamation event choice"
        )
    choice = _event_choice(world, request)
    if choice is not None and request["eventId"] == "questevent_baselvl":
        pins = world.theme["main"]["event"]["node"]
        rows = pins[request["nodeId"]].copy()
        for row in rows:
            if row["id"] == request["eventId"] and not row["state"]:
                row["state"] = 1
                pins[request["nodeId"]] = rows
        return {"success": True, "items": [], "finish": True}
    story_reply = choose_story_event(world, request, choice)
    if story_reply is not None:
        return story_reply
    encounter_reply = choose_encounter(world, request, choice)
    if encounter_reply is not None:
        return encounter_reply
    if choice is None:
        return economy_error("Unknown Reclamation event choice")
    if choice["type"] != "LEAVE" or choice["costAction"] != 0:
        return economy_error("This Reclamation event requires an unavailable story script")
    return {"success": True, "items": [], "finish": True}


def _mission_rows(theme):
    if "mission" in theme and theme["mission"] is not None:
        return theme["mission"]["squad"].copy()
    return []


def _town_day(extra, node):
    if node == STONE_MISSION_NODE:
        return extra.get(STONE_MISSION_READY_DAY)
    return extra.get(TOWN_MISSION_DAYS, {}).get(node)


def _set_town_day(extra, node, day):
    if node == STONE_MISSION_NODE:
        extra[STONE_MISSION_READY_DAY] = day
    else:
        extra.setdefault(TOWN_MISSION_DAYS, {})[node] = day


def _occupied(main, node):
    return any(
        raid["enemyRushType"] == _BANDIT and raid["path"] and raid["path"][0] == node
        and any(count for count, _ in raid["enemy"])
        for raid in main["enemy"]["enemyRush"].copy().values()
    )


def refresh_v2_missions(theme, extra, detail):
    main = theme["main"]
    day = main["game"]["day"]
    pins = main["event"]["node"]
    existing = pins.copy()
    busy = {row["nodeId"] for row in _mission_rows(theme) if "nodeId" in row}
    events = detail["eventData"]
    used = {row["instId"] for rows in existing.values() for row in rows if "instId" in row}
    offers = None
    for node, info in main["map"]["node"].copy().items():
        if node not in TOWNS and info["type"] != _EXPEDITION:
            continue
        rows = existing.get(node, [])
        others = [row for row in rows if (row.get("src") or {}).get("id") != _MISSION_SOURCE]
        offer = next((row for row in rows if row not in others), None)
        if node in TOWNS:
            ready = _town_day(extra, node)
            event = TOWNS[node][1]
            available = ready is not None and ready <= day and not _occupied(main, node)
        else:
            # A local rotation keeps a caravan's offer stable until it is taken.
            available = info["state"] >= 2 and not others
            if not available or node in busy or offer:
                if offer and (not available or node in busy):
                    pins[node] = others
                continue
            if offers is None:
                offers = [
                    key for key, row in events if row["type"] == "MISSION"
                    and expedition_ranges(detail, key + "_1") and expedition_ranges(detail, key + "_2")
                ]
            if not offers:
                continue
            event = offers[(day + int(node[1:], 16)) % len(offers)]
        if not available or node in busy:
            if offer:
                pins[node] = others
            continue
        if offer or any(row["id"] == event for row in others):
            continue
        instance = day * 1000
        while instance in used:
            instance += 1
        used.add(instance)
        pins[node] = [*others, {
            "id": event, "scene": events[event]["enterSceneId"],
            "src": {"type": 2, "id": _MISSION_SOURCE}, "day": day, "instId": instance,
        }]


def finish_town_mission_battle(world, node, rows):
    station = world.game_const["mineTrapId"]
    if _town_day(world.extra, node) is None and station_opened(rows, station, TOWNS[node][2]):
        _set_town_day(world.extra, node, world._game()["day"])
        refresh_v2_missions(world.theme, world.extra, world.detail)


def _supply_operators(theme):
    if "supply" in theme and theme["supply"] is not None:
        return theme["supply"]["char"].copy()
    return []


def _available_operators(player_data, theme, requested, *, other=()):
    if not isinstance(requested, list) or any(type(char) is not int for char in requested):
        return False
    if len(set(requested)) != len(requested):
        return False
    roster = player_data["troop"]["chars"]
    busy = set(theme["troop"]["usedChar"].copy()) | set(other)
    return all(str(char) in roster and char not in busy for char in requested)


def start_mission(world, request):
    node, event, choice_id = request.get("nodeId"), request.get("eventId"), request.get("choiceId")
    theme = world.theme
    rows = _mission_rows(theme)
    chars = request.get("charList")
    choices = world.detail["eventChoiceData"]
    if not isinstance(choice_id, str) or choice_id not in choices or choices[choice_id]["type"] != "MISSION":
        return economy_error("Unknown Reclamation expedition")
    expedition_id = choices[choice_id]["expeditionId"]
    for row in rows:
        if row.get("nodeId") == node:
            if (
                row.get("eventId") == event and row.get("charList") == chars
                and row.get("expeditionId") == expedition_id
            ):
                return {"finish": True}
            return economy_error("That Reclamation expedition is already active")
    if _event_choice(world, request) is None:
        return economy_error("Unknown Reclamation expedition")
    if not expedition_ranges(world.detail, expedition_id):
        return economy_error("Reclamation expedition reward data is unavailable")
    game = world._game()
    if node in TOWNS:
        ready_day = _town_day(world.extra, node)
        if (
            event != TOWNS[node][1] or ready_day is None or game["day"] < ready_day
            or _occupied(theme["main"], node)
        ):
            return economy_error("Reclamation expedition is unavailable")
    unavailable = _supply_operators(theme)
    for row in rows:
        unavailable.extend(row.get("charList", []))
    info = world.detail["expeditionData"][expedition_id]
    if not _available_operators(world.player_data, theme, chars, other=unavailable):
        return economy_error("Invalid Reclamation expedition operators")
    if len(chars) != info["charCnt"]:
        return economy_error("Wrong Reclamation expedition squad size")
    operators = world.player_data["troop"]["chars"]
    catalogue = const_json_loader[CHARACTER_TABLE]
    professions = set(info["professions"].copy())
    for char in chars:
        operator = operators[str(char)]
        if (
            operator["evolvePhase"] < info["minEliteRank"]
            or catalogue[operator["charId"]]["profession"] not in professions
        ):
            return economy_error("Reclamation expedition operator requirement is incomplete")
    cook = theme["cook"]
    if game["ap"] < info["costAction"] or cook["drink"] < info["costDrink"]:
        return economy_error("Not enough Reclamation expedition resources")
    game["ap"] -= info["costAction"]
    cook["drink"] -= info["costDrink"]
    record_v2_decisions(world, info["costAction"])
    rows.append({
        "expeditionId": expedition_id, "nodeId": node, "eventId": event,
        "charList": chars, "endDay": game["day"] + info["duration"], "day": info["duration"],
    })
    theme["mission"] = {"squad": rows}
    # Fixed at dispatch, so loading a save cannot draw again.
    world.extra.setdefault(EXPEDITION_YIELDS, {})[node] = _draw_yield(theme, world.detail, node, expedition_id)
    refresh_v2_missions(theme, world.extra, world.detail)
    return {"finish": True}


def advance_v2_missions(world, day, detail, *, challenge=False):
    """Bring home the expeditions that are due; return what the captured towns gave."""
    mission = world.get("mission")
    if not mission:
        return {}
    completing = []
    rewards, town_goods = {}, {}
    yields = world.get(EXPEDITION_YIELDS, {})
    for row in mission["squad"]:
        if not challenge and row["endDay"] > day:
            continue
        node = row.get("nodeId")
        # The stone station keeps its ordinary due date in the challenge copy.
        if challenge and node == STONE_MISSION_NODE:
            continue
        expedition = row.get("expeditionId")
        # The original wood expedition had no readiness marker in saved worlds.
        if node in TOWNS and (
            (_town_day(world, node) is None and node != "n0446") or row.get("eventId") != TOWNS[node][1]
            or expedition not in (TOWNS[node][1] + "_1", TOWNS[node][1] + "_2")
        ):
            continue
        if not isinstance(expedition, str):
            continue
        # Older dispatches have no stored yield. The assessment save and the next day must agree on it.
        rng = random.Random(f"{node}:{row['endDay']}:{expedition}")
        amounts = yields.pop(node, None) or _draw_yield(world, detail, node, expedition, rng)
        if not amounts:
            continue
        completing.append(row)
        if node in TOWNS and not challenge:
            _set_town_day(world, node, day + 1)
        for item, count in amounts.items():
            destination = material_destination(world, item)
            if destination is None:
                add_food(world["cook"], item, count)
            else:
                add_balance(destination, item, count)
            add_balance(rewards, item, count)
            if node in TOWNS:
                add_balance(town_goods, item, count)
    mission["squad"] = [row for row in mission["squad"] if row not in completing]
    if not challenge:
        for row in mission["squad"]:
            row["day"] = max(0, row["endDay"] - day)
    if not completing:
        return {}
    world["main"]["report"]["daily"]["mission"] = {
        "squad": [row["charList"] for row in completing],
        "reward": [{"itemId": item, "count": count} for item, count in rewards.items()],
    }
    return town_goods


def _week(world, day):
    days = world.game_const["daysBetweenAssessment"]
    return (day - 1) // days


def _owned_supply_count(roster, assigned):
    return len({char for char in assigned if type(char) is int and str(char) in roster})


def refresh_v2_supply(theme, detail):
    """Keep the operator support record in step with the base level; the client opens the page only by it."""
    level = theme["base"]["baseLv"]
    if "supply" not in theme or theme["supply"] is None:
        theme["supply"] = {"unlock": False, "enable": False, "slotCnt": 0, "char": []}
    supply = theme["supply"]
    current = {
        "unlock": level >= detail["basicConst"]["logisticsUnlockLevel"],
        "slotCnt": detail["baseUpdate"][level - 1]["entryCount"],
    }
    for key, value in current.items():
        if supply[key] != value:
            supply[key] = value


def _pay_supply_groups(cook, count, paid):
    groups = (count + 5) // 6
    cost = max(0, groups - paid)
    if cost > cook["drink"]:
        return None
    if cost:
        cook["drink"] -= cost
    return max(groups, paid)


def advance_supply_week(snapshot, roster):
    if SUPPLY_GROUPS_PAID not in snapshot:
        return
    snapshot[SUPPLY_GROUPS_PAID] = 0
    supply = snapshot.get("supply")
    if not supply or not supply["char"]:
        return
    count = _owned_supply_count(roster, supply["char"])
    paid = _pay_supply_groups(snapshot["cook"], count, 0)
    if paid is not None:
        snapshot[SUPPLY_GROUPS_PAID] = paid
    supply["enable"] = bool(paid)


def set_supply(world, request):
    theme = world.theme
    level = theme["base"]["baseLv"]
    basic = world.detail["basicConst"]
    if level < basic["logisticsUnlockLevel"]:
        return economy_error("Reclamation logistics is locked")
    requested = request.get("charList")
    unavailable = [char for row in _mission_rows(theme) for char in row.get("charList", [])]
    if not _available_operators(world.player_data, theme, requested, other=unavailable):
        return economy_error("Invalid Reclamation logistics operators")
    prior = _supply_operators(theme)
    if not requested and prior:
        for char in prior:
            remove_supply(world, {"charInstId": char})
        return {}
    added = [char for char in requested if char not in prior]
    slot_count = world.detail["baseUpdate"][level - 1]["entryCount"]
    removed = world.checkpoints.get("supply_removals", {})
    week = _week(world, world._game()["day"])
    if any(str(char) in removed and _week(world, removed[str(char)]) == week for char in added):
        return economy_error("That operator can only return in the next Reclamation week")
    if len(prior) + len(added) > slot_count:
        return economy_error("Not enough Reclamation logistics slots")
    grouped = SUPPLY_GROUPS_PAID in world.extra
    retry = grouped and prior and not theme["supply"]["enable"] and set(requested) == set(prior)
    if not added and not retry:
        return {}
    if (world._game()["day"] - 1) % world.game_const["daysBetweenAssessment"]:
        return economy_error("Assign Reclamation logistics at the start of a week")
    assigned = [*prior, *added]
    roster = world.player_data["troop"]["chars"]
    previous_count = _owned_supply_count(roster, prior)
    current_count = _owned_supply_count(roster, assigned)
    cook = theme["cook"]
    if grouped:
        paid = _pay_supply_groups(cook, current_count, world.extra[SUPPLY_GROUPS_PAID])
        if paid is None:
            return economy_error("Not enough Reclamation energy drinks")
        world.extra[SUPPLY_GROUPS_PAID] = paid
    else:
        cost = len(added) * basic["logisticsDrinkCost"]
        if cook["drink"] < cost:
            return economy_error("Not enough Reclamation energy drinks")
        cook["drink"] -= cost
    theme["supply"] = {"unlock": True, "enable": True, "slotCnt": slot_count, "char": assigned}
    for threshold, achievement in ((6, "achieve_2_9"), (12, "achieve_2_10")):
        if previous_count < threshold <= current_count:
            record_v2_achievement(world, achievement)
    return {}


def remove_supply(world, request):
    theme = world.theme
    char = request.get("charInstId")
    assigned = _supply_operators(theme)
    if type(char) is not int or char not in assigned:
        return economy_error("Unknown Reclamation logistics operator")
    assigned.remove(char)
    theme["supply"]["char"] = assigned
    if not assigned:
        theme["supply"]["enable"] = False
    elif SUPPLY_GROUPS_PAID not in world.extra:
        theme["supply"]["enable"] = True
    removals = world.checkpoints.setdefault("supply_removals", {})
    removals[str(char)] = world._game()["day"]
    world.extra[ASSESSMENT_KEY] = world.checkpoints
    return {}
