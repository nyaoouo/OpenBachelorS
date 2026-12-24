"""rogue_4 萨卡兹的无终奇语: hosted nodes."""
from ..base import NodeData, Sacrifice, Wish
from ..sacrifice import item, offer, relic
from ..incident_events import WISH_POOL, option
from ..game import opening_roguelike_theme
from ..route import theme_module


INCIDENTS = {
    "scene_ro4_res1_enter": {
        "floors": (2, 3),
        "scenes": {"scene_ro4_res1_enter": (
            option("choice_ro4_res1_1", (("rogue_4_gold", 4),)),
            option("choice_ro4_res1_2", (("rogue_4_population", 2),)),
            option(
                "choice_ro4_res1_3", (("rogue_4_gold", 4), ("rogue_4_population", 2)),
                gate=("relic", "rogue_4_relic_explore_2"),
            ),
        )},
    },
    "scene_ro4_res2_enter": {
        "floors": (2, 3),
        "scenes": {"scene_ro4_res2_enter": (
            option("choice_ro4_res2_1", (("rogue_4_population", 2),)),
            option("choice_ro4_res2_2", (("rogue_4_population", 3),), gate=("relic", "rogue_4_relic_explore_2")),
        )},
    },
    "scene_ro4_res3_enter": {
        "floors": (3, 4),
        "scenes": {"scene_ro4_res3_enter": (
            option("choice_ro4_res3_1", (("rogue_4_hp", 4),)),
            option("choice_ro4_res3_2", (("rogue_4_hpmax", 4),), gate=("relic", "rogue_4_relic_explore_2")),
            option("choice_ro4_res3_3"),
        )},
    },
    "scene_ro4_res4_enter": {
        "floors": (2, 3, 4),
        "scenes": {"scene_ro4_res4_enter": (
            option("choice_ro4_res4_1", ((WISH_POOL, 1),)),
            option("choice_ro4_res4_2", ((WISH_POOL, 2),)),
            option("choice_ro4_res4_3"),
        )},
    },
    "scene_ro4_res5_enter": {
        "floors": (2, 3, 4, 5),
        "scenes": {"scene_ro4_res5_enter": (
            option("choice_ro4_res5_1", (("rogue_4_fragment_I_1", 3),)),
            option("choice_ro4_res5_2", (("rogue_4_fragment_I_1", 5),), gate=("relic", "rogue_4_relic_explore_2")),
        )},
    },
    "scene_ro4_normal2_enter": {
        "floors": (2, 3),
        "scenes": {"scene_ro4_normal2_enter": (
            option("choice_ro4_normal2_1", ((WISH_POOL, 1),)),
            option("choice_ro4_normal2_2"),
        )},
    },
    "scene_ro4_normal3_enter": {
        "floors": (3, 4),
        "scenes": {"scene_ro4_normal3_enter": (
            option("choice_ro4_normal3_1", (("rogue_4_squad_capacity", 1),)),
            option("choice_ro4_normal3_2", (("rogue_4_gold", 5),)),
            option("choice_ro4_normal3_3"),
        )},
    },
    "scene_ro4_normal7_enter": {
        "floors": (3,),
        "scenes": {"scene_ro4_normal7_enter": (
            option("choice_ro4_normal7_1", (("rogue_4_population", 5),)),
            option("choice_ro4_normal7_2", (("rogue_4_population", 2),)),
        )},
    },
}


# Counts come from the choice descriptions in the topic table.
# The option list is PRTS 事件一览 (安全的角落), version 1 of this scene.
REST_FIRST = {
    "choice_ro4_rest1_1": ("rogue_4_hpmax", 3),
    "choice_ro4_rest1_2": ("rogue_4_upgrade_ticket_all", 1),
    "choice_ro4_rest1_3": ("rogue_4_population", 3),
    "choice_ro4_rest1_4": ("rogue_4_squad_capacity", 1),
    "choice_ro4_rest1_7": ("rogue_4_fragment_I_1", 2),
    "choice_ro4_rest1_9": ("rogue_4_max_weight", 2),
}

REST_CORNER = {
    "enter": "scene_ro4_rest1_enter",
    "count": 3,
    "free": True,
    "first": REST_FIRST,
    "scenes": {"scene_ro4_rest1_enter", *(f"scene_ro4_rest1_{number}" for number in (1, 2, 3, 4, 7, 9))},
}

# The choices of the scout scene in the topic table.
# PRTS 事件节点 describes the return reward as 思绪 (O4).
EXPEDITION = {
    "enter": "scene_ro4_scout_enter", "talent": "rogue_4_outbuff_8",
    "depart": "choice_ro4_scout_1", "stay": ("choice_ro4_scout_2", "rogue_4_population", 2),
    "scenes": ("scene_ro4_scout_enter", "scene_ro4_scout_1", "scene_ro4_scout_2"),
    "return_fixed": (),
    # The scout can bring back one additional idea with this talent.
    "thought_return": ("rogue_4_outbuff_23", ("rogue_4_fragment_I_1", 1)),
}


# V079 choice amounts and PRTS rarity tiers for 原初异途. See N-N12 for scene pairings.
SARKAZ = "choice_ro4_sacrifice1_"
SARKAZ_SWAPS = {
    "rogue_4_relic_explore_4": ("scene_ro4_sacrifice1_12", (offer(10, SARKAZ, relic("any"), relic("any")),)),
    "rogue_4_relic_explore_9": (
        "scene_ro4_sacrifice1_17", (offer(13, SARKAZ, item("rogue_4_population", 8), relic("any")),),
    ),
    "rogue_4_relic_explore_2": (
        "scene_ro4_sacrifice1_6", (offer(7, SARKAZ, item("rogue_4_relic_explore_3", 1)),),
    ),
    "rogue_4_relic_explore_3": (
        "scene_ro4_sacrifice1_6", (offer(8, SARKAZ, item("rogue_4_relic_explore_2", 1)),),
    ),
    "rogue_4_relic_explore_6": (
        "scene_ro4_sacrifice1_6", (
            offer(7, SARKAZ, item("rogue_4_relic_explore_3", 1)), offer(8, SARKAZ, item("rogue_4_relic_explore_2", 1)),
        ),
    ),
}
SACRIFICE_EVENTS = {
    "scene_ro4_sacrifice1_enter": {
        "talent": "rogue_4_outbuff_9", "pay": SARKAZ + "1", "enter": {SARKAZ + "3": ()},
        "tiers": {
            "low": ("scene_ro4_sacrifice1_1", (offer(4, SARKAZ, relic("low")),)),
            "mid": ("scene_ro4_sacrifice1_2", (offer(5, SARKAZ, relic("mid")),)),
            "high": ("scene_ro4_sacrifice1_3", (offer(6, SARKAZ, relic("high")),)),
        },
        "swaps": SARKAZ_SWAPS,
        "scenes": (
            "scene_ro4_sacrifice1_enter",
            *(f"scene_ro4_sacrifice1_{number}" for number in (1, 2, 3, 4, 6, 7, 8, 11, 12, 13, 17, 18)),
        ),
    },
}


CLOVER = "rogue_4_relic_legacy_55"
BELL = "rogue_4_relic_explore_5"
WISH = Wish(
    enter="scene_ro4_chest_enter",
    result="scene_ro4_chest_1",
    options=tuple(f"choice_ro4_chest_{number}" for number in range(1, 5)),
    floors=(4,),
    relic_gates={"choice_ro4_chest_2": frozenset((CLOVER,)), "choice_ro4_chest_3": frozenset((BELL,))},
)


NODES = NodeData(
    incidents=INCIDENTS, rest=REST_CORNER, expedition=EXPEDITION,
    sacrifice=Sacrifice(events=SACRIFICE_EVENTS, fixed_floors=(3,)),
    wish=WISH,
)


def thought_pool(kinds):
    """Plain fragments of the requested kinds for a Sarkaz incident or expedition."""
    items = opening_roguelike_theme("rogue_4")["items"]
    data = theme_module("rogue_4", "fragment")["fragmentData"]
    return sorted(key for key, entry in data if entry["type"] in kinds and items[key]["rarity"] == "NORMAL")
