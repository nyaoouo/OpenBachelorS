from . import run_random as random
from .opening_reclamation_v2_economy import (
    add_balance, add_food, add_keepsake, economy_error, material_destination, pay_costs,
)
from .opening_reclamation_v2_missions import _RANDOM_REWARDS, random_pool, refresh_v2_missions
from .opening_reclamation_v2_progress import (
    _record_v2_craft_units, record_v2_achievement, record_v2_blocks, record_v2_decisions,
)
from .opening_reclamation_v2_raids import boars_can_come, spawn_event_raid
from .opening_reclamation_v2_runes import refresh_event_runes
from .opening_reclamation_v2_special import record_v2_zone_unlock, reveal_v2_neighbors
from .opening_reclamation_v2_weather import can_improve_weather, improve_weather
from .opening_reclamation_v2_story_progress import _active_story, _refresh_story_pins


_ENCOUNTER = 9
_SOURCE = "opening-encounter"
_CYCLE = 6
_FORWARD_CAMP = 14
_EXPLORED = 2
_KEEPSAKES = {"event_forest_3": "craft_11", "event_bug_1": "craft_8"}
_BEACON = "beacon_1_1"
_WEATHER = "weather_1_1"
# These can end without a free way through, which would close a block that was never passed.
_PAID_EVENTS = {
    f"event_{name}" for name in (
        "water_2", "weapon_1", "weapon_2", "restaurant_1", "trade_1", "beacon_1", "forest_3", "weather_1", "pray_1", "pray_2",
    )
}

# What the texts of the choices promise: costs and the range of every gain.
_RESULTS = {
    "wood_1_1": ({}, {"wood": (18, 23)}),
    "stone_1_1": ({}, {"stone": (8, 13)}),
    "iron_1_1": ({}, {"iron": (4, 7)}),
    "diamond_1_1": ({}, {"diamond": (2, 2)}),
    "diamond_1_2": ({}, {"diamond": (1, 3)}),
    "water_1_1": ({}, {"water": (8, 13)}),
    "water_2_1": ({"water": 5}, {"water": (10, 20)}),
    "package_1_1": ({}, {"wood": (8, 13), "stone": (4, 7), "iron": (0, 3)}),
    "gold_1_1": ({}, {"gold": (55, 65)}),
    "wheat_1_1": ({}, {"wheat": (5, 8)}),
    "crab_1_1": ({}, {"crab": (7, 10)}),
    "deer_1_1": ({}, {"venison": (3, 4)}),
    "beef_1_1": ({}, {"beef": (2, 3)}),
    "bird_1_1": ({}, {"poultry": (4, 5)}),
    "epicdeer_1_1": ({}, {"supermeat": (1, 1)}),
    "epicdeer_1_2": ({}, {"condiment": (1, 1)}),
    "turtle_1_1": ({"gold": 100}, {"ttlmeat": (2, 2)}),
    "turtle_1_2": ({}, {"condiment": (1, 1)}),
    "business_1_1": ({"wood": 10}, {"gold": (110, 130)}),
    "business_1_2": ({"stone": 8}, {"gold": (150, 170)}),
    "business_1_3": ({}, {"gold": (55, 65)}),
    "business_2_1": ({"crab": 5}, {"gold": (90, 110)}),
    "business_2_2": ({"venison": 3}, {"gold": (110, 130)}),
    "business_2_3": ({}, {"gold": (55, 65)}),
    "weapon_1_1": ({"gold": 20}, {"低级支援道具": (1, 1)}),
    "weapon_2_1": ({"gold": 50}, {"高级支援道具": (1, 1)}),
    "weapon_2_2": ({"gold": 20}, {"低级支援道具": (1, 1)}),
    "restaurant_1_1": ({"gold": 50}, {"品质更好的随机食品": (1, 1)}),
    "restaurant_1_2": ({"gold": 20}, {"随机食品": (1, 1)}),
    "trade_1_1": ({"gold": 50}, {"较好的设施": (1, 1)}),
    "trade_1_2": ({"gold": 20}, {"普通设施": (1, 1)}),
    "gacha_1_1": ({"gold": 20}, {"gold": (1, 100)}),
    "gacha_1_2": ({}, {"gold": (55, 65)}),
    "forest_2_2": ({}, {"wood": (8, 13)}),
    "forest_2_4": ({}, {"wood": (8, 13)}),
    "forest_2_5": ({}, {"poultry": (6, 8)}),
    "forest_3_2": ({}, {"wood": (8, 13)}),
    "forest_3_4": ({"food_12": 1}, {"craft_11": (1, 1)}),
    "bug_1_2": ({}, {"craft_8": (1, 1)}),
    "pig_2_1": ({}, {"venison": (6, 8)}),
    _BEACON: ({"gold": 50}, {}),
    "scan_1_1": ({"gold": 20}, {}),
    "scan_1_2": ({}, {"stone": (4, 7), "iron": (0, 3)}),
    "wounded_1_1": ({}, {}),
    "wounded_1_2": ({}, {"poultry": (4, 5)}),
    "wounded_2_1": ({}, {}),
    "wounded_2_2": ({}, {"gold": (55, 65)}),
    "tribe_1_1": ({}, {}),
    "tribe_1_2": ({}, {}),
    "forest_1_2": ({}, {"wood": (8, 13)}),
    "forest_1_4": ({}, {"wood": (8, 13)}),
    "forest_1_5": ({}, {}),
    "bug_2_2": ({}, {}),
    "pig_1_2": ({}, {}),
    _WEATHER: ({"gold": 30}, {}),
    "pray_1_1": ({"food_2": 2}, {}),
    "pray_2_1": ({"wheat": 15}, {}),
}
_EFFECTS = {
    "scan_1_1": "event_effect_hiddenstone", "wounded_1_1": "event_effect_xbmgbird",
    "wounded_2_1": "event_effect_vegetation", "tribe_1_1": "event_effect_rushscale", "tribe_1_2": "event_effect_rushup",
    "pray_1_1": "event_effect_xbbird", "pray_2_1": "event_effect_xbtor",
}
_RAIDS = {"forest_1_5": "event_4", "bug_2_2": "event_1", "pig_1_2": "event_2"}
_EVENTS = tuple(dict.fromkeys("event_" + name.rsplit("_", 1)[0] for name in _RESULTS))
# 异兽之息 belongs to the hunting rifts. The table gives the drinks; the amount of 清纯涎液 has no source.
_RIFT_EVENT = "event_prey_1"
_RIFT_RESULTS = {"prey_1_1": ({}, {"stamina": (6, 6)}), "prey_1_2": ({}, {"drop": (1, 2)})}
# A choice leads to the scene of the same name, except for these.
_NEXT_SCENES = {
    "forest_1_2": "forest_1_3", "forest_1_3": "forest_1_2",
    "forest_2_2": "forest_2_3", "forest_2_3": "forest_2_2", "forest_2_leave_2": "forest_2_6",
    "forest_3_2": "forest_3_3", "forest_3_3": "forest_3_2", "bug_1_leave_2": "bug_1_3",
}


def _is_encounter(row):
    return (row.get("src") or {}).get("id") == _SOURCE


def add_rift_encounter(dungeon, detail):
    for node, info in dungeon["map"]["node"].items():
        if info["type"] == _ENCOUNTER:
            dungeon["event"]["node"][node] = [{
                "id": _RIFT_EVENT, "instId": 1, "scene": detail["eventData"][_RIFT_EVENT]["enterSceneId"],
                "state": 0, "badge": 0, "src": {"type": 2, "id": _SOURCE}, "day": 1,
            }]


def _hidden_blocks(map_data):
    zones = map_data["zone"]
    return [
        node for node in map_data["node"].copy()
        if map_data["node"][node]["state"] < 2 and map_data["node"][node]["type"] != _FORWARD_CAMP
        and zones[map_data["node"][node]["zone"]]["state"]
    ]


def _draw_events(theme, detail, nodes):
    owned = theme["bag"]["craft"].copy() if "craft" in theme["bag"] else []
    pool = [event for event in _EVENTS if f"sandbox_1_{_KEEPSAKES.get(event)}" not in owned]
    if not _hidden_blocks(theme["main"]["map"]):
        pool.remove("event_beacon_1")
    if not boars_can_come(theme["main"], detail):
        pool.remove("event_pig_1")
    drawn = {}
    for node in nodes:
        explored = theme["main"]["stage"]["node"][node]["state"] >= _EXPLORED
        clear = not can_improve_weather(theme["main"]["map"], node)
        options = [
            event for event in pool
            if (explored or event not in _PAID_EVENTS) and not (clear and event == "event_weather_1")
        ]
        weights = [1 if detail["eventData"][event]["iconId"] == "mystery" else 4 for event in options]
        drawn[node] = random.choices(options, weights)[0]
        pool.remove(drawn[node])
    return drawn


def refresh_encounters(theme, detail):
    """Give every encounter block a new event at the start of each six-day cycle."""
    main = theme["main"]
    day = main["game"]["day"]
    pins = main["event"]["node"]
    rows = pins.copy()
    # A new season may leave 天气许愿机 nothing to improve.
    rows = {
        node: [row for row in pinned if row["id"] != "event_weather_1" or row.get("state") or can_improve_weather(main["map"], node)]
        for node, pinned in rows.items()
    }
    due = [
        node for node, info in main["map"]["node"].copy().items() if info["type"] == _ENCOUNTER and not any(
            _is_encounter(row) and (row["day"] - 1) // _CYCLE == (day - 1) // _CYCLE for row in rows.get(node, ())
        )
    ]
    instance = max((row.get("instId", 0) for pinned in rows.values() for row in pinned), default=0)
    for number, (node, event) in enumerate(_draw_events(theme, detail, due).items(), 1):
        pins[node] = [row for row in rows.get(node, ()) if not _is_encounter(row)] + [{
            "id": event, "instId": instance + number, "scene": detail["eventData"][event]["enterSceneId"],
            "state": 0, "badge": 0, "src": {"type": 2, "id": _SOURCE}, "day": day,
        }]


def remove_encounters(main):
    pins = main["event"]["node"]
    for node, rows in pins.copy().items():
        if any(_is_encounter(row) for row in rows):
            pins[node] = [row for row in rows if not _is_encounter(row)]


def _pay_gains(world, gains):
    theme = world.theme
    items = []
    for name, (low, high) in gains.items():
        count = random.randint(low, high)
        item = random.choice(random_pool(world.detail, name)) if name in _RANDOM_REWARDS else f"sandbox_1_{name}"
        if not count:
            continue
        if item == "sandbox_1_gold":
            add_balance(theme["bank"]["coin"], item, count)
        elif item == "sandbox_1_stamina":
            theme["cook"]["drink"] += count
        elif item in world.detail["foodData"]:
            add_food(theme["cook"], item, count)
        elif item.startswith("sandbox_1_craft_"):
            add_keepsake(world, item)
        else:
            add_balance(material_destination(theme, item), item, count)
        items.append({"type": "SANDBOX_PERM", "id": item, "count": count})
    return items


def _store_effects(theme, detail, rows):
    theme["main"]["event"]["effect"] = rows
    refresh_event_runes(theme, detail)


def _add_effect(theme, detail, effect):
    rows = [row for row in theme["main"]["event"]["effect"].copy() if row["id"] != effect]
    instance = 1 + max((row["instId"] for row in rows), default=0)
    days = detail["eventEffectData"][effect]["duration"]
    _store_effects(theme, detail, [*rows, {"instId": instance, "id": effect, "day": days}])


def advance_event_effects(theme, detail):
    """Count down the days that are left of every effect."""
    rows = theme["main"].get("event", {}).get("effect")
    if rows:
        _store_effects(theme, detail, [{**row, "day": row["day"] - 1} for row in rows if row["day"] > 1])


def _refresh_pins(world):
    story = _active_story(world)
    if story:
        _refresh_story_pins(world, story)
    refresh_v2_missions(world.theme, world.extra, world.detail)


def _finish_encounter(world, node_id, event):
    _record_v2_craft_units(world, "encounters", 1)
    if world.detail["eventData"][event]["iconId"] == "mystery":
        record_v2_achievement(world, "achieve_1_8")
    if event == _RIFT_EVENT:
        from .opening_reclamation_v2_rift import explore_rift_block

        return explore_rift_block(world, node_id, _EXPLORED)
    main = world.theme["main"]
    for zone in reveal_v2_neighbors(main["map"], node_id):
        record_v2_zone_unlock(world, zone)
    stage = main["stage"]["node"][node_id]
    if stage["state"] < _EXPLORED:
        stage["state"] = _EXPLORED
        record_v2_decisions(world, 0)
        world.checkpoints["battle_days"][str(main["game"]["day"])]["firstNodes"].append(node_id)
    record_v2_blocks(world)


def choose_encounter(world, request, choice):
    """Answer a choice of an encounter block; None means the event belongs to something else."""
    if choice is None:
        return None
    node_id, event, choice_id = request.get("nodeId"), request.get("eventId"), request.get("choiceId")
    dungeon = world.theme["rift" if event == _RIFT_EVENT else "main"]
    pins = dungeon["event"]["node"]
    rows = pins[node_id].copy()
    row = next((row for row in rows if _is_encounter(row) and row["id"] == event and not row["state"]), None)
    if row is None:
        return None
    if choice["type"] == "LEAVE":
        return {"success": True, "items": [], "finish": True}
    game = dungeon["game"]
    if game["ap"] < choice["costAction"]:
        return economy_error("Not enough Reclamation Algorithm decisions")
    name = choice_id.removeprefix("choice_")
    costs, gains = {**_RESULTS, **_RIFT_RESULTS}.get(name, ({}, {}))
    if not pay_costs(world.theme, costs):
        return {"success": False, "items": [], "finish": False}
    if choice["costAction"]:
        game["ap"] -= choice["costAction"]
        if event != _RIFT_EVENT:
            record_v2_decisions(world, choice["costAction"])
    items = _pay_gains(world, gains)
    if name == _BEACON:
        map_data = world.theme["main"]["map"]
        hidden = _hidden_blocks(map_data)
        for node in random.sample(hidden, min(len(hidden), 2)):
            map_data["node"][node]["state"] = 2
    if name == _WEATHER:
        improve_weather(world.theme["main"]["map"], node_id)
    if name in _EFFECTS:
        _add_effect(world.theme, world.detail, _EFFECTS[name])
    if name in _RAIDS:
        spawn_event_raid(world.theme["main"], world.detail, _RAIDS[name])
    scene = "scene_" + _NEXT_SCENES.get(name, name)
    finish = scene not in world.detail["eventSceneData"]
    row.update({"state": 1} if finish else {"scene": scene})
    pins[node_id] = rows
    if finish:
        _finish_encounter(world, node_id, event)
    if event != _RIFT_EVENT and (finish or name == _BEACON):
        _refresh_pins(world)
    return {"success": True, "items": items, "finish": finish}
