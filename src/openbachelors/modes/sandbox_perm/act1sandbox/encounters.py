"""act1sandbox 沙中之火: events and dispatches; visitors.py holds the talks and the black market."""
from ....util import run_random as random
from ....const.filepath import CHARACTER_TABLE, SANDBOX_PERM_TABLE
from ....util.const_json_loader import const_json_loader
from ...run_economy import economy
from . import map as world_map, medals, stamina, visitors, weather
from .goods import PREFIX, gain, kind_of, owned
from .parts import Part
from .table import rules, topic_data
from .world import error, told


ENCOUNTER, EXPEDITION = 9, 10
_POOLED = {"dish", "dish_good", "tactical", "tactical_good", "building", "building_good", "ingredient"}
SOURCE = "opening-encounter"
_WATCHTOWER = PREFIX + "building_6"
_COMPASS, _COMPASS_DAYS = PREFIX + "craft_4", 12

# What the text of a choice says, by choice id without "choice_"; a pair is a range.
# cost: refused without it ("all" takes all of it); lose: taken as far as there is; other keys are gains.
CHOICES = {
    "wood_1": {"wood": (18, 23)}, "stone_1": {"stone": (11, 13)}, "iron_1": {"iron": (3, 4)},
    "water_1": {"water": (8, 10)}, "crab_1": {"crab": (5, 8)}, "venison_1": {"venison": (3, 4)},
    "beef_1": {"beef": (2, 3)}, "wheat_1": {"wheat": (5, 8)}, "gold_1": {"gold": (5, 15)},
    "business1_1": {"cost": {"wood": 10}, "gold": (18, 22)}, "business1_2": {"cost": {"stone": 8}, "gold": (30, 34)},
    "business1_3": {"gold": (9, 11)}, "business2_1": {"cost": {"venison": 5}, "gold": (23, 27)},
    "business2_2": {"cost": {"beef": 4}, "gold": (28, 32)}, "business2_3": {"crab": 6},
    "prop1_1": {"cost": {"gold": 5}, "tactical_good": 1}, "prop1_2": {"tactical": 1},
    "prop2_1": {"cost": {"gold": 50}, "building_good": 1}, "prop2_2": {"cost": {"gold": 20}, "building": 1},
    "prop2_3": {"iron": 3},
    "cowboy1_1": {"cost": {"wheat": 10}, "beef": 4}, "cowboy1_2": {"cost": {"gold": 20}, "beef": 4},
    "cowboy2_1": {"cost": {"wheat": 10}, "beef": 8}, "cowboy2_2": {"cost": {"gold": 20}, "beef": 8},
    "cowboy2_3": {"beef": 4},
    "scout_1": {"cost": {"building_6": 1}, "around": 2}, "scout_2": {"building_6": 1},
    "hungryman_1": {"cost": {"dish": 1}, "look": 1}, "hungryman_2": {"gold": 20},
    "who2_2": {"cost": {"gold": 2}, "tactical": 1}, "who2_3": {"cost": {"gold": 1}, "dish": 1},
    "who2_4": {"cost": {"gold": 6}, "building": 1}, "who2_5": {"cost": {"gold": 2}, "tactical": 1},
    "who2_6": {"cost": {"gold": 1}, "dish": 1}, "who2_7": {"cost": {"gold": 6}, "building": 1},
    "who3_2": {"craft_2": 1},
    "who4_2": {"lose": {"wheat": 8}}, "who4_4": {"lose": {"venison": 3}}, "who4_6": {"lose": {"crab": 6}},
    "chef_2": {"dish_good": 3},
    "woodtrade_2": {"cost": {"wood": "all"}, "gold": 60}, "woodtrade_3": {"cost": {"gold": 30}, "wood": 20},
    "gate1_1": {"cost": {"gold": 10}}, "gate2_1": {"cost": {"gold": 100}}, "gate3_1": {"cost": {"gold": 1000}},
    "shower_1": {"cost": {"water": 20}}, "shower_2": {"cost": {"water": 5}}, "shower_3": {"cost": {"gold": 80}},
    "shower_4": {"craft_3": 1}, "shower_5": {"ingredient": 10},
    "weathergod_1": {"dish": 2}, "weathergod_2": {"cost": {"dish": 2}},
    "fat_2": {"dish": 1}, "fat_3": {"cost": {"drink": 30}, "gold": 15},
    "fat_5": {"cost": {"drink": 100}, "gold": 80}, "fat_6": {"cost": {"drink": 30}, "gold": 25},
    "randomeat1_1": {"rest": (5, 2)},
    "direction_1": {"look": 1}, "direction_2": {"cost": {"gold": 10}, "look": 2},
    "fortune_1": {"cost": {"gold": 50}}, "fortune_3": {"look_far": 1}, "fortune_4": {"craft_2": 1},
    "fortune_5": {"wood": 2, "stone": 1, "gold": 10},
    "maction_2": {"rest": (2, 3)},
    "main10a_1": {"craft_7": 1}, "main14b_1": {"craft_10": 1},
}
# What the text of a scene says happens on reaching it.
SCENES = {
    "who1_1": {"lose_percent": {"gold": 5}, "enemies": "event_who1"}, "gate1_1": {"enemies": "event_gate"},
    "gate2_1": {"enemies": "event_gate"}, "gate3_1": {"enemies": "event_gate"}, "rob_1": {"enemies": "event_rob"},
    "who5_1": {"enemies": "event_who5"},
    "weathergod_1": {"weather": 1}, "weathergod_2": {"weather": -1},
    "randomeat2_1": {"rest": (4, 2)}, "randomeat2_2": {"dish": 1},
}
# The scenes a choice may lead to; any other choice ends the event.
NEXT = {
    "who1_1": ("who1_1",), "who2_1": ("who2_1",), "who2_2": ("who2_2",), "who2_3": ("who2_2",),
    "who2_4": ("who2_2",), "who3_1": ("who3_1",), "who4_1": ("who4_1",), "who4_3": ("who4_2",),
    "who4_5": ("who4_3",), "who4_7": ("who4_4",), "chef_1": ("chef_1",), "woodtrade_1": ("woodtrade_1",),
    "gate1_2": ("gate1_1",), "gate2_2": ("gate2_1",), "gate3_2": ("gate3_1",), "shower_1": ("shower_1",),
    "shower_2": ("shower_2",), "shower_3": ("shower_2",), "weathergod_1": ("weathergod_1", "weathergod_2"),
    "fat_1": ("fat_1",), "fat_3": ("fat_2",), "randomeat1_1": ("randomeat1_1",), "rob_1": ("rob_1",),
    "fortune_1": ("fortune_1", "fortune_2"), "fortune_2": ("fortune_3",), "who5_1": ("who5_1",),
    "randomeat2_1": ("randomeat2_1",), "randomeat2_2": ("randomeat2_2",),
}
# Dispatches: what comes back after the days of the expedition row, by choice.
YIELDS = {
    "mwood_1": {"wood": (30, 40)}, "mwood_2": {"wood": (20, 40)},
    "mstone_1": {"stone": (15, 20)}, "mstone_2": {"stone": (10, 20)},
    "miron_1": {"iron": (8, 12)}, "miron_2": {"iron": (4, 12)},
    "mfoodmat1_1": {"venison": (6, 8)}, "mfoodmat1_2": {"crab": (6, 12)},
    "mfoodmat2_1": {"beef": (4, 7)}, "mfoodmat2_2": {"wheat": (6, 12)},
    "mwater_1": {"water": (10, 15), "look": 1}, "mwater_2": {"water": (5, 10)},
    "mspecial_1": {"look_far": 2}, "mspecial_2": {"look": 2},
    "mmedic_1": {"dish_good": 3}, "mmedic_2": {"dish": 3},
    "mpower_1": {"rest": (6, 1)}, "mpower_2": {"rest": (3, 1)},
    "maction_1": {"craft_4": 1},
}
# Events that need something to have happened in the run, or end with a keepsake that would be a second one.
_GATES = {"event_gate1": 0, "event_gate2": 1, "event_gate3": 2}
_KEEPSAKES = {"event_who3": "craft_2", "event_shower": "craft_3", "event_maction": "craft_4"}


def _state(world):
    return world.run["encounters"]


def _amount(value):
    return random.randint(*value) if isinstance(value, (tuple, list)) else value


def _pool(world, key):
    """Items behind the words of a text: dishes, tools, buildings by rarity, ingredients."""
    items = const_json_loader[SANDBOX_PERM_TABLE]["itemData"]
    if key == "ingredient":
        return [PREFIX + name for name in ("crab", "wheat", "venison", "beef")]
    kind = {"dish": "FOOD", "tactical": "TACTICAL", "building": "BUILDING"}[key.removesuffix("_good")]
    low, high = economy("event.rarities")["good" if key.endswith("_good") else "common"]
    return [
        item for item, row in items
        if item.startswith(PREFIX) and row["itemType"] == kind and low <= row["itemRarity"] <= high
    ]


def _dishes(world):
    return sum(row["count"] for _, row in world.theme["cook"]["food"])


def _can_pay(world, costs):
    for name, count in costs.items():
        if name == "dish":
            have = _dishes(world)
        elif name == "drink":
            have = world.theme["cook"]["drink"]
        else:
            have = owned(world, PREFIX + name)
        if have < (1 if count == "all" else count):
            return False
    return True


def _take(world, name, count):
    if name == "drink":
        world.theme["cook"]["drink"] -= count
        world.run["poured"] = world.run.get("poured", 0) + count
    elif name == "dish":
        food = world.theme["cook"]["food"]
        for _ in range(min(count, _dishes(world))):
            stacks = [key for key, row in food if row["count"]]
            food[random.choice(stacks)]["count"] -= 1
    else:
        item = PREFIX + name
        have = owned(world, item)
        taken = have if count == "all" else min(count, have)
        if not taken:
            return
        theme = world.theme
        store = {
            "COIN": theme["bank"]["coin"], "BUILDING": theme["build"]["building"],
            "TACTICAL": theme["build"]["tactical"],
        }.get(kind_of(item), theme["bag"]["material"])
        store[item] -= taken


def _rest(world, people, points):
    chars = [int(key) for key, _ in world.player_data["troop"]["chars"]]
    tired = [
        key for key in chars
        if stamina.left(world, key) < stamina.limit(world.player_data["troop"]["chars"][str(key)])
    ]
    for inst_id in random.sample(tired, min(people, len(tired))):
        stamina.restore(world, inst_id, points)


def apply(world, row, node_id):
    """Carry out the costs and effects of a row and return the reply rows of its gains."""
    items = []
    for name, value in row.items():
        if name in ("cost", "lose"):
            for item, count in value.items():
                _take(world, item, count)
        elif name == "lose_percent":
            for item, percent in value.items():
                _take(world, item, owned(world, PREFIX + item) * percent // 100)
        elif name == "rest":
            _rest(world, *value)
        elif name == "enemies":
            _state(world)["raids"].append({"node": node_id, "kind": "ambush", "group": value})
        elif name == "weather":
            weather.shift_weather(world, node_id, value)
        elif name in ("look", "look_far"):
            world_map.scout(world, value, valuable=name == "look_far")
        elif name == "around":
            world_map.unveil(world, world_map.around(world, node_id, value))
        elif name in _POOLED:
            pool = _pool(world, name)
            for _ in range(value):
                items += gain(world, {random.choice(pool): 1})
        else:
            items += gain(world, {PREFIX + name: _amount(value)})
    stamina.show(world)
    return [{"type": "SANDBOX_PERM", **row} for row in items]


def _pins(world):
    return world.main["event"]["node"]


def add_pin(world, node_id, event_id, source=SOURCE):
    state = _state(world)
    state["inst"] += 1
    pins = _pins(world)
    rows = pins[node_id].copy() if node_id in pins else []
    pins[node_id] = [*rows, {
        "id": event_id, "instId": state["inst"], "scene": world.detail["eventData"][event_id]["enterSceneId"],
        "state": 0, "badge": 0, "src": {"type": 2, "id": source}, "day": world.day,
    }]


def _offered(world, event_id):
    state = _state(world)
    if event_id not in topic_data()["official"]["detail"]["eventData"]:
        return False
    if event_id in state["seen"] or world.detail["eventData"][event_id]["enterSceneId"] in rules()["thumbtacks"].copy():
        return False
    if event_id in _GATES and state["gate"] != _GATES[event_id]:
        return False
    if event_id == "event_cowboy2" and not state["cowboy"]:
        return False
    keepsake = _KEEPSAKES.get(event_id)
    return not keepsake or PREFIX + keepsake not in world.theme["bag"]["craft"].copy()


def _fill_blocks(world):
    """Give every event and dispatch block that was never used its offer."""
    state, pins = _state(world), _pins(world)
    for node_id, info in world.main["map"]["node"]:
        if info["type"] not in (ENCOUNTER, EXPEDITION) or node_id in state["used"]:
            continue
        if node_id in pins and any(row["src"]["id"] == SOURCE for _, row in pins[node_id]):
            continue
        mission = info["type"] == EXPEDITION
        offers = [
            key for key, row in world.detail["eventData"]
            if (row["type"] == "MISSION") == mission and _offered(world, key)
        ]
        if offers:
            event_id = random.choice(offers)
            state["seen"].append(event_id)
            add_pin(world, node_id, event_id)


def _find(world, request):
    """The pin and choice row a request names, or None."""
    node_id, event_id, choice_id = request.get("nodeId"), request.get("eventId"), request.get("choiceId")
    pins = _pins(world)
    if node_id not in pins:
        return None
    rows = pins[node_id].copy()
    scenes, choices = world.detail["eventSceneData"], world.detail["eventChoiceData"]
    for row in rows:
        if row["id"] == event_id and choice_id in scenes[row["scene"]]["choiceIds"].copy():
            return rows, row, choices[choice_id], choice_id.removeprefix("choice_")


def _close(world, node_id, rows, row):
    pins = _pins(world)
    pins[node_id] = [other for other in rows if other is not row]
    if row["src"]["id"] == SOURCE:
        _state(world)["used"].append(node_id)
        world_map.reveal(world, node_id)
    else:
        visitors.event_done(world, row["id"])


def choose(world, request):
    if refused := world.refused():
        return refused
    state = _state(world)
    key = [request.get("nodeId"), request.get("eventId"), request.get("choiceId"), world.day]
    found = _find(world, request)
    if not found:
        return dict(state["last"][1]) if state["last"] and state["last"][0] == key else error("Unknown event choice")
    from . import preparation

    rows, row, choice, name = found
    if row["src"]["id"] == preparation.SOURCE:
        reply = preparation.choose(world, rows, row, name)
        state["last"] = [key, reply]
        return dict(reply)
    node_id = request["nodeId"]
    if choice["type"] == "LEAVE":
        return {"success": True, "items": [], "finish": True}
    if choice["type"] == "MISSION":
        return error("A dispatch needs operators")
    results = CHOICES.get(name, {})
    game = world.main["game"]
    if game["ap"] < choice["costAction"]:
        return error("No decision is left today")
    if not _can_pay(world, results.get("cost", {})):
        return {"success": False, "items": [], "finish": False}
    game["ap"] -= choice["costAction"]
    items = apply(world, results, node_id)
    if name in ("gate1_1", "gate2_1", "gate3_1"):
        state["gate"] += 1
    if name in ("cowboy1_1", "cowboy1_2"):
        state["cowboy"] = True
    if name == "randomeat1_1":
        state["seeker"] = True
    finish = name not in NEXT
    if finish:
        _close(world, node_id, rows, row)
    else:
        scene = random.choice(NEXT[name])
        row["scene"] = "scene_" + scene
        _pins(world)[node_id] = rows
        items += apply(world, SCENES.get(scene, {}), node_id)
    reply = {"success": True, "items": items, "finish": finish}
    state["last"] = [key, reply]
    return dict(reply)


def _busy(world):
    return [char for row in world.theme["mission"]["squad"].copy() for char in row["charList"]]


def start_mission(world, request):
    if refused := world.refused():
        return refused
    node_id, chars = request.get("nodeId"), request.get("charList")
    squads = world.theme["mission"]["squad"].copy()
    if any(row["nodeId"] == node_id and row["charList"] == chars for row in squads):
        return {"finish": True}
    found = _find(world, request)
    if not found or found[2]["type"] != "MISSION":
        return error("Unknown dispatch")
    rows, row, choice, name = found
    info = world.detail["expeditionData"][choice["expeditionId"]]
    roster = world.player_data["troop"]["chars"]
    professions, busy = set(info["professions"].copy()), _busy(world)
    if len(set(chars)) != len(chars) or len(chars) != info["charCnt"] or any(
        str(char) not in roster or char in busy
        or const_json_loader[CHARACTER_TABLE][roster[str(char)]["charId"]]["profession"] not in professions
        for char in chars
    ):
        return error("These operators cannot go")
    # The button shows the decision of the dispatch; that of the choice is 0.
    game = world.main["game"]
    if game["ap"] < info["costAction"]:
        return error("No decision is left today")
    cost = economy("event.dispatch_stamina").get(name, 1)
    # Even the first meal cannot fill an operator above their limit.
    if not world.run["fed"] and any(stamina.limit(roster[str(char)]) < cost for char in chars):
        return told("干员体力不足，未能出发。")
    drinks = stamina.drinks_available(world)
    tired = [char for char in chars if stamina.left(world, char) < cost]
    if world.run["fed"] and tired and (
        any(stamina.left(world, char) + 1 < cost for char in tired)
        or len(tired) > drinks or set(tired) & set(world.run["drunk"])
    ):
        return told("干员体力不足，未能出发。")
    if len(stamina.spend(world, chars, cost)) < len(chars):
        return told("干员体力不足，未能出发。")
    game["ap"] -= info["costAction"]
    world.theme["mission"] = {"squad": [*squads, {
        "expeditionId": choice["expeditionId"], "nodeId": node_id, "eventId": row["id"], "charList": chars,
        "endDay": world.day + info["duration"], "day": info["duration"],
    }]}
    _state(world)["jobs"][node_id] = name
    _close(world, node_id, rows, row)
    return {"finish": True}


def _return_missions(world):
    squads, state = world.theme["mission"]["squad"].copy(), _state(world)
    home = [row for row in squads if row["endDay"] <= world.day]
    left = [{**row, "day": row["endDay"] - world.day} for row in squads if row["endDay"] > world.day]
    world.theme["mission"] = {"squad": left}
    if not home:
        return
    rewards = []
    for row in home:
        rewards += apply(world, YIELDS[state["jobs"].pop(row["nodeId"])], row["nodeId"])
    world.main["report"]["daily"]["mission"] = {
        "squad": [row["charList"] for row in home],
        "reward": [{"itemId": row["id"], "count": row["count"]} for row in rewards],
    }


def _created(world):
    world.run["encounters"] = {
        "inst": 0, "seen": [], "used": [], "jobs": {}, "raids": [], "gate": 0, "cowboy": False, "seeker": False,
        "last": None,
    }
    visitors.created(world)
    _fill_blocks(world)


def _day_started(world):
    _return_missions(world)
    game = world.main["game"]
    if world.day < _COMPASS_DAYS and _COMPASS in world.theme["bag"]["craft"].copy():
        game["ap"] = game["maxAp"] = game["ap"] + 1
    _fill_blocks(world)
    visitors.day_started(world)


ENTRY = Part(
    id="encounters", created=_created, day_started=_day_started, battle_finished=visitors.battle_finished,
    ended=lambda world, result, points: medals.run_ended(world, result),
    actions={"eventChoice": choose, "startMission": start_mission},
)
