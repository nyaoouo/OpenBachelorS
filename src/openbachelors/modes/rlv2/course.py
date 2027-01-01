"""The course of a run which 查看数据回溯 of the ending page plays, floor by floor and node by node.

Form: `RoguelikeScrollReportEndingFrameViewModel` of the client. A null list row, a null id or an enum name
the client does not know leaves a black page, so every id is looked up in the tables first.
"""
from dataclasses import dataclass, field

from . import theme_of


# Run progress: the relics a run starts with, the squad among them.
START_RELICS = "startRelics"
START_GROUP = "startRecruitGroup"
# Torappu.RoguelikeEventType: name -> the number the map stores
NODE_TYPES = {name: 1 << bit for bit, name in enumerate((
    "BATTLE_NORMAL", "BATTLE_ELITE", "BATTLE_BOSS", "SHOP", "REST", "INCIDENT", "TREASURE", "ENTERTAINMENT",
    "UNKNOWN", "WISH", "SACRIFICE", "EXPEDITION", "BATTLE_SHOP", "PORTAL", "MISSION", "STORY", "STORY_HIDDEN",
    "ALCHEMY", "DUEL", "STASHED_RECRUIT", "SPECIAL_ZONE", "SCRAP_SHOP", "DOOR", "FINAL", "EVACUATE", "EMPLOY",
    "LIGHT", "BATTLE_SAVAGE", "EMPTY",
))}
NODE_NAMES = {number: name for name, number in NODE_TYPES.items()}
SHOP_TYPES = ("SHOP", "BATTLE_SHOP", "SCRAP_SHOP")
# BattleNode.state of the client
LOST, WON = 2, 3
# facts of the way into a floor which its first node shows
ARRIVAL_GAINS = ("item_gain", "recruit")


@dataclass(frozen=True)
class CourseRun:
    """What the parts of a course are built from: the theme's table, the run and its record."""

    theme_id: str
    detail: object
    current: dict
    progress: dict

    def item(self, item_id):
        """The table row of an item, None for an id the client has no name for."""
        return self.detail["items"][item_id] if item_id in self.detail["items"] else None

    def char_id(self, inst_id):
        chars = self.current["troop"]["chars"]
        return chars[inst_id]["charId"] if inst_id in chars else None


@dataclass
class Stop:
    """A node the run came to, with the facts from there to the next one."""

    entered: dict
    facts: list = field(default_factory=list)


@dataclass
class Floor:
    """A stay in one zone: the facts of the way in and the nodes."""

    index: int
    arrival: list = field(default_factory=list)
    stops: list = field(default_factory=list)
    variation: list | None = None


def record_start(progress, relic_ids):
    """The setup is over: the relics the run starts with."""
    progress[START_RELICS] = relic_ids


def record_deposit(progress):
    """An ingot was put into the bank; deposits in a row share one fact."""
    facts = progress.setdefault("facts", [])
    if facts and facts[-1]["kind"] == "bank_put":
        facts[-1]["count"] += 1
    else:
        facts.append({"id": len(facts) + 1, "kind": "bank_put", "count": 1})


def zone_values(theme_id, current):
    """What the theme's course shows of the state at the end of a floor."""
    left = theme_of(theme_id).course.zone_values
    return {} if left is None else left(current.copy())


def _way_back(floors, fact):
    """How a node of an earlier floor was entered when this fact happened there again, else None."""
    if fact["kind"] == "node_complete" or fact.get("zoneIndex", floors[-1].index) == floors[-1].index:
        return None
    return next((
        stop.entered for floor in floors if floor.index == fact["zoneIndex"]
        for stop in floor.stops if stop.entered["nodeId"] == fact.get("nodeId")
    ), None)


def walk(facts, current):
    """(facts before the first floor, floors) in the order of the run."""
    start, floors, arrival, floor, entered = [], [], [], None, False
    for fact in facts:
        kind = fact["kind"]
        if kind in ("floor_enter", "floor_return"):
            if kind == "floor_return" and floor is not None:
                floor.variation = fact["variation"]
            floor, entered, arrival = None, True, []
        elif kind == "node_enter":
            index = fact.get("zoneIndex", 999 + fact["floor"])
            if floor is None or floor.index != index:
                floor, arrival = Floor(index, arrival), []
                floors.append(floor)
            floor.stops.append(Stop(fact))
        elif floor is not None:
            # A way back from a side floor to its node is no move of its own.
            if (back := _way_back(floors, fact)) is not None:
                floor = Floor(fact["zoneIndex"], stops=[Stop(back)])
                floors.append(floor)
            floor.stops[-1].facts.append(fact)
        else:
            (arrival if entered else start).append(fact)
    if floor is None and entered:
        floors.append(Floor(current["player"]["cursor"]["zone"], arrival))
    return start, floors


def recruits(facts):
    rows = []
    for fact in facts:
        if fact["kind"] != "recruit" or fact["isUpgrade"]:
            continue
        kind = fact.get("charType") or ("FREE" if fact.get("isTemporary") else "NORMAL")
        rows.append({"charId": fact["charId"], "type": kind, "cost": fact["hopeCost"]})
    return rows


def upgrades(facts):
    return [
        {"charId": fact["charId"], "cost": fact["hopeCost"]}
        for fact in facts if fact["kind"] == "recruit" and fact["isUpgrade"]
    ]


def gains(run, facts):
    """The items gained at a node besides what was bought there."""
    bought = [fact["itemId"] for fact in facts if fact["kind"] == "shop_purchase"]
    rows = []
    for fact in facts:
        if fact["kind"] != "item_gain" or fact["count"] <= 0 or (row := run.item(fact["itemId"])) is None:
            continue
        if fact["itemId"] in bought:
            bought.remove(fact["itemId"])
            continue
        rows.append({"id": fact["itemId"], "type": row["type"], "count": fact["count"]})
    return rows


def shop(run, facts):
    const = run.detail["gameConst"]
    buys = [
        {
            "id": fact["itemId"], "cost": fact.get("goldCost", fact.get("hpCost", 0)),
            "priceId": const["goldItemId" if "goldCost" in fact else "hpItemId"],
        }
        for fact in facts if fact["kind"] == "shop_purchase" and run.item(fact["itemId"]) is not None
    ]
    deposits = sum(fact["count"] for fact in facts if fact["kind"] == "bank_put")
    return {"bankPut": deposits, "bankWithDraw": 0, "buys": buys, "recycle": []}


def scenes(run, facts):
    detail = run.detail
    return [
        {"id": fact["sceneId"], "choice": fact["choiceId"]} for fact in facts
        if fact["kind"] == "choice_resolve"
        and fact["sceneId"] in detail["choiceScenes"] and fact["choiceId"] in detail["choices"]
    ]


def battle(fact, node_type):
    perfect = fact["won"] and (fact.get("perfect") is True or node_type == "DUEL")
    return {
        "stage": fact["stageId"], "state": WON if fact["won"] else LOST, "prefect": int(perfect),
        "oldCapsule": "", "newCapsule": "",
    }


def expedition(run, facts, kind):
    return [
        {"charId": char_id, "type": "EXPED"} for fact in facts
        if fact["kind"] == kind and (char_id := run.char_id(fact["charInstId"])) is not None
    ]


def node_type(run, zone, entered):
    name = entered["nodeType"]
    if name == "SHOP":
        return NODE_NAMES[theme_of(run.theme_id).node_types["SHOP"]]
    if name not in NODE_TYPES or name == "UNKNOWN":
        nodes = zone["nodes"] if zone is not None else {}
        number = nodes[entered["nodeId"]]["type"] if entered["nodeId"] in nodes else None
        return NODE_NAMES.get(number, "UNKNOWN")
    return name


def step(run, zone, entered, facts, name):
    """One row of a floor."""
    fought = next((fact for fact in facts if fact["kind"] == "battle_finish"), None)
    given = next((
        fact for fact in facts if fact["kind"] == "sacrifice" and run.item(fact["itemId"]) is not None
    ), None)
    nodes = zone["nodes"] if zone is not None else {}
    index = entered["nodeId"]
    chosen = scenes(run, facts)
    return {
        "index": index,
        "position": nodes[index]["pos"].copy() if index in nodes else {"x": 0, "y": 0},
        "type": name, "pass": fought is None or fought["won"],
        "recruits": recruits(facts), "upgrades": upgrades(facts),
        "stashRecruits": [
            fact["stashId"] for fact in facts
            if fact["kind"] == "stash_recruit" and run.item(fact["stashId"]) is not None
        ],
        "got": gains(run, facts),
        "shop": shop(run, facts) if name in SHOP_TYPES else None,
        "battle": battle(fought, name) if fought is not None and fought["stageId"] in run.detail["stages"] else None,
        "scenes": {"list": chosen} if chosen else None,
        "exchange": None if given is None else {
            "id": given["itemId"], "type": run.item(given["itemId"])["type"],
        },
        "module": {}, "expedition": expedition(run, facts, "expedition_depart"), "employ": [],
    }


def split_battles(facts):
    """The facts of a node, cut before every further battle fought there: a row shows only one."""
    parts = [[]]
    for fact in facts:
        if fact["kind"] == "battle_finish" and any(row["kind"] == "battle_finish" for row in parts[-1]):
            parts.append([])
        parts[-1].append(fact)
    return parts


def steps(run, floor, zone):
    rows, parts = [], theme_of(run.theme_id).course
    gained = [fact for fact in floor.arrival if fact["kind"] in ARRIVAL_GAINS + parts.arrival]
    for stop in floor.stops:
        facts, gained = gained + stop.facts, []
        name = node_type(run, zone, stop.entered)
        if name == "EMPTY" and not any(fact["kind"] != "node_complete" for fact in facts):
            continue
        for number, part in enumerate(split_battles(facts)):
            row = step(run, zone, stop.entered, part, name)
            if number and not any(fact["kind"] in ("shop_purchase", "bank_put") for fact in part):
                row["shop"] = None
            if parts.node is not None:
                parts.node(run, row, part)
            rows.append(row)
    return rows


def zone_row(run, floor, *, passed):
    zones = run.current["map"]["zones"]
    zone = zones[str(floor.index)] if str(floor.index) in zones else None
    zone_id = zone["id"] if zone is not None else f"zone_{floor.index - 999}"
    if zone_id not in run.detail["zones"]:
        return None
    facts = [*floor.arrival, *(fact for stop in floor.stops for fact in stop.facts)]
    variation = floor.variation
    if variation is None:
        variation = zone["variation"].copy() if zone is not None and "variation" in zone else []
    row = {
        "index": floor.index, "type": "NORMAL", "zoneId": zone_id,
        "variation": variation,
        "pass": passed, "steps": steps(run, floor, zone),
        "expeditionReturn": {"chars": expedition(run, facts, "expedition_return")}, "module": {},
    }
    if (add := theme_of(run.theme_id).course.zone) is not None:
        add(run, row, floor, facts)
    return row


def settlement_page(theme_id, detail, current, progress, brief, troop):
    """The content of `detailStr`; a run from before a record existed shows what its facts hold."""
    # A plain copy: every part read from the saved run itself would join the reply.
    current, success = current.copy(), bool(brief["success"])
    run = CourseRun(theme_id, detail, current, progress)
    start, floors = walk(progress.get("facts", ()), current)
    last = len(floors) - 1
    rows = [zone_row(run, floor, passed=success or number < last) for number, floor in enumerate(floors)]
    page = {
        "brief": brief, "troopChars": troop, "zones": [row for row in rows if row is not None],
        "initial": {
            "mode": brief["mode"], "band": brief["band"], "relics": progress.get(START_RELICS, []), "support": "",
            "supportMulti": [], "recruitSet": progress.get(START_GROUP, ""), "recruits": recruits(start),
            "upgrades": upgrades(start),
        },
    }
    if (own_page := theme_of(theme_id).course.page) is not None:
        own_page(page, current, progress)
    return page
