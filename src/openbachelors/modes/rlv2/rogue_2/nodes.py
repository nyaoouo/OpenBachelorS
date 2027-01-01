"""rogue_2 水月与深蓝之树: hosted nodes."""
from ..base import IncidentExchange, NodeData, Sacrifice, Wish, WishDice
from ..sacrifice import item, offer, relic
from ..incident_events import option
from .entertainment import ENTERTAINMENTS
from .events import EVENTS


LAMP = "rogue_2_san"


MIZUKI_EXCHANGE = (
    ((("rogue_2_gold", 10),), (("rogue_2_hpmax", 4),)),
    ((("rogue_2_gold", 10),), (("rogue_2_population", 4),)),
    ((("rogue_2_gold", 10),), (("rogue_2_key", 1),)),
    ((("rogue_2_population", 4),), (("rogue_2_hpmax", 3),)),
    ((("rogue_2_population", 4),), (("rogue_2_dice", 2),)),
    ((("rogue_2_population", 4),), (("rogue_2_shield", 4),)),
    ((("rogue_2_hp", 3),), (("rogue_2_dice", 1),)),
    ((("rogue_2_hp", 3),), (("rogue_2_population", 2),)),
    ((("rogue_2_hp", 3),), (("rogue_2_shield", 3),)),
)
# 梦中之会 shows one trade of each cost group (gold, hope, hp) next to the always present way out.
MIZUKI_EXCHANGE_GROUPS = ((1, 2, 3), (4, 5, 6), (7, 8, 9))
MIZUKI_EXCHANGE_EXIT = "choice_ro2_exchange_10"
MIZUKI_EXCHANGE_LEAVE = "choice_ro2_exchange_20"


def exchange_scenes():
    """The scene of each first pick offers the same trade once more or a way out; the first scene is built per node."""
    scenes = {}
    for number, (costs, rewards) in enumerate(MIZUKI_EXCHANGE, 1):
        scenes[f"scene_ro2_exchange_{number}"] = (
            option(f"choice_ro2_exchange_{number + 10}", rewards, costs), option(MIZUKI_EXCHANGE_LEAVE),
        )
    return scenes


INCIDENTS = {
    "scene_ro2_trade2_enter": {
        "floors": (2, 3, 4, 5),
        "scenes": {"scene_ro2_trade2_enter": (
            option("choice_ro2_trade2_1", (("rogue_2_population", 3),), (("rogue_2_gold", 5),)),
            option("choice_ro2_trade2_2", (("rogue_2_population", 1),), gate=("lamp>=", 50)),
            option("choice_ro2_trade2_3", gate=("lamp<", 50)),
        )},
    },
    "scene_ro2_blood2_enter": {
        "floors": (4, 5),
        "scenes": {"scene_ro2_blood2_enter": (
            option("choice_ro2_blood2_1", ((LAMP, 40),), gate=("relic", "rogue_2_relic_grace_76")),
            option("choice_ro2_blood2_2", ((LAMP, 15),), (("rogue_2_hp", 2),)),
            option("choice_ro2_blood2_3", (("rogue_2_population", 2),)),
        )},
    },
    "scene_ro2_trade1_enter": {
        "floors": (2, 3, 4, 5),
        "scenes": {"scene_ro2_trade1_enter": (
            option("choice_ro2_trade1_1", (("rogue_2_gold", 8),), (("rogue_2_hp", 3),)),
            option("choice_ro2_trade1_2", (("rogue_2_hpmax", 4),), (("rogue_2_hp", 6),)),
            option("choice_ro2_trade1_3"),
        )},
    },
    "scene_ro2_hp_enter": {
        "floors": (2,), "repeats": True,
        "scenes": {"scene_ro2_hp_enter": (option("choice_ro2_hp_1", (("rogue_2_hpmax", 2),)),)},
    },
    "scene_ro2_exchange_enter": {
        "floors": (4, 5), "subset": True,
        "scenes": exchange_scenes(),
    },
    "scene_ro2_hp2_enter": {
        "floors": (1, 2, 3, 4, 5), "repeats": True,
        "scenes": {"scene_ro2_hp2_enter": (option("choice_ro2_hp2_1", (("rogue_2_shield", 3),)),)},
    },
}


# Counts come from the choice descriptions in the topic table.
# The option list is PRTS 事件一览 (安全的角落), version 1 of this scene.
REST_FIRST = {
    "choice_ro2_rest_1": ("rogue_2_hpmax", 3),
    "choice_ro2_rest_2": ("rogue_2_upgrade_ticket_all", 1),
    "choice_ro2_rest_3": ("rogue_2_population", 3),
    "choice_ro2_rest_4": ("rogue_2_squad_capacity", 1),
    "choice_ro2_rest_5": ("rogue_2_dice", 2),
    "choice_ro2_rest_6": ("rogue_2_san", 15),
}
REST_SECOND = {f"choice_ro2_rest_{number}": f"choice_ro2_rest_{number + 8}" for number in range(1, 7)}
# V079 has no blackboard key for the extra pick; only the item text mentions it.
REST_REUSE_BANDS = frozenset({"rogue_2_band_20", "rogue_2_band_21", "rogue_2_band_22"})

REST_CORNER = {
    "enter": "scene_ro2_rest_enter",
    "first": REST_FIRST,
    "second": REST_SECOND,
    "scenes": {"scene_ro2_rest_enter", *(f"scene_ro2_rest_{number}" for number in range(1, 14))},
    "first_results": {f"scene_ro2_rest_{number}" for number in range(1, 7)},
    "reuse_choice": "choice_ro2_rest_7",
    "reuse_scene": "scene_ro2_rest_7",
    "reuse_bands": REST_REUSE_BANDS,
}

# The choices of the scout scene in the topic table.
# PRTS 事件节点 describes the return reward. Its amounts are local and stand in `scout.return`.
EXPEDITION = {
    "enter": "scene_ro2_expedition_enter", "talent": "rogue_2_outbuff_4",
    "depart": "choice_ro2_expedition_1", "stay": ("choice_ro2_expedition_2", "rogue_2_population", 3),
    "scenes": ("scene_ro2_expedition_enter", "scene_ro2_expedition_1", "scene_ro2_expedition_2"),
    "return_fixed": (),
}


# V079 choice amounts and PRTS rarity tiers for 风雨际会. See N-N12 for scene pairings.
# Curses count as low for result scenes.
MIZUKI = "choice_ro2_sacrifice_"
MIZUKI_MID = (offer(5, MIZUKI, relic("mid")), offer(6, MIZUKI, relic("mid")))
MIZUKI_HIGH = (offer(3, MIZUKI, relic("high")), offer(4, MIZUKI, relic("high")))
SACRIFICE_EVENTS = {
    "scene_ro2_sacrifice_enter": {
        "talent": "rogue_2_outbuff_3", "pay": MIZUKI + "1",
        "enter": {MIZUKI + "2": (item("rogue_2_hp", 4),)},
        "tiers": {
            "low": ("scene_ro2_sacrifice_2", MIZUKI_MID), "mid": ("scene_ro2_sacrifice_2", MIZUKI_MID),
            "high": ("scene_ro2_sacrifice_1", MIZUKI_HIGH),
        },
        "swaps": {},
        "scenes": tuple(f"scene_ro2_sacrifice_{number}" for number in range(1, 6)),
    },
}


# PRTS 事件一览 (消失的习俗): the first option is rare and the third needs a 物尽其用 squad.
WISH = Wish(
    enter="scene_ro2_wish_enter",
    result="scene_ro2_wish_1",
    options=("choice_ro2_wish_1", "choice_ro2_wish_2", "choice_ro2_wish_4"),
    rare_option="choice_ro2_wish_1",
    relic_gates={"choice_ro2_wish_4": frozenset(f"rogue_2_band_{number}" for number in range(15, 19))},
    dice=WishDice(group="rogue_2_dicegroup_8", reroll_talent="rogue_2_outbuff_45"),
)


NODES = NodeData(
    rest=REST_CORNER,
    expedition=EXPEDITION,
    incidents={**INCIDENTS, **EVENTS, **ENTERTAINMENTS},
    incident_exchange=IncidentExchange(
        choice_prefix="choice_ro2_exchange_",
        trades=MIZUKI_EXCHANGE,
        groups=MIZUKI_EXCHANGE_GROUPS,
        exit_choice=MIZUKI_EXCHANGE_EXIT,
    ),
    sacrifice=Sacrifice(events=SACRIFICE_EVENTS),
    wish=WISH,
)
