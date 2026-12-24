"""rogue_3 探索者的银凇止境: hosted nodes."""
from ..base import NodeData, Sacrifice, Wish
from ..sacrifice import item, offer, relic, roll
from ..incident_events import ALL, option


INCIDENTS = {
    "scene_ro3_res1_enter": {
        "floors": (2, 3, 4, 5),
        "scenes": {"scene_ro3_res1_enter": (
            option("choice_ro3_res1_1", (("rogue_3_gold", 4),)),
            option("choice_ro3_res1_2", (("rogue_3_population", 2),)),
        )},
    },
    "scene_ro3_res2_enter": {
        "floors": (2, 3, 4, 5),
        "scenes": {"scene_ro3_res2_enter": (
            option("choice_ro3_res2_1", (("rogue_3_vision", 1),)),
            option("choice_ro3_res2_2", (("rogue_3_shield", 3),)),
        )},
    },
    "scene_ro3_res3_enter": {
        "floors": (2, 3, 4, 5),
        "scenes": {"scene_ro3_res3_enter": (
            option("choice_ro3_res3_1", (("rogue_3_hp", 3),)),
            option("choice_ro3_res3_2", (("rogue_3_hpmax", 3),), gate=("vision>", 3)),
        )},
    },
    "scene_ro3_res4_enter": {
        "floors": (2, 3, 4, 5),
        "scenes": {"scene_ro3_res4_enter": (
            option("choice_ro3_res4_1", (("rogue_3_population", 2),)),
            option("choice_ro3_res4_2", (("rogue_3_population", 4),), gate=("vision>", 4)),
            option(
                "choice_ro3_res4_3", (("rogue_3_population", 15),), (("rogue_3_relic_explore_6", 1),),
                gate=("relic", "rogue_3_relic_explore_6"),
            ),
        )},
    },
    "scene_ro3_spring_enter": {
        "floors": (2, 3, 4, 5),
        "scenes": {"scene_ro3_spring_enter": (option("choice_ro3_spring_1", (("rogue_3_hp", ALL),)),)},
    },
    "scene_ro3_height_enter": {
        "floors": (2, 3, 4, 5),
        "scenes": {"scene_ro3_height_enter": (
            option("choice_ro3_height_1", (("rogue_3_vision", 1),)),
            option("choice_ro3_height_2", (("rogue_3_vision", 2),), (("rogue_3_chaos", 3),)),
        )},
    },
    "scene_ro3_normal2_enter": {
        "floors": (1,),
        "scenes": {"scene_ro3_normal2_enter": (
            option("choice_ro3_normal2_1", (("rogue_3_hpmax", 1),)),
            option("choice_ro3_normal2_2", (("rogue_3_gold", 4),), (("rogue_3_hp", 1),)),
            option("choice_ro3_normal2_3"),
        )},
    },
}


# Counts come from the choice descriptions in the topic table.
# The option list is PRTS 事件一览 (安全的角落), version 1 of this scene.
# A pool token is resolved to one item when the scene is built (the route's resolve_node_pool).
SAMI_SIGIL_POOL = "pool_all_totem"
REST_FIRST = {
    "choice_ro3_rest1_1": ("rogue_3_hpmax", 3),
    "choice_ro3_rest1_2": ("rogue_3_upgrade_ticket_all", 1),
    "choice_ro3_rest1_3": ("rogue_3_population", 3),
    "choice_ro3_rest1_4": ("rogue_3_squad_capacity", 1),
    "choice_ro3_rest1_5": ("rogue_3_vision", 1),
    "choice_ro3_rest1_6": (SAMI_SIGIL_POOL, 1),
}

REST_CORNER = {
    "enter": "scene_ro3_rest1_enter",
    "count": 3,
    "free": True,
    "first": REST_FIRST,
    "scenes": {"scene_ro3_rest1_enter", *(f"scene_ro3_rest1_{number}" for number in range(1, 7))},
}

# The choices of the scout scene in the topic table.
# Extra table choices belong to the route.
# PRTS 事件节点 gives +1 抗干扰指数 on return.
EXPEDITION = {
    "enter": "scene_ro3_scout_enter", "talent": "rogue_3_outbuff_7",
    "depart": "choice_ro3_scout_1", "stay": ("choice_ro3_scout_2", "rogue_3_population", 2),
    "scenes": ("scene_ro3_scout_enter", "scene_ro3_scout_2", "scene_ro3_scout_3"),
    "return_fixed": (("rogue_3_vision", 1),),
}


# V079 choice amounts and PRTS rarity tiers for 低地市集 / 雪与木的笆篱. See N-N12 for scene pairings.
SAMI = "choice_ro3_sacrifice1_"
SAMI_A = "choice_ro3_sacrifice1a_"
SACRIFICE_EVENTS = {
    "scene_ro3_sacrifice1_enter": {
        "talent": "rogue_3_outbuff_5", "pay": SAMI + "1", "enter": {SAMI + "5": ()},
        "tiers": {
            "low": ("scene_ro3_sacrifice1_1", (
                offer(2, SAMI, relic("low")), offer(3, SAMI, item("rogue_3_hp", 4), gate="chaos"),
                offer(4, SAMI, item("rogue_3_gold", 6), gate="chaos"),
            )),
            "mid": ("scene_ro3_sacrifice1_2", (
                offer(6, SAMI, relic("mid")), offer(7, SAMI, item("rogue_3_hp", 6), gate="chaos"),
                offer(8, SAMI, item("rogue_3_gold", 8), gate="chaos"),
            )),
            "high": ("scene_ro3_sacrifice1_3", (
                offer(9, SAMI, relic("high")), offer(10, SAMI, item("rogue_3_hp", 8), gate="chaos"),
                offer(11, SAMI, item("rogue_3_gold", 12), gate="chaos"),
            )),
        },
        "swaps": {},
        "scenes": ("scene_ro3_sacrifice1_enter", *(f"scene_ro3_sacrifice1_{number}" for number in (1, 2, 3, 4, 5))),
    },
    "scene_ro3_sacrifice1a_enter": {
        "talent": "rogue_3_outbuff_5", "pay": SAMI_A + "1", "enter": {SAMI_A + "5": ()},
        "tiers": {
            "low": ("scene_ro3_sacrifice1a_1", (
                offer(2, SAMI_A, relic("low")),
                offer(3, SAMI_A, roll("rogue_3_hp", ((3, 1), (5, 1))), gate="chaos"),
                offer(4, SAMI_A, roll("rogue_3_gold", ((9, 7), (0, 3))), gate="chaos"),
            )),
            "mid": ("scene_ro3_sacrifice1a_2", (
                offer(6, SAMI_A, relic("mid")),
                offer(7, SAMI_A, roll("rogue_3_hp", ((4, 1), (8, 1))), gate="chaos"),
                offer(8, SAMI_A, roll("rogue_3_gold", ((16, 1), (0, 1))), gate="chaos"),
            )),
            "high": ("scene_ro3_sacrifice1a_3", (
                offer(9, SAMI_A, relic("high")),
                offer(10, SAMI_A, roll("rogue_3_hp", ((1, 1), (12, 1))), gate="chaos"),
                offer(11, SAMI_A, roll("rogue_3_gold", ((30, 15), (0, 85))), gate="chaos"),
            )),
        },
        "swaps": {},
        "scenes": (
            "scene_ro3_sacrifice1a_enter", *(f"scene_ro3_sacrifice1a_{number}" for number in (1, 2, 3, 4, 5)),
        ),
    },
}


CLOVER = "rogue_3_relic_legacy_60"
WISH = Wish(
    enter="scene_ro3_chest_enter",
    result="scene_ro3_chest_1",
    options=tuple(f"choice_ro3_chest_{number}" for number in range(1, 5)),
    floors=(2, 4),
    vision_gates={"choice_ro3_chest_2": 1, "choice_ro3_chest_3": 3},
    relic_gates={"choice_ro3_chest_4": frozenset((CLOVER,))},
)


NODES = NodeData(
    incidents=INCIDENTS, rest=REST_CORNER, expedition=EXPEDITION,
    sacrifice=Sacrifice(events=SACRIFICE_EVENTS, collapse_gate=3),
    wish=WISH,
)
