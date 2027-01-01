from ....util import run_random as random
from ....const.filepath import SANDBOX_PERM_TABLE
from ....util.const_json_loader import const_json_loader
from ...run_economy import economy
from .economy import (
    add_balance, add_food, add_keepsake, can_afford, debit, material_destination, take_dishes,
)
from .story import STORY_KEY
from .story_progress import sync_reclamation_pins


VISITS = "opening_reclamation_v2_visits"
_REAR_NODE = "n918E"
_SOURCE = "opening-visitor"
_EUNECTES, _EUNECTES_TRAP = "npc_market_zumama", "trap_466_tzumama"
_LIAISON, _FREE_DRAW, _LOTTERY = (f"npc_market_trademan{number}" for number in (1, 2, 3))
_PRIEST_GIFT, _PRIEST = "npc_market_tpriest1", "npc_market_tpriest2"
_PEPE = "npc_market_tegmaus"
_GIFT = {"sandbox_1_mushroom": 1}
_FAVOR, _FULL_FAVOR = 10, 50
_AXE, _GOLD_SEEKER = "sandbox_1_craft_14", "sandbox_1_craft_7"
_COIN = "sandbox_1_dimensioncoin"
_FAILED_DISH, _CANDY = "sandbox_1_food_0", "sandbox_1_food_44"
_OASIS = "z_1_3"
# The operator of Rhodes Island returns when the base has grown to these levels.
_MEDICS = {
    "npc_guide_trmedic1": (2, {"sandbox_1_stone": 5}),
    "npc_guide_trmedic2": (4, {"sandbox_1_tactical_20": 3}),
    "npc_guide_trmedic3": (6, {"sandbox_1_food_42": 1}),
}
# The two visits that the client tracks as quests.
_QUESTS = {_PRIEST_GIFT: "bonus_cook_2", _FREE_DRAW: "gacha_line_1"}
_PRIEST_DISHES = 2
_DRAWS = 10
_RARE_MATERIALS = [f"sandbox_1_{name}" for name in ("iron", "diamond", "supermeat", "ttlmeat", "condiment")]
_DECORATIONS = [f"sandbox_1_building_{number}" for number in (28, 29, 30)]


def _owned(theme, item):
    return "craft" in theme["bag"] and item in theme["bag"]["craft"].copy()


def _draw_prizes(detail, count):
    items = const_json_loader[SANDBOX_PERM_TABLE]["itemData"]
    rarities, common = economy("lottery.food_rarities"), economy("lottery.common_prizes")
    foods = [key for key, row in detail["foodData"] if row["recipes"] and items[key]["itemRarity"] in rarities]
    prizes = []
    for _ in range(count):
        if random.random() * 100 < economy("lottery.rare_percent"):
            item = random.choice(random.choice((_RARE_MATERIALS, foods, _DECORATIONS)))
        else:
            item = random.choice(list(common))
        prizes.append({"id": item, "count": common.get(item, 1)})
    return prizes


def _arrivals(theme, extra, detail):
    """List the visitors of a new day with what their dialog brings along."""
    story, visits = extra.get(STORY_KEY) or {}, extra.get(VISITS) or {}
    step = story.get("step")
    if step == "intro":
        return
    yield _EUNECTES, {}
    if theme["main"]["map"]["zone"][_OASIS]["state"]:
        if visits.get("lottery"):
            yield _LOTTERY, {"gacha": _draw_prizes(detail, _DRAWS)}
        else:
            yield _FREE_DRAW, {"gacha": _draw_prizes(detail, 1)}
    elif step not in (None, "act1_liaison") and not _owned(theme, _GOLD_SEEKER):
        yield _LIAISON, {}
    for npc, (level, _) in _MEDICS.items():
        if npc not in visits.get("medics", ()):
            if theme["base"]["baseLv"] >= level:
                yield npc, {}
            break
    if step == "finished" and random.random() * 100 < economy("visitor.drop_in_percent"):
        yield _PEPE, {}
    if story.get("cook") == "finished":
        failed = sum(row["count"] for row in theme["cook"]["food"].copy().values() if row["id"] == _FAILED_DISH)
        if not visits.get("candy"):
            if failed:
                yield _PRIEST_GIFT, {}
        elif failed >= _PRIEST_DISHES and random.random() * 100 < economy("visitor.drop_in_percent"):
            yield _PRIEST, {}


def _visitors(npcs):
    rows = npcs[_REAR_NODE].copy() if _REAR_NODE in npcs else []
    return {row["id"]: row for row in rows if (row.get("src") or {}).get("id") in (_SOURCE, *_QUESTS.values())}


def _place(theme, rows):
    main, quest = theme["main"], theme["quest"]
    for source in (_SOURCE, *_QUESTS.values()):
        sync_reclamation_pins(main["npc"]["node"], (
            (_REAR_NODE, row) for row in rows if row["src"]["id"] == source
        ), main["game"]["day"], source=source)
    tracked = [_QUESTS[row["id"]] for row in rows if row["id"] in _QUESTS]
    pending = quest["pending"].copy()
    current = [row for row in pending if row["id"] not in _QUESTS.values() or row["id"] in tracked]
    listed = {row["id"] for row in current}
    current += [{"id": key, "state": False, "progress": []} for key in tracked if key not in listed]
    if current != pending:
        quest["pending"] = current


def refresh_visitors(theme, extra, detail, *, new_day=True):
    """Show the visitors of the camp's rear; new ones arrive overnight."""
    npcs = theme["main"]["npc"]["node"]
    present = _visitors(npcs)
    pins = npcs[_REAR_NODE].copy() if _REAR_NODE in npcs else []
    traps = {detail["npcData"][row["id"]]["trapId"] for row in pins if row["id"] not in present}
    if new_day:
        if "sideline_xbele" in theme["quest"]["complete"]:
            visits = extra.setdefault(VISITS, {})
            visits["passenger"] = (
                "passenger" not in visits or random.random() * 100 < economy("visitor.drop_in_percent")
            )
        rows = [{
            "id": npc, "type": 1, "enable": True, "dialog": {"2": dialog}, "badge": int(npc in _QUESTS),
            "src": {"type": 1, "id": _QUESTS[npc]} if npc in _QUESTS else {"type": 2, "id": _SOURCE},
        } for npc, dialog in _arrivals(theme, extra, detail)]
    else:
        rows = [row for npc, row in present.items() if npc != _LIAISON or not _owned(theme, _GOLD_SEEKER)]
    # A story NPC takes the place of the same person.
    _place(theme, [row for row in rows if detail["npcData"][row["id"]]["trapId"] not in traps])


def visitor_runes(world, node_id):
    if node_id == _REAR_NODE and world.extra.get(VISITS, {}).get("passenger"):
        return ("sandbox_1_epasng_enable",)
    return ()


def _receive(theme, item, count):
    if item.startswith("sandbox_1_food_"):
        add_food(theme["cook"], item, count)
    elif (stock := material_destination(theme, item)) is not None:
        add_balance(stock, item, count)
    else:
        add_balance(theme["bank"]["coin"], item, count)


def _finish_visit(theme, visits, pin, choices):
    """Settle a talk that sends the visitor away; tell whether it was valid."""
    npc = pin["id"]
    prizes = pin["dialog"]["2"].get("gacha", ())
    if npc in _MEDICS:
        visits["medics"] = [*visits.get("medics", ()), npc]
        prizes = [{"id": item, "count": count} for item, count in _MEDICS[npc][1].items()]
    elif npc == _PEPE:
        prizes = [{"id": _COIN, "count": 1}]
    elif npc == _PRIEST_GIFT:
        visits["candy"] = True
        prizes = [{"id": _CANDY, "count": 1}]
    elif npc == _PRIEST:
        if "1.1" not in choices or not take_dishes(theme["cook"], _FAILED_DISH, _PRIEST_DISHES):
            return False
        prizes = [{"id": _CANDY, "count": 1}]
    elif npc == _FREE_DRAW:
        visits["lottery"] = True
    elif npc == _LOTTERY:
        price = {_COIN: _DRAWS}
        if "1.1" not in choices or not can_afford(theme["bank"]["coin"], price):
            return False
        debit(theme["bank"]["coin"], price)
    else:
        return False
    for prize in prizes:
        _receive(theme, prize["id"], prize["count"])
    if npc in _QUESTS:
        quest = theme["quest"]
        quest["complete"] = list(dict.fromkeys([*quest["complete"].copy(), _QUESTS[npc].rpartition("_")[0]]))
    return True


def finish_visitor_talks(world, talks):
    """Exchange the gifts of the talks; the client reports no items for them."""
    theme = world.theme
    favor = theme["main"]["npc"]["favor"]
    bag = theme["bag"]["material"]
    present = _visitors(theme["main"]["npc"]["node"])
    visits = dict(world.extra.get(VISITS) or {})
    gone = set()
    for npc, _, choices, finished in talks:
        if npc not in present or npc in gone:
            continue
        if npc in (_LIAISON, _LOTTERY) and ("1.1" if npc == _LIAISON else "1.2") in choices:
            add_keepsake(world, _GOLD_SEEKER)
        if finished and _finish_visit(theme, visits, present[npc], choices):
            gone.add(npc)
        if npc != _EUNECTES:
            continue
        points = favor[_EUNECTES_TRAP] if _EUNECTES_TRAP in favor else 0
        if "2.1" in choices and points < _FULL_FAVOR and can_afford(bag, _GIFT):
            debit(bag, _GIFT)
            favor[_EUNECTES_TRAP] = points + _FAVOR
        if "3.1" in choices and points >= _FULL_FAVOR:
            add_keepsake(world, _AXE)
    if gone:
        world.extra[VISITS] = visits
        _place(theme, [row for npc, row in present.items() if npc not in gone])
