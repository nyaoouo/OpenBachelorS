"""rogue_5 岁的界园志异, module SKY: 杂疑 with 执棋, and 只为明日, which 今昔境 has in its place."""
from random import Random

from ....const.filepath import CHARACTER_TABLE
from ....util.const_json_loader import const_json_loader
from ...run_economy import economy
from ..game import roguelike_theme
from ..incident import LEAVE, held_amount
from ..incident_events import option
from .relics import SKY_CANDLE
from .sky_events import (
    GOLD, HOPE, HOPED, KIT, LIFE, LIFE_LIMIT, RANDOM_RELIC, SHIELD, THEME, choice_ids, event, for_ending, hope_for,
    lit_operators, show_scene,
)
from .sky_nodes import SkyNode
from .wrath import gain_wrath, trial_wrath


BOARD = "scene_ro5_bosslokk_enter"
CAMP = "scene_ro5_lokksp_enter"  # 只为明日
SCOUTS = 3  # number of its choice which sends an operator into the scroll


def _at_least(item_id, count):
    return lambda route: held_amount(route.player_data["rlv2"]["current"], roguelike_theme(THEME), item_id) >= count


def _at_most(item_id, count):
    return lambda route: held_amount(route.player_data["rlv2"]["current"], roguelike_theme(THEME), item_id) <= count


def _few_candles(route):
    from .sky import candles

    return candles(route.player_data["rlv2"]["current"]) <= 2


def _yan_operators(count):
    """PRTS: recruited operators whose own or hidden faction is 炎."""
    def met(route):
        characters, found = const_json_loader[CHARACTER_TABLE], 0
        for _, char in route.player_data["rlv2"]["current"]["troop"]["chars"]:
            row = characters[char["charId"]]
            hidden = row["subPower"].copy() if row["subPower"] is not None else ()
            found += "yan" in (row["nationId"], *(power["nationId"] for power in hidden))
        return found >= count
    return met


# Conditions by the choice table; the harder of a pair gives two relics.
GOLD_50, GOLD_20, GOLD_15 = _at_least(GOLD, 50), _at_least(GOLD, 20), _at_most(GOLD, 15)
HOPE_12, HOPE_6 = _at_least(HOPE, 12), _at_least(HOPE, 6)
LIMIT_15, LIMIT_10 = _at_least(LIFE_LIMIT, 15), _at_least(LIFE_LIMIT, 10)
LIFE_1, LIFE_3 = _at_most(LIFE, 1), _at_most(LIFE, 3)
YAN_4, YAN_2 = _yan_operators(4), _yan_operators(2)
KITS_3, CANDLES_2 = _at_least(KIT, 3), _few_candles
LUCK = None  # 以代价寻天启: 5 ingots for a throw

# 存形失意: its ways through as (choice, condition), the choice which leaves it open, the prizes as
# {scene: (choice, relics)}.
TRIALS = {
    "12": (((1, GOLD_50), (4, HOPE_6), (6, KITS_3)), 3, {1: (2, 2), 3: (5, 1)}),
    "13": (((1, GOLD_50), (4, LIMIT_10), (6, GOLD_15)), 3, {1: (2, 2), 3: (5, 1)}),
    "14": (((1, GOLD_50), (4, LIFE_3), (6, GOLD_15)), 3, {1: (2, 2), 3: (5, 1)}),
    "15": (((1, GOLD_50), (4, YAN_2), (12, CANDLES_2)), 3, {1: (2, 2), 3: (6, 1), 5: (13, 1)}),
    "16": (((1, GOLD_50), (4, LUCK), (11, KITS_3)), 3, {1: (2, 2), 10: (12, 1)}),
    "21": (((4, HOPE_12), (1, GOLD_20), (6, GOLD_15)), 3, {1: (2, 2), 3: (5, 1)}),
    "23": (((3, HOPE_12), (4, LIMIT_10), (6, CANDLES_2)), 2, {1: (1, 2), 3: (5, 1)}),
    "24": (((3, HOPE_12), (4, LIFE_3), (6, GOLD_15)), 2, {1: (1, 2), 3: (5, 1)}),
    "25": (((3, HOPE_12), (4, YAN_2), (12, CANDLES_2)), 2, {1: (1, 2), 3: (6, 1), 5: (13, 1)}),
    "26": (((3, HOPE_12), (4, LUCK), (11, CANDLES_2)), 2, {1: (1, 2), 10: (12, 1)}),
    "31": (((4, LIMIT_15), (1, GOLD_20), (6, KITS_3)), 3, {1: (2, 2), 3: (5, 1)}),
    "32": (((4, LIMIT_15), (3, HOPE_6), (6, KITS_3)), 2, {1: (1, 2), 3: (5, 1)}),
    "34": (((3, LIMIT_15), (4, LIFE_3), (6, KITS_3)), 2, {1: (1, 2), 3: (5, 1)}),
    "35": (((3, LIMIT_15), (4, YAN_2), (12, CANDLES_2)), 2, {1: (1, 2), 3: (6, 1), 5: (13, 1)}),
    "36": (((3, LIMIT_15), (4, LUCK), (11, GOLD_15)), 2, {1: (1, 2), 10: (12, 1)}),
    "41": (((4, LIFE_1), (1, GOLD_20), (6, KITS_3)), 3, {1: (2, 2), 3: (5, 1)}),
    "42": (((4, LIFE_1), (3, HOPE_6), (6, KITS_3)), 2, {1: (1, 2), 3: (5, 1)}),
    "43": (((4, LIFE_1), (3, LIMIT_10), (6, KITS_3)), 2, {1: (1, 2), 3: (5, 1)}),
    "45": (((3, LIFE_1), (4, YAN_2), (12, GOLD_15)), 2, {1: (1, 2), 3: (6, 1), 5: (13, 1)}),
    "46": (((3, LIFE_1), (4, LUCK), (11, CANDLES_2)), 2, {1: (1, 2), 10: (12, 1)}),
    "51": (((4, YAN_4), (1, GOLD_20), (14, GOLD_15)), 3, {1: (2, 1), 3: (8, 2)}),
    "52": (((4, YAN_4), (3, HOPE_6), (14, GOLD_15)), 2, {1: (1, 1), 3: (8, 2)}),
    "53": (((4, YAN_4), (3, LIMIT_10), (14, CANDLES_2)), 2, {1: (1, 1), 3: (8, 2)}),
    "54": (((4, YAN_4), (3, LIFE_3), (14, CANDLES_2)), 2, {1: (1, 1), 3: (8, 2)}),
    "56": (((2, YAN_4), (3, LUCK), (19, CANDLES_2)), 1, {1: (11, 2), 10: (20, 1)}),
}
# The prizes of 以众志思结构 with a 岁时, which take the place of the one of their scene: {trial: (scene, choices)},
# the choices for the three levels, matched to them by their order [LOCAL].
GIFTS = {
    **dict.fromkeys(("15", "25", "35", "45"), (3, (5, 7, 8))),
    **dict.fromkeys(("51", "52", "53", "54"), (3, (5, 6, 7))),
    "56": (1, (4, 12, 13)),
}
LUCK_SIGNS = {"16": 11, "26": 24, "36": 28, "46": 32, "56": 36}  # the first of the four signs of its throws


def _lose_candle(route, key):
    """The throw failed: a candle for the try, though the node stays open."""
    from .sky import spend_candles

    cost = economy("sky.step_candles")
    spend_candles(route.player_data["rlv2"]["current"], cost)
    route.record_item("item_spend", SKY_CANDLE, cost, "yan_sky")


def _scratch(route, key):
    """又有何难？: the limit of life falls by one; with a single one left it still can be chosen (PRTS)."""
    hp = route.player_data["rlv2"]["current"]["player"]["property"]["hp"]
    hp["max"] = max(1, hp["max"] - 1)
    hp["current"] = min(hp["max"], hp["current"])
    route.record_item("item_spend", LIFE_LIMIT, 1, "scene")


def _stay_open(route, key):
    route.sky_unpassed = True


def _luck(number):
    """The effects of the throw of one 存形失意, by choice."""
    family, sign = f"lokk{number}", LUCK_SIGNS[number]
    wishes = {
        5 + index: hope_for(level, 1, family, 4 + index, 6, sign + offset)
        for index, (level, offset) in enumerate(HOPED)
    }
    return choice_ids(family, {**wishes, 8: _scratch, 10: _lose_candle})


def _gift(level):
    """The condition of the prize with the 亥食 of this level; None: of the prize without one."""
    def met(route):
        wrath = trial_wrath(route)
        return (wrath and wrath[-1]) == level
    return met


def _feed(route, key):
    gain_wrath(route, route.player_data["rlv2"]["current"], trial_wrath(route))


EFFECTS = {
    LEAVE: _stay_open, **{choice: effect for number in LUCK_SIGNS for choice, effect in _luck(number).items()},
    **{
        choice: _feed for number, (_, gifts) in GIFTS.items()
        for choice in choice_ids(f"lokk{number}", dict.fromkeys(gifts))
    },
    **choice_ids("lokksp", {SCOUTS: lambda route, key: route.enrol_event(f"choice_ro5_lokksp_{SCOUTS}")}),
}


def _trial(number):
    """The row of one 存形失意."""
    ways, leave, prizes = TRIALS[number]
    lucky = number in LUCK_SIGNS
    entries = [(choice, (), ((GOLD, 5),)) if met is LUCK else choice for choice, met in ways]
    scenes = {
        "enter": (*entries, leave),
        **{scene: ((choice, ((RANDOM_RELIC, count),)),) for scene, (choice, count) in prizes.items()},
    }
    if lucky:
        scenes.update({3: (5, 6), 4: ((7, ((GOLD, 10),)),), 5: ((8, ((SHIELD, 4),)), 9), 6: (10,)})
    conditions = {choice: met for choice, met in ways if met is not LUCK}
    effects = (5, 6, 8, 10) if lucky else ()
    if number in GIFTS:
        scene, gifts = GIFTS[number]
        plain, count = prizes[scene]
        scenes[scene] += tuple((gift, ((RANDOM_RELIC, count),)) for gift in gifts)
        conditions[plain] = _gift(None)
        conditions.update(zip(gifts, map(_gift, "abc")))
        effects += gifts
    rows = event(
        f"lokk{number}", scenes, conditions=conditions, effects=effects,
        unpassed=(leave, 9) if lucky else (leave,),
    )
    if lucky:
        # The last scene of a failed throw leaves the node open as well.
        row, = rows.values()
        row["scenes"][f"scene_ro5_lokk{number}_9"] = (option(LEAVE),)
        row["effects"][LEAVE] = LEAVE
    return rows


SCENES = {
    **{enter: row for number in TRIALS for enter, row in _trial(number).items()},
    # 执棋, which hands out 忘生珍珑.
    **event("bosslokk", {
        "enter": (1, (3, ((RANDOM_RELIC, 1), (HOPE, 3))), (4, ((RANDOM_RELIC, 1),), ((LIFE, 3),)), 5),
        1: ((2, (("rogue_5_relic_final_2", 1),)), (6, ((RANDOM_RELIC, 1), (HOPE, 3)))),
    }, conditions={1: for_ending("clarity", lit_operators(5)), 3: LIMIT_15}, unpassed=(5,)),
    **event("lokksp", {
        "enter": (SCOUTS, (1, ((RANDOM_RELIC, 1),)), 2),
    }, effects=(SCOUTS,), conditions={SCOUTS: lambda route: route.may_enrol()}, unpassed=(2,)),
}


def _drawn(rng, zone_id, grade, taken):
    if zone_id == "zone_sky_2":
        return {}, {"scene": CAMP}
    number = rng.choice([number for number in TRIALS if f"lokk{number}" not in taken])  # evenly [LOCAL]
    taken.add(f"lokk{number}")
    return {}, {"trial": f"scene_ro5_lokk{number}_enter"}


def _open(route, current, node_id, record):
    """What a gate asks is settled when it is first opened."""
    if "scene" not in record:
        sky = route.sky_progress()
        sky["gates"] += 1
        # 执棋 is the first gate opened, else the second.
        first = Random(f"{route.procedural_seed()}:yan-sky-board").random() < economy("sky.board_first_chance")
        board = 1 if first else 2
        record["scene"] = BOARD if sky["gates"] == board else record["trial"]
    show_scene(route, current, node_id, record)


NODES = (
    SkyNode(id="TRIAL_GATE", type=4, opened=_open, drawn=_drawn, pays_step=False, scenes=SCENES, effects=EFFECTS),
)
