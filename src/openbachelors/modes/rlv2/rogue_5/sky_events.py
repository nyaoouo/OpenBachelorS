"""rogue_5 岁的界园志异, module SKY: 拾遗, 传说 and 抉择."""
from functools import partial
from random import Random

from ...run_economy import economy
from ..game import RUN_PROGRESS, roguelike_theme
from ..incident_events import ALL, option
from .candle import YAN_CANDLE_BUFF
from .coin_gain import ANY_RARITY, coin_pool, offered_coin, unlike_held
from .copper import DRAW_MORE, coin_name, count_level, draw_event, throw_levels
from .relics import SKY_CANDLE
from .sky import RANDOM_RELIC, RARER_RELIC
from .sky_nodes import SkyNode


THEME = "rogue_5"
GOLD, LIFE, LIFE_LIMIT, HOPE, SHIELD, KIT = (
    f"rogue_5_{name}" for name in ("gold", "hp", "hpmax", "population", "shield", "divinationkit")
)
TICKET = "pool_recruit_1"
PAIR_TICKETS = tuple(f"rogue_5_recruit_ticket_double_{number}" for number in range(1, 5))
ANY_TICKET = "rogue_5_recruit_ticket_all"
STUMP, CHICK, STOVE, POT, PAINTS, BRUSH = (  # 木疙瘩, 三足金雏, 亥食灶, 寅诗壶, 四方绘料, 四时丹青毫
    f"rogue_5_relic_{name}" for name in ("explore_5", "res_2", "explore_10", "explore_11", "cardg_1", "cardg_2")
)
INK, POKER, COIN_STRING = (  # 隐蝶墨, 烧火棍, 一串钱伥
    f"rogue_5_relic_{name}" for name in ("final_3", "fight_18", "legacy_87")
)
MORNING_COIN, EDICT_COIN = "rogue_5_change_copper_U_3_a", "rogue_5_change_copper_S_4_a"  # 朝闻道, 圣诏封神
# The coins for a fight are the F series; these of them work on 化境地块, by their text.
FIGHT_COINS = "rogue_5_copper_F_"
FIELD_COINS = frozenset(f"{FIGHT_COINS}{number:02}" for number in (*range(1, 10), 28, 29))
HOPED = (("HIGH", 0), ("LOW", 2))  # 花 and 厉: a throw hoping for them, its signs after the first of the event

# LOCAL: the events of a kind, the finds of 拾遗 and the forms of an event are equally likely.
INCIDENTS = (
    "spring", "heaven1", "heaven4", "heaven5", "heaven7", "heaven8", "heaven11", "double1b", "double2b", "double3b",
    "double5b",
)
BOSS_INCIDENTS = ("double4b", "double6b")
# 后备精通 I of 电弧 at its second level [PRTS 电弧 458522]
ASK_RADIAN = ("all", ("char", "char_4195_radian"), ("relic", "rogue_5_somaster_15"))
FINDS = {1: "trash1", 2: "trash2", 3: "trash3", 4: "trash4", 5: "trash5", 6: "trash0"}  # subTypeData -> event


def choice_ids(family, numbers):
    """A mapping by choice number as one by choice id."""
    return {f"choice_ro5_{family}_{number}": value for number, value in numbers.items()}


def event(family, scenes, *, effects=(), conditions=None, outcomes=None, unpassed=()):
    """{enter scene: row}; scenes and choices go by their numbers in the table, an option is (choice, *of option)."""
    prefix = f"scene_ro5_{family}_"
    return {f"{prefix}enter": {
        "floors": (), "bespoke": True,
        "scenes": {
            f"{prefix}{scene}": tuple(
                option(f"choice_ro5_{family}_{entry[0]}", *entry[1:]) if isinstance(entry, tuple)
                else option(f"choice_ro5_{family}_{entry}") for entry in entries
            ) for scene, entries in scenes.items()
        },
        "effects": {choice: choice for choice in choice_ids(family, dict.fromkeys(effects))},
        "conditions": choice_ids(family, conditions or {}),
        "outcomes": choice_ids(family, outcomes or {}),
        "unpassed": tuple(choice_ids(family, dict.fromkeys(unpassed))),
    }}


def leads_to(family, *scenes):
    """The outcomes of a choice which goes on in one of these scenes."""
    return tuple((1, {"next": f"scene_ro5_{family}_{scene}"}) for scene in scenes)


class Outcomes:
    """The outcomes of a choice which goes on in one of these scenes, by the weights of the run at each draw."""

    def __init__(self, scenes, weights):
        self.scenes, self.weights = scenes, weights  # weights: () -> one for each scene

    def __iter__(self):
        return ((weight, {"next": scene}) for scene, weight in zip(self.scenes, self.weights()))


def odds(chance):
    """The weights of a chance and of its failure."""
    return chance, 1 - chance


def lit_operators(count):
    """A condition: so many 伺烛客 in the troop."""
    def met(route):
        chars = route.player_data["rlv2"]["current"]["troop"]["chars"]
        return sum("charBuff" in char and YAN_CANDLE_BUFF in char["charBuff"].copy() for _, char in chars) >= count
    return met


def _nodes_passed(count):
    return lambda route: route.sky_progress()["finished"] >= count


def _coins(level, count):
    return lambda route: count_level(route.player_data["rlv2"]["current"], level) >= count


def for_ending(name, met=lambda route: True):
    """A condition of a step towards an ending: None while the run cannot take it up, else whether `met` holds."""
    return lambda route: met(route) if route.ending_open(name) else None


def _holds(item_id):
    return lambda route: route.has_relic(item_id)


def _node(route):
    """The saved record of the node the run is on."""
    zone = route.player_data["rlv2"]["current"]["player"]["cursor"]["zone"]
    return route.sky_progress()["nodes"][str(zone)][route.get_current_node()["index"]]


def throw(route, key, wanted, outcome):
    """The page of a throw which an event waits on; outcome(levels) -> (scene after it, number of its sign)."""
    from .nodes import HOSTED_DRAW

    current, record = route.player_data["rlv2"]["current"], _node(route)
    record["throws"] = record.get("throws", 0) + 1
    page = draw_event(current, f"{key}:throw:{record['throws']}")
    draw = page["content"]["drawCopper"]
    scene, sign = outcome(throw_levels(current, draw["copper"], wanted))
    route.player_data.extra_save.save_obj[RUN_PROGRESS][HOSTED_DRAW] = {
        "kind": "SKY", "choice": None, "scene": None, "next": scene,
    }
    draw["divineEventId"] = f"rogue_5_copperEve_{sign}"
    return page


def hope_for(level, count, family, won, lost, sign):
    """An effect: a throw which wants so many coins of a kind; the sign of a loss follows that of a win."""
    def outcome(levels):
        win = levels.count(level) >= count
        return f"scene_ro5_{family}_{won if win else lost}", sign + (not win)
    return lambda route, key: throw(route, key, level, outcome)


def _formless_throw(levels):
    """应“蕴”而生: any 厉 gives the string of coins, else any 花 the coin, else ingots."""
    scene, sign = (4, 16) if "LOW" in levels else (2, 15) if "HIGH" in levels else (6, 17)
    return f"scene_ro5_heaven5_{scene}", sign


def _swap_page(route, coin):
    """The swap screen of a coin above the scene the taken choice leads to."""
    route.show_story_scene(roguelike_theme(THEME)["choices"][route.request_json["choice"]]["nextSceneId"])
    return {"index": "e_8", "type": "CHANGE_COPPER", "content": {"changeCopper": {"newCopper": coin}}}


def _coin(coin):
    return lambda route, key: _swap_page(route, coin)


def _offered_coin(route, key):
    return _swap_page(route, _node(route)["coin"])


def _draw_coin(route, key, rarities=ANY_RARITY, listed=None):
    """Draw the coin the node offers next."""
    current = route.player_data["rlv2"]["current"]
    pool = [coin for coin in coin_pool(rarities) if listed is None or listed(coin_name(coin))]
    rng = Random(f"{key}:coin")
    coin = rng.choice(unlike_held(pool, route.held_coins(current)) or pool)
    _node(route)["coin"] = offered_coin(coin, current["game"]["modeGrade"], rng)


def _pay(item_id, share=1, *, most=None, candles=0, coin=None):
    """An effect: take this share of what the run has of an item, rounded down [LOCAL], and give the rest."""
    def paid(route, key):
        from .sky import gain_candles

        current = route.player_data["rlv2"]["current"]
        prop = current["player"]["property"]
        held = prop["gold"] if item_id == GOLD else prop["population"]["max"] - prop["population"]["cost"]
        if count := int(held * share) if most is None else min(held, most):
            route.pay_node_cost(current, route.item_entry(item_id, count))
            route.record_item("item_spend", item_id, count, "scene")
        if candles:
            gain_candles(route.route_state(), current, candles)
            route.record_item("item_gain", SKY_CANDLE, candles, "yan_sky")
        return None if coin is None else _swap_page(route, coin)
    return paid


def _light_recruit(route, key):
    """游刃有余: a ticket whose operator becomes 伺烛客, as one out of the stash."""
    route.add_run_ticket(f"{ANY_TICKET}_candle", "stash")


def _throw_more(route, key):
    """想要些神通: one coin more in every throw."""
    copper = route.player_data["rlv2"]["current"]["module"]["copper"]
    copper[DRAW_MORE] = (copper[DRAW_MORE] if DRAW_MORE in copper else 0) + 1


EFFECTS = {
    **choice_ids("heaven1", {7: hope_for("HIGH", 2, "heaven1", 4, 2, 104)}),
    **choice_ids("heaven3", {
        3: _pay(GOLD), 5: hope_for("HIGH", 1, "heaven3", 5, 3, 102), 6: _pay(GOLD, most=5),
    }),
    **choice_ids("heaven4", {
        2: _pay(GOLD, 1 / 2, candles=2), 12: _pay(GOLD, 1 / 10, candles=2),
        6: _pay(HOPE, 1 / 2, candles=2), 13: _pay(HOPE, most=1, candles=2),
        9: _pay(HOPE, 1 / 2, candles=3), 14: _pay(HOPE, most=1, candles=3),
        10: _pay(GOLD, candles=3), 15: _pay(GOLD, 1 / 5, candles=3),
    }),
    **choice_ids("heaven5", {
        1: lambda route, key: throw(route, key, None, _formless_throw), 4: _coin(MORNING_COIN),
    }),
    **choice_ids("heaven7", {1: _pay(GOLD, 3 / 4), 3: _pay(GOLD, 1 / 4)}),
    **choice_ids("heaven8", {5: _light_recruit}),
    **choice_ids("heaven11", {3: _throw_more}),
    **choice_ids("double1b", {
        1: partial(_draw_coin, rarities=("SUPER_RARE",)), 2: partial(_draw_coin, listed=FIELD_COINS.__contains__),
        7: partial(_draw_coin, listed=lambda name: name.startswith(FIGHT_COINS) and name not in FIELD_COINS),
        3: _offered_coin, 4: _offered_coin, 6: _offered_coin,
    }),
    **choice_ids("double4b", {
        1: _pay(GOLD, 1 / 2, coin=EDICT_COIN), 4: hope_for("LOW", 1, "double4b", 4, 6, 1), 5: _coin(EDICT_COIN),
    }),
    **choice_ids("trash0", {1: _offered_coin, 6: _offered_coin}),
    # The signs of 拾遗 go by event, 花 before 厉.
    **{
        choice: effect for number in range(6) for choice, effect in choice_ids(f"trash{number}", {
            3 + index: hope_for(level, 1, f"trash{number}", 3, 4, 72 + 4 * number + sign)
            for index, (level, sign) in enumerate(HOPED)
        }).items()
    },
}


def _numbered(family):
    """The numbers of the choices of a family which have an effect."""
    prefix = f"choice_ro5_{family}_"
    return [int(choice.removeprefix(prefix)) for choice in EFFECTS if choice.startswith(prefix)]


def _find(family, plain, more, *, better=5):
    """A 拾遗: the plain find, or with 亥食灶 a throw for more; `better` is the number of the choice for more."""
    leave, less = 7, 11 - better
    return event(family, {
        "enter": ((1, plain), (3, (), (), ("relic", STOVE)), (4, (), (), ("relic", STOVE)), 2),
        3: ((better, more), leave), 4: ((less, plain), leave),
    }, effects=_numbered(family), conditions={3: _coins("HIGH", 1), 4: _coins("LOW", 1)}, outcomes=(
        # 招募一名随机2个职业的干员
        {better: tuple((1, {"rewards": ((ticket, 1),)}) for ticket in PAIR_TICKETS)} if family == "trash5" else None
    ))


TREASURE_SCENES = {
    **_find("trash1", ((GOLD, 8),), ((GOLD, 12),), better=6),
    **_find("trash2", ((LIFE_LIMIT, 3),), ((LIFE_LIMIT, 5),)),
    **_find("trash3", ((LIFE, 5),), ((LIFE, 7),)),
    **_find("trash4", ((SHIELD, 4),), ((SHIELD, 6),)),
    **_find("trash5", ((TICKET, 1),), ()),
    **_find("trash0", (), ((RANDOM_RELIC, 1),)),
}

# 集印: the scene of each first character -> the choice, scene and taking choice of each second one.
SEALS = {
    1: ((4, 4, 7), (5, 7, 15), (6, 8, 16)), 2: ((8, 9, 17), (9, 11, 18), (10, 12, 19)),
    3: ((12, 13, 20), (13, 15, 21), (14, 16, 22)), 17: ((24, 18, 27), (25, 20, 28), (26, 21, 29)),
}
SEAL_RELICS = {
    scene: (take, ((f"rogue_5_relic_custog_{number}", 1),))
    for number, (_, scene, take) in enumerate((row for rows in SEALS.values() for row in rows), 1)
}

# Amounts and next scenes: choice table; which option a scene has, and when it shows: PRTS 事件一览 447233.
INCIDENT_SCENES = {
    **event("spring", {"enter": (
        (1, ((LIFE_LIMIT, 1), (LIFE, 5))), (3, ((LIFE_LIMIT, 3), (LIFE, ALL))),
        (4, ((LIFE_LIMIT, 4), (LIFE, ALL)), (), ("relic", POT)), 2,
    )}, conditions={3: _nodes_passed(5)}),
    **event("heaven1", {
        "enter": ((1, ((CHICK, 1),), (), ("relic", STUMP)), 2, (5, (), ((HOPE, 2),)), (7, (), (), ("relic", POT)), 4),
        2: ((3, ((RARER_RELIC, 1),)), 6),
        4: ((8, ((CHICK, 1),)), 9),
    }, effects=_numbered("heaven1"), conditions={2: lit_operators(6), 7: _coins("HIGH", 2)}),
    **event("heaven4", {
        "enter": (1, 3), 1: (4, 5),
        2: (2, (12, (), (), ("relic", POT)), 7), 3: (6, (13, (), (), ("relic", POT)), 7),
        6: (9, (14, (), (), ("relic", POT)), 7), 7: (10, (15, (), (), ("relic", POT)), 7),
        4: (8,), 8: (11,),
    }, effects=_numbered("heaven4"), outcomes={
        4: leads_to("heaven4", 2, 3), 5: leads_to("heaven4", 7, 6),
        12: leads_to("heaven4", 4),  # the table names no scene
    }),
    **event("heaven5", {
        "enter": (1, 2), 2: (3,), 3: (4, 9), 4: (5,), 5: ((7, ((COIN_STRING, 1),)), 9),
        6: (6,), 7: ((8, ((GOLD, 10), (KIT, 1))), 9),
    }, effects=_numbered("heaven5")),
    **event("heaven7", {
        "enter": ((1, ((POKER, 1),)), 2, (5, (), (), ("relic", POT)), 4), 2: ((3, ((POKER, 1),)),),
    }, effects=_numbered("heaven7"), conditions={2: _nodes_passed(10)}),
    **event("heaven8", {
        "enter": ((1, (), ((GOLD, 2),)), 2),
        1: ((3, ((TICKET, 1),)), (4, ((ANY_TICKET, 1),)), (5, (), (), ("relic", POT))),
    }, effects=_numbered("heaven8"), conditions={4: _nodes_passed(10)}),
    **event("heaven11", {
        "enter": (1, 5, (2, ((LIFE, 4),)), (6, ((LIFE_LIMIT, 3),), (), ("relic", POT))),
        1: (3,), 4: ((4, ((KIT, 20),)),),
    }, effects=_numbered("heaven11"), conditions={1: _holds(PAINTS), 5: _holds(BRUSH)}),
    **event("double1b", {"enter": (1, 2, 7, 8), 1: (3, 9), 2: (4, 5), 4: (6, 10)}, effects=_numbered("double1b")),
    **event("double2b", {"enter": (
        (1, ((SHIELD, 3),)), (2, (("rogue_5_recruit_ticket_temp_5_up", 1),)), (4, ((SHIELD, 2), (LIFE, 2))), 3,
    )}),
    **event("double3b", {
        "enter": (1, 2, 3, 23), **{scene: tuple(row[0] for row in rows) for scene, rows in SEALS.items()},
        **{scene: (relic, 11) for scene, relic in SEAL_RELICS.items()},
    }),
    **event("double5b", {
        "enter": (2,), 2: ((1, ((LIFE, 3),)), (3, (), (), ASK_RADIAN), 5),
        3: ((4, ((LIFE, ALL), (RANDOM_RELIC, 1))), 6),
    }),
}
BOSS_SCENES = {
    **event("double4b", {"enter": (1, 3, 2), 3: (4,), 4: (5,)}, effects=_numbered("double4b")),
    # Each sip after the first finds the next thing, or nothing and the start again.
    **event("double6b", {
        "enter": ((1, (), ((LIFE, 1),)), 2), 4: ((1, (), ((LIFE, 1),)), 2), 2: (4,),
        1: ((3, ((GOLD, 4),)),), 3: ((5, (), ((LIFE, 1),)), 9),
        5: ((6, ((SHIELD, 2),)), (7, ((HOPE, 2),)), (15, ((LIFE_LIMIT, 1),))), 6: ((8, (), ((LIFE, 1),)), 9),
        8: ((10, ((KIT, 2),)), (16, ((KIT, 1), (LIFE, 1)))), 9: ((11, (), ((LIFE, 2),)), 12),
        10: ((13, ((BRUSH, 1),)), (14, ((RANDOM_RELIC, 1),))),
    }, outcomes={
        choice: Outcomes(
            (f"scene_ro5_double6b_{found}", "scene_ro5_double6b_2"), lambda: odds(economy("sky.sip_chance")),
        ) for choice, found in ((5, 5), (8, 8), (11, 10))
    }),
}
# 榆蝶; with 先带她回去 she may give in.
MOTH_SCENES = event("heaven3", {
    "enter": ((1, ((INK, 1),), ((GOLD, 30),)), 2, (5, (), (), ("relic", POT)), (4, ((RANDOM_RELIC, 1),))),
    2: ((3, ((INK, 1),)),), 5: ((6, ((INK, 1),)),),
}, effects=_numbered("heaven3"), conditions={
    1: for_ending("body"), 2: for_ending("body"), 5: for_ending("body", _coins("HIGH", 1)),
}, outcomes={
    2: Outcomes(("scene_ro5_heaven3_2", "scene_ro5_heaven3_3"), lambda: odds(economy("sky.moth_chance"))),
})


def drawn_event(families):
    """The `drawn` of a kind of event: one of these which the map does not use yet."""
    def drawn(rng, zone_id, grade, taken):
        family = rng.choice([family for family in families if family not in taken])
        taken.add(family)
        return {}, {"scene": f"scene_ro5_{family}_enter"}
    return drawn


def _drawn_find(rng, zone_id, grade, taken):
    number = rng.choice(list(FINDS))
    return {"sceneSubType": number}, {"scene": f"scene_ro5_{FINDS[number]}_enter"}


def show_scene(route, current, node_id, record):
    route.show_story_scene(record["scene"])


def _open_find(route, current, node_id, record):
    if record["scene"] == "scene_ro5_trash0_enter":
        _draw_coin(route, f"{route.procedural_seed()}:yan-sky-find:{current['player']['cursor']['zone']}:{node_id}")
    show_scene(route, current, node_id, record)


NODES = (
    SkyNode(
        id="INCIDENT", type=8, opened=show_scene, drawn=drawn_event(INCIDENTS), scenes=INCIDENT_SCENES,
        effects=EFFECTS,
    ),
    SkyNode(
        id="TREASURE", type=16, opened=_open_find, drawn=_drawn_find, scenes=TREASURE_SCENES, effects=EFFECTS,
    ),
    SkyNode(
        id="INCIDENT_BOSS", type=1024, opened=show_scene, drawn=drawn_event(BOSS_INCIDENTS), scenes=BOSS_SCENES,
        effects=EFFECTS,
    ),
    SkyNode(
        id="INCIDENT_BOSS_ONLY", type=2048, opened=show_scene, drawn=drawn_event(("heaven3",)), scenes=MOTH_SCENES,
        effects=EFFECTS,
    ),
)
