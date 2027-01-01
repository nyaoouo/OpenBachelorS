"""act1sandbox 沙中之火: the three endings, their conditions and what a run hands to the next."""
import re

from ....const.filepath import SANDBOX_PERM_TABLE
from ....util import run_random as random
from ....util.const_json_loader import const_json_loader
from ...run_economy import economy
from ..sandbox_1.economy import add_food_stack
from .economy import refresh as refresh_workshop
from .goods import PREFIX, gain
from .map import scout
from .parts import Part
from .raids import refresh_upgrades, spawn
from .table import ENDING_LINES, rules
from .tech import carry_slots
from .visitors import chain_done


# What an account keeps between runs, in the extra save.
RECORD = "opening_act1sandbox_legacy"
# PRTS: boss of the first clear, boss of later draws, the story chain and keepsakes (craft_N) that call the first one,
# and the talk of 老伊辛 that foretells it.
_ENDINGS = {
    1: ("wilder_group", "wilder_group", None, (), "oldisin_market_1"),
    2: ("ending_a_group", "slwazd_group", "a", (6, 7), "oldisin_market_3"),
    3: ("ending_b_group", "dva_group", "b", (6, 9, 10), "oldisin_market_2"),
}
_TERMINAL = PREFIX + "craft_1"  # 跨地块通讯终端: 跨域通讯 for this run.
_STATIONS = {PREFIX + "building_21": 9, PREFIX + "building_22": 6}  # 跨地块通讯站: the day after which it links
_WIDE_VIEW = PREFIX + "craft_11"  # 落地的王冠: three more blocks are seen at the start.
_CAPACITY = re.compile(r"跨域通讯容量\+(\d+)")


def _record(world):
    return world.player_data.extra_save.save_obj.setdefault(RECORD, {})


def _crafts(world):
    return world.theme["bag"]["craft"].copy()


def _home_stage(world):
    return world.main["stage"]["node"][world.detail["mapData"][world.main["game"]["mapId"]]["centerNodeId"]]


def _final_group(world):
    """Ending 1 first; then a new one whose chain is done and keepsakes held; else one reached, drawn once a run."""
    done = _record(world).get("endings", [])
    if not done:
        return _ENDINGS[1][0]
    crafts = _crafts(world)
    for number, (first, _, chain, needed, _) in _ENDINGS.items():
        if number in done and number not in _record(world).get("replay", ()):
            continue
        if chain_done(world, chain) and all(f"{PREFIX}craft_{key}" in crafts for key in needed):
            return first
    ending = world.run["ending"]
    if "drawn" not in ending:
        ending["drawn"] = random.choice([_ENDINGS[number][1] for number in done])
    return ending["drawn"]


def prophecy(world):
    """The market talk of 老伊辛 that foretells the boss group of today."""
    group = _final_group(world)
    return next(talk for first, later, *_, talk in _ENDINGS.values() if group in (first, later))


def _created(world):
    record = _record(world)
    keepsakes = record.pop("keepsakes", [])
    gain(world, dict.fromkeys(keepsakes, 1))
    if inherited := record.pop("inherit", None):
        if "options" in inherited:
            world.run["transfer"] = inherited.pop("options")
        gain(world, inherited["goods"])
        cook = world.theme["cook"]
        for row in inherited["food"]:
            add_food_stack(cook["food"], row["id"], row["sub"], row["count"])
        cook["drink"] = min(rules()["staminaPotMax"], cook["drink"] + inherited["drink"])
        if inherited["home"]:
            _home_stage(world)["building"] = inherited["home"]
            refresh_workshop(world)
    # What the run starts with does not count for its score.
    world.run["ending"] = {"boss": None, "keepsakes": _crafts(world)}
    if _WIDE_VIEW in _crafts(world):
        world.run["ending"]["scouted"] = scout(world, economy("ending.crown_view"))


def _day_started(world):
    if world.run["raid"]["lost"]:
        world.finish("fail")
    elif world.day >= economy("run.last_day") and not world.run["ending"]["boss"]:
        group = _final_group(world)
        spawn(world, group)
        world.run["ending"]["boss"] = group


def _number(boss):
    return next(number for number, groups in _ENDINGS.items() if boss in groups[:2])


def _battle_finished(world, attempt, _output, _outcome):
    refresh_upgrades(world, attempt["node"])
    boss = world.run["ending"]["boss"]
    if world.run["raid"]["lost"]:
        world.decide("fail")
    elif boss in attempt.get("beaten", ()):
        world.theme["quest"]["complete"] = [ENDING_LINES[_number(boss)]]
        world.decide("success")


def _score(world):
    gained = [key for key in _crafts(world) if key not in world.run["ending"]["keepsakes"]]
    lines = {"keepsakes": len(gained) * economy("ending.score_keepsake")}
    # unit 5 counts the materials that went into dishes (cook) and into tools and facilities (craft)
    used = world.run.get("used", {})
    priced = ("dishes", "cook", economy("ending.score_cook")), ("crafts", "craft", economy("ending.score_craft"))
    for line, kind, prices in priced:
        spent = used.get(kind, {})
        lines[line] = int(sum(count * prices.get(item.removeprefix(PREFIX), 0) for item, count in spent.items()))
    return lines


def _linked(world):
    """跨域通讯: the terminal of an escape point, or a standing station from its day on."""
    return _TERMINAL in _crafts(world) or any(
        row["key"] in _STATIONS and world.day > _STATIONS[row["key"]] and row["hpRatio"] > 0
        for _, stage in world.main["stage"]["node"] if "building" in stage for _, row in stage["building"]
    )


def _capacity(world):
    """How many dishes and devices 跨域通讯 carries: a base, the lit tech nodes and the keepsakes that say so."""
    items = const_json_loader[SANDBOX_PERM_TABLE]["itemData"]
    extra = sum(int(found[1]) for key in _crafts(world) if (found := _CAPACITY.match(items[key]["itemUsage"])))
    return economy("ending.carry_base") + carry_slots(world) + extra


def _carried(world):
    """Keep the automatic selection and the original stacks for the optional first-day choice."""
    items = const_json_loader[SANDBOX_PERM_TABLE]["itemData"]
    build, room = world.theme["build"], _capacity(world)
    stock = {**build["building"].copy(), **build["tactical"].copy()}
    goods, food = {}, []
    options = {"slots": room, "stock": []}
    for item in sorted(stock, key=lambda key: (-items[key]["itemRarity"], items[key]["sortId"])):
        if stock[item]:
            options["stock"].append({"id": item, "count": stock[item]})
        if count := min(stock[item], room):
            goods[item], room = count, room - count
    dishes = world.theme["cook"]["food"].copy().values()
    for row in sorted(dishes, key=lambda row: (-items[row["id"]]["itemRarity"], items[row["id"]]["sortId"])):
        if row["count"]:
            options["stock"].append(row)
        if count := min(row["count"], room):
            food.append({**row, "count": count})
            room -= count
    carried = {"goods": goods, "food": food, "drink": 0}
    if options["stock"]:
        carried["options"] = options
    return carried


def discard_keepsakes(world, removed):
    """A dropped ending reward can be won again without erasing the account's clear."""
    notes, crafts = world.run["ending"], _crafts(world)
    world.theme["bag"]["craft"] = [key for key in crafts if key not in removed]
    notes["keepsakes"] = [key for key in notes["keepsakes"] if key not in removed]
    runes = world.theme["buff"]["rune"]
    runes["global"] = [key for key in runes["global"].copy() if key not in removed]
    for number, item in ((2, "craft_8"), (3, "craft_11")):
        if PREFIX + item in removed:
            _record(world).setdefault("replay", []).append(number)
    if _WIDE_VIEW in removed:
        region = world.main["map"]
        for key in notes.pop("scouted", []):
            region["node"][key]["state"] = 0
        known = {row["zone"] for _, row in region["node"] if row["state"]}
        for key, zone in region["zone"]:
            if key not in known:
                zone["state"] = 0


def _standing_facilities(world):
    home = _home_stage(world)
    return [row for row in home["building"].copy() if row["hpRatio"] > 0] if "building" in home else []


def _estate(world):
    """What a victory hands on of goods, dishes and drinks."""
    theme = world.theme
    return {
        "goods": {
            **theme["bag"]["material"].copy(), **theme["build"]["building"].copy(),
            **theme["build"]["tactical"].copy(),
        },
        "food": [row for row in theme["cook"]["food"].copy().values() if row["count"]],
        "drink": theme["cook"]["drink"],
    }


def _build_points(world, record):
    """建设点数: one for ten badges of the settlement, until every node of 建设之路 is lit."""
    tech, settle = world.theme["tech"], world.main["report"]["settle"]
    if len(tech["unlock"]) >= len(world.detail["developmentData"]):
        return
    badges = record.get("badges", 0) + settle["shopCoin"]
    points, record["badges"] = divmod(badges, economy("ending.badges_per_point"))
    tech["token"] += points
    settle["techToken"] += points


def _ended(world, result, _total):
    record = _record(world)
    _build_points(world, record)
    crafts = _crafts(world)
    if result == "success":
        boss = world.run["ending"]["boss"]
        number = _number(boss)
        record["endings"] = sorted({*record.get("endings", []), number})
        record["victories"] = record.get("victories", 0) + 1
        if number in record.get("replay", ()) and boss == _ENDINGS[number][0]:
            record["replay"].remove(number)
        record["keepsakes"] = [item for item in crafts if item != _TERMINAL]
        record["inherit"] = _estate(world)
    else:
        # 偶遇信物 and everything gathered are lost; 奇缘信物 stay.
        record["keepsakes"] = [key for key in crafts if rules()["keepsakes"][key]["type"] == "LONG"]
        record["inherit"] = _carried(world) if _linked(world) else {"goods": {}, "food": [], "drink": 0}
    # The facilities of the base stay after every result, unless destroyed.
    record["inherit"]["home"] = _standing_facilities(world)


ENTRY = Part(
    id="endings", created=_created, day_started=_day_started, battle_finished=_battle_finished, score=_score,
    ended=_ended,
)
