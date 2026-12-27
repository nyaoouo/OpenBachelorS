"""rogue_3 探索者的银凇止境: the 命运所指 of each 访谈对象 (month squads).

Amounts from the choice descriptions of the topic table; floors, places and results from PRTS 探索者档案 and 事件一览.
"""
from random import Random

from ...run_economy import economy
from ..event_battle import NODE_BATTLE
from ..game import RUN_PROGRESS
from ..incident import IncidentNodes
from ..incident_events import ALL, option
from ..month_team import MONTH_TEAM
from ..nodes import register_host, register_node_content
from ..route import STORY, end_column, insert_cell, put_scene


KIND = "STORY"
# squad: (scene, floor, number of the column opened for it)
PLACES = {
    "month_team_1": ("scene_ro3_month1_enter", 3, 2),
    "month_team_2": ("scene_ro3_month2_enter", 4, 4),
    "month_team_3": ("scene_ro3_month3_enter", 4, 2),
    "month_team_4": ("scene_ro3_month4_enter", 3, 2),
    "month_team_5": ("scene_ro3_month5_enter", 1, 2),
    "month_team_6": ("scene_ro3_month6_enter", 4, 2),
    "month_team_7": ("scene_ro3_month7_enter", 3, 2),
    "month_team_8": ("scene_ro3_month8_enter", 4, 2),
}

GOLD, LIFE, HOPE = "rogue_3_gold", "rogue_3_hp", "rogue_3_population"
VISION, SHIELD, PURIFY = "rogue_3_vision", "rogue_3_shield", "rogue_3_chaos_purify"
HAMMER = "rogue_3_relic_explore_6"
_NO_VISION = ("vision=", 0)
# 拿走广告 in 特里蒙旅行社特派团
_FLYER = ("chosen", "choice_ro3_relic1_6")

_CLEAR_COLLAPSE = "choice_ro3_month2_1"
_SAMPLE = "choice_ro3_month6_2"
_DESCENTS = ("choice_ro3_month6_1", "choice_ro3_month6_15", "choice_ro3_month6_16")
_OVERHEATED, _DUG_UP = "scene_ro3_month6_7", "scene_ro3_month6_8"
# result of a descent: its options, of which one shows, and the options after the overheating, of which one shows
_RESULTS = {
    "scene_ro3_month6_3": (
        (option("choice_ro3_month6_4"), option("choice_ro3_month6_5")),
        (option("choice_ro3_month6_7"), option("choice_ro3_month6_6")),
    ),
    "scene_ro3_month6_4": (
        (option("choice_ro3_month6_17", ((GOLD, 3),)), option("choice_ro3_month6_18", ((GOLD, 3),))),
        (option("choice_ro3_month6_9"), option("choice_ro3_month6_12")),
    ),
    "scene_ro3_month6_5": (
        (option("choice_ro3_month6_19", ((LIFE, 1),)), option("choice_ro3_month6_20", ((LIFE, 1),))),
        (option("choice_ro3_month6_10"), option("choice_ro3_month6_13")),
    ),
    "scene_ro3_month6_6": (
        (option("choice_ro3_month6_21", ((HOPE, 1),)), option("choice_ro3_month6_22", ((HOPE, 1),))),
        (option("choice_ro3_month6_11"), option("choice_ro3_month6_14")),
    ),
}

# Rows for the engine of 不期而遇; without floors that engine never places them itself.
TALKS = {
    "scene_ro3_month1_enter": {
        "floors": (),
        "scenes": {"scene_ro3_month1_enter": (
            option("choice_ro3_month1_1", ((LIFE, ALL), (HOPE, 3), ("rogue_3_upgrade_ticket_all", 1))),
            option("choice_ro3_month1_2", (("rogue_3_hpmax", 3),)),
            option("choice_ro3_month1_3", ((HOPE, 3),)),
            option("choice_ro3_month1_4", (("rogue_3_squad_capacity", 1),)),
        )},
    },
    "scene_ro3_month2_enter": {
        "floors": (),
        "scenes": {
            "scene_ro3_month2_enter": (
                option(_CLEAR_COLLAPSE), option("choice_ro3_month2_2"), option("choice_ro3_month2_3"),
            ),
            "scene_ro3_month2_3": (
                option("choice_ro3_month2_4", (("pool_relic", 1),), (("rogue_3_chaos", 3),)),
                option("choice_ro3_month2_5", (("pool_relic", 1),), gate=("vision>", 5)),
                option("choice_ro3_month2_6"),
            ),
        },
    },
    "scene_ro3_month3_enter": {
        "floors": (),
        "scenes": {
            "scene_ro3_month3_enter": (
                option("choice_ro3_month3_4"), option("choice_ro3_month3_3", costs=((LIFE, 3),)),
                option("choice_ro3_month3_2", ((LIFE, 5), (SHIELD, 10))),
            ),
            "scene_ro3_month3_1": (option("choice_ro3_month3_5"),),
            "scene_ro3_month3_3": (option("choice_ro3_month3_1"),),
        },
        "battle": {
            "choice_ro3_month3_1": tuple(f"ro3_e_4_{number}" for number in range(1, 8)),
            "choice_ro3_month3_5": tuple(f"ro3_e_5_{number}" for number in range(1, 8)),
        },
    },
    # The table keeps the text of a gate at choice_ro3_month4_3; PRTS shows it without one.
    "scene_ro3_month4_enter": {
        "floors": (),
        "scenes": {"scene_ro3_month4_enter": (
            option("choice_ro3_month4_1", (("rogue_3_relic_fight_8", 1),)),
            option("choice_ro3_month4_2", (("rogue_3_relic_fight_9", 1),)),
            option("choice_ro3_month4_3", (("pool_rare_relic", 1),)),
            option("choice_ro3_month4_4"),
        )},
    },
    "scene_ro3_month5_enter": {
        "floors": (),
        "scenes": {"scene_ro3_month5_enter": (
            option("choice_ro3_month5_1", (("pool_all_totem", 1),)),
            option("choice_ro3_month5_2", (("pool_rare_totem", 2),)),
        )},
    },
    "scene_ro3_month6_enter": {
        "floors": (),
        "scenes": {
            "scene_ro3_month6_enter": (
                option("choice_ro3_month6_1", gate=("vision>", 0)), option(_SAMPLE, gate=_NO_VISION),
                option("choice_ro3_month6_3"), option("choice_ro3_month6_23", (("pool_relic", 1),)),
            ),
            "scene_ro3_month6_9": (
                option("choice_ro3_month6_15", costs=((VISION, 1),), gate=("vision>", 0)),
                option("choice_ro3_month6_3"),
            ),
            "scene_ro3_month6_10": (option("choice_ro3_month6_16"),),
        },
    },
    "scene_ro3_month7_enter": {
        "floors": (),
        "scenes": {"scene_ro3_month7_enter": (
            option("choice_ro3_month7_1"),
            option("choice_ro3_month7_2", (("rogue_3_recruit_ticket_all", 1),)),
            option("choice_ro3_month7_3", ((HOPE, 2), ("rogue_3_recruit_ticket_all", 1)), gate=("vision>", 3)),
            option("choice_ro3_month7_4", ((HOPE, 2), ("rogue_3_recruit_ticket_all_discount", 1))),
        )},
    },
    "scene_ro3_month8_enter": {
        "floors": (),
        "scenes": {"scene_ro3_month8_enter": (
            option("choice_ro3_month8_1", (("pool_small_relic", 1),)),
            option("choice_ro3_month8_2", (("pool_relic", 2),), gate=_FLYER),
            option("choice_ro3_month8_3", (("pool_relic", 2),), ((HAMMER, 1),), gate=("relic", HAMMER)),
            option("choice_ro3_month8_4", ((SHIELD, 5), (HOPE, 8), (GOLD, 20))),
        )},
    },
}


class TalkNodes(IncidentNodes):
    """STORY content of the month squads; place_talk puts the node on its floor."""

    kind = KIND
    bucket = "talkNodes"

    def room(self, route, floor):
        return 0

    def place(self, route, zone, floor):
        return []

    def draws(self, route, purpose, tries):
        return Random(f"{route.procedural_seed()}:talk-{purpose}:{route.node_record_key()}:{tries}")

    def descend(self, route, tries):
        """The scene which descent number `tries` of this visit leads to."""
        weights = economy("talk.descent_weights")
        return self.draws(route, "descent", tries).choices(list(weights), list(weights.values()))[0]

    def options(self, route, scene_id, record):
        tries = record["tries"] if "tries" in record else 0
        if scene_id in _RESULTS:
            again, overheated = _RESULTS[scene_id][0]
            works = self.draws(route, "device", tries).random() < economy("talk.device_chance")
            return (again if works else overheated,)
        if scene_id == _OVERHEATED:
            found, nothing = _RESULTS[self.descend(route, tries - 1)][1]
            lucky = self.draws(route, "find", tries).random() < economy("talk.find_chance")
            return (found if lucky else nothing,)
        if scene_id == _DUG_UP:
            # The page shows the relic before it is taken.
            key = f"{route.procedural_seed()}:talk-relic:{route.node_record_key()}:{tries}:0"
            relic = route.resolve_node_pool("pool_relic", key)
            return (option("choice_ro3_month6_8", ((relic, 1),)),)
        return super().options(route, scene_id, record)

    def gate_open(self, route, gate):
        if gate == _NO_VISION:
            return not super().gate_open(route, ("vision>", 0))
        if gate is not None and gate[0] == "chosen":
            facts = route.player_data.extra_save.save_obj[RUN_PROGRESS].get("facts", ())
            return any(fact["kind"] == "choice_resolve" and fact["choiceId"] == gate[1] for fact in facts)
        return super().gate_open(route, gate)

    def outcome(self, route, scene_id, choice_id, record):
        if choice_id in _DESCENTS:
            return {"next": self.descend(route, record["tries"] if "tries" in record else 0)}
        if choice_id == _SAMPLE:
            return {"rewards": ((GOLD, economy("talk.sampling_gold")),)}
        if choice_id == _CLEAR_COLLAPSE and (value := route.player_data["rlv2"]["current"]["module"]["chaos"]["value"]):
            return {"rewards": ((PURIFY, value),)}
        return super().outcome(route, scene_id, choice_id, record)

    def chosen(self, route, record, scene_id, choice_id):
        follow = super().chosen(route, record, scene_id, choice_id)
        if follow is not None and follow["type"] == NODE_BATTLE:
            node = route.get_current_node()
            node["type"] = route.get_node_type_int(route.theme_id, route.NodeType.ELITE_BATTLE)
            del node["realContent"]
        return follow


register_node_content(KIND, TalkNodes())


def place_talk(run, zone, floor):
    """Open a column for the 命运所指 of the squad on its floor; every way leads through it."""
    game = run.player_data["rlv2"]["current"]["game"]
    if game["mode"] != MONTH_TEAM or game["predefined"] not in PLACES:
        return
    scene, own_floor, column = PLACES[game["predefined"]]
    if floor != own_floor:
        return
    boss_type = run.get_node_type_int(run.theme_id, run.NodeType.BOSS_BATTLE)
    node = insert_cell(zone["nodes"], run.get_node_idx, min(column, end_column(zone["nodes"], boss_type)))
    put_scene(node, STORY, scene)
    register_host(run.player_data.extra_save.save_obj[RUN_PROGRESS], zone["index"], node["index"], KIND)
