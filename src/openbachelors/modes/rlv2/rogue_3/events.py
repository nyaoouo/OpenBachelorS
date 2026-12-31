"""rogue_3 探索者的银凇止境: its 不期而遇 events, and what their random rewards draw from."""
from random import Random

from ...run_economy import economy
from ..game import RUN_PROGRESS, roguelike_theme
from ..incident import IncidentNodes
from ..incident_events import ALL, option
from ..items import available_run_relics
from ..nodes import register_season_content
from ..relic_draw import draw_relics
from ..sacrifice import collapse_level
from .rules import THEME, totem_definitions
from .totem_buff import supported_pool


_DOUBLE_TICKETS = tuple(f"rogue_3_recruit_ticket_double_{number}" for number in range(1, 5))
# The relic pools of the events: the rarity each is limited to.
_RELIC_POOLS = {"pool_relic": None, "pool_small_relic": "NORMAL", "pool_rare_relic": "SUPER_RARE"}
# The 密文板 pools of the events, in the same form.
_TOTEM_POOLS = {"pool_all_totem": None, "pool_rare_totem": "RARE"}

_NO_VISION = ("vision=", 0)
# 拿走广告 in 特里蒙旅行社特派团
FLYER = ("chosen", "choice_ro3_relic1_6")

# PRTS: only in 深埋迷境; a floor of the map never draws them.
MAZE_EVENTS = (
    "scene_ro3_pick1_enter", "scene_ro3_pick2_enter", "scene_ro3_res2a_enter", "scene_ro3_res3a_enter",
    "scene_ro3_res5a_enter",
)


class _ExplainedResult:
    """解释情况 of 黑色足迹 in the form of an event row's outcomes; its amount is read at each draw."""

    def __iter__(self):
        yield 1, {"rewards": (("rogue_3_hpmax", economy("event.explained_max_life")),)}


INCIDENTS = {
    "scene_ro3_res1_enter": {
        "floors": (1, 2, 3, 4, 5, 6, 7),
        "scenes": {"scene_ro3_res1_enter": (
            option("choice_ro3_res1_1", (("rogue_3_gold", 4),)),
            option("choice_ro3_res1_2", (("rogue_3_population", 2),)),
        )},
    },
    "scene_ro3_res2_enter": {
        "floors": (1, 2, 3, 4, 5, 6, 7),
        "scenes": {"scene_ro3_res2_enter": (
            option("choice_ro3_res2_1", (("rogue_3_vision", 1),)),
            option("choice_ro3_res2_2", (("rogue_3_shield", 3),)),
        )},
    },
    "scene_ro3_res3_enter": {
        "floors": (1, 2, 3, 4, 5, 6, 7),
        "scenes": {"scene_ro3_res3_enter": (
            option("choice_ro3_res3_1", (("rogue_3_hp", 3),)),
            option("choice_ro3_res3_2", (("rogue_3_hpmax", 3),), gate=("vision>", 3)),
        )},
    },
    "scene_ro3_res4_enter": {
        "floors": (1, 2, 3, 4, 5, 6, 7),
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
        "floors": (1, 2, 3, 4, 5, 6, 7),
        "scenes": {"scene_ro3_spring_enter": (option("choice_ro3_spring_1", (("rogue_3_hp", ALL),)),)},
    },
    "scene_ro3_height_enter": {
        "floors": (1, 2, 3, 4, 5, 6, 7),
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
    "scene_ro3_res5_enter": {
        "floors": (2, 3, 4, 5, 6, 7),
        "scenes": {
            "scene_ro3_res5_enter": (
                option("choice_ro3_res5_1", (("rogue_3_gold", 5),), (("rogue_3_chaos", 1),)),
                option("choice_ro3_res5_2"),
                option("choice_ro3_res5_3"),
            ),
            "scene_ro3_res5_3": (
                option("choice_ro3_res5_4", (("pool_relic", 1),), (("rogue_3_chaos", 3),)),
                option("choice_ro3_res5_5", (("pool_relic", 1),), gate=("vision>", 5)),
                option("choice_ro3_res5_6"),
            ),
        },
    },
    "scene_ro3_rec1_enter": {
        "floors": (2, 3),
        "scenes": {"scene_ro3_rec1_enter": (
            option("choice_ro3_rec1_1", (("pool_double_ticket", 1),), (("rogue_3_gold", 2),)),
            option(
                "choice_ro3_rec1_2", (("rogue_3_recruit_ticket_all", 1),), (("rogue_3_gold", 4),),
                gate=("vision>", 2),
            ),
            option("choice_ro3_rec1_3"),
        )},
    },
    "scene_ro3_rec2_enter": {
        "floors": (4, 5, 6, 7),
        "scenes": {"scene_ro3_rec2_enter": (
            option("choice_ro3_rec2_1"),
            option("choice_ro3_rec2_2", (("rogue_3_recruit_ticket_all", 1),)),
            option(
                "choice_ro3_rec2_3", (("rogue_3_population", 2), ("rogue_3_recruit_ticket_all", 1)),
                gate=("vision>", 3),
            ),
        )},
    },
    "scene_ro3_relic1_enter": {
        "floors": (3,),
        "scenes": {
            "scene_ro3_relic1_enter": (
                option("choice_ro3_relic1_1", (("pool_relic", 1),)),
                option("choice_ro3_relic1_2", (("pool_relic", 1),)),
                option("choice_ro3_relic1_3", (("rogue_3_gold", 6),), gate=_NO_VISION),
                option("choice_ro3_relic1_6"),
            ),
            "scene_ro3_relic1_1": (
                option("choice_ro3_relic1_4", (("pool_relic", 1),)),
                option("choice_ro3_relic1_5", (("pool_relic", 1),)),
            ),
        },
    },
    "scene_ro3_relic2_enter": {
        "floors": (4, 5),
        "scenes": {"scene_ro3_relic2_enter": (
            option("choice_ro3_relic2_1", (("pool_small_relic", 1),)),
            option("choice_ro3_relic2_2", (("pool_relic", 2),), gate=FLYER),
            option(
                "choice_ro3_relic2_3", (("pool_relic", 2),), (("rogue_3_relic_explore_6", 1),),
                gate=("relic", "rogue_3_relic_explore_6"),
            ),
        )},
    },
    "scene_ro3_pick1_enter": {
        "floors": (),
        "scenes": {"scene_ro3_pick1_enter": (
            option("choice_ro3_pick1_1", (("rogue_3_relic_fight_6", 1),)),
            option("choice_ro3_pick1_3", (("rogue_3_relic_fight_7", 1),)),
            option("choice_ro3_pick1_4", (("rogue_3_gold", 7),), gate=("vision>", 3)),
            option("choice_ro3_pick1_2"),
        )},
    },
    "scene_ro3_pick2_enter": {
        "floors": (),
        "scenes": {"scene_ro3_pick2_enter": (
            option("choice_ro3_pick2_1", (("rogue_3_relic_fight_8", 1),)),
            option("choice_ro3_pick2_2", (("rogue_3_relic_fight_9", 1),)),
            option("choice_ro3_pick2_3", (("pool_rare_relic", 1),), gate=("vision>", 4)),
            option("choice_ro3_pick2_4"),
        )},
    },
    "scene_ro3_normal1_enter": {
        "floors": (1,),
        "scenes": {"scene_ro3_normal1_enter": (option("choice_ro3_normal1_1", (("pool_all_totem", 1),)),)},
    },
    "scene_ro3_normal3_enter": {
        "floors": (1, 2),
        "scenes": {"scene_ro3_normal3_enter": (
            option("choice_ro3_normal3_1", (("rogue_3_gold", 3),), (("rogue_3_chaos", 1),)),
            option("choice_ro3_normal3_2", (("pool_all_totem", 1),), (("rogue_3_chaos", 2),)),
            option("choice_ro3_normal3_3", (("rogue_3_chaos_purify", 2),)),
        )},
    },
    "scene_ro3_res2a_enter": {
        "floors": (),
        "scenes": {
            "scene_ro3_res2a_enter": (
                option("choice_ro3_res2a_1", (("rogue_3_hpmax", 3),), (("rogue_3_vision", 1),), gate=("vision>", 0)),
                option("choice_ro3_res2a_2", costs=(("rogue_3_hp", 3),), gate=_NO_VISION),
                option("choice_ro3_res2a_3"),
            ),
            "scene_ro3_res2a_1": (option("choice_ro3_res2a_4", (("pool_relic", 1),)),),
            "scene_ro3_res2a_2": (option("choice_ro3_res2a_5", (("pool_relic", 1),)),),
        },
        "outcomes": {
            "choice_ro3_res2a_2": ((1, {"next": "scene_ro3_res2a_1"}), (1, {"next": "scene_ro3_res2a_2"})),
        },
    },
    # The battle is one of the emergency battles of floor IV (PRTS).
    "scene_ro3_res3a_enter": {
        "floors": (),
        "scenes": {
            "scene_ro3_res3a_enter": (
                option("choice_ro3_res3a_6"),
                option("choice_ro3_res3a_4", gate=("met", "scene_ro3_height_enter")),
                option("choice_ro3_res3a_2", gate=_NO_VISION),
                option("choice_ro3_res3a_3", costs=(("rogue_3_hp", 3),)),
            ),
            "scene_ro3_res3a_1": (option("choice_ro3_res3a_5", (("rogue_3_hp", 3),)),),
            "scene_ro3_res3a_4": (option("choice_ro3_res3a_1"),),
        },
        "outcomes": {"choice_ro3_res3a_2": _ExplainedResult()},
        "battle": {"choice_ro3_res3a_1": tuple(f"ro3_e_4_{number}" for number in range(1, 8))},
    },
    "scene_ro3_res5a_enter": {
        "floors": (),
        "scenes": {"scene_ro3_res5a_enter": (
            option("choice_ro3_res5a_1", (("rogue_3_hp", 4),), (("rogue_3_population", 3),)),
            option(
                "choice_ro3_res5a_2", (("pool_relic", 1),), (("rogue_3_relic_explore_6", 1),),
                gate=("relic", "rogue_3_relic_explore_6"),
            ),
            option("choice_ro3_res5a_3", costs=(("rogue_3_chaos", 4),)),
        )},
    },
    "scene_ro3_bat1_enter": {
        "floors": (1,),
        "scenes": {
            "scene_ro3_bat1_enter": (
                option("choice_ro3_bat1_1"),
                option("choice_ro3_bat1_2", (("rogue_3_shield", 2),), (("rogue_3_gold", 5),)),
                option("choice_ro3_bat1_3"),
            ),
            "scene_ro3_bat1_1": (option("choice_ro3_bat1_4"),),
        },
        "battle": {"choice_ro3_bat1_4": "ro3_t_1"},
    },
    "scene_ro3_bat2_enter": {
        "floors": (2, 3),
        "scenes": {
            "scene_ro3_bat2_enter": (
                option("choice_ro3_bat2_1"),
                option("choice_ro3_bat2_2", (("rogue_3_gold", 7),), gate=("vision>", 3)),
                option("choice_ro3_bat2_3"),
            ),
            "scene_ro3_bat2_1": (option("choice_ro3_bat2_4"),),
        },
        "battle": {"choice_ro3_bat2_4": "ro3_t_2"},
    },
    "scene_ro3_bat3_enter": {
        "floors": (3, 4),
        "scenes": {
            "scene_ro3_bat3_enter": (
                option("choice_ro3_bat3_1"),
                option(
                    "choice_ro3_bat3_2", (("rogue_3_population", 3),), (("rogue_3_hp", 3),), gate=("vision>", 1),
                ),
                option("choice_ro3_bat3_3"),
            ),
            "scene_ro3_bat3_1": (option("choice_ro3_bat3_4"),),
        },
        "battle": {"choice_ro3_bat3_4": "ro3_t_3"},
    },
    "scene_ro3_bat4_enter": {
        "floors": (5, 6, 7),
        "scenes": {
            "scene_ro3_bat4_enter": (
                option("choice_ro3_bat4_1"),
                option("choice_ro3_bat4_2", (("pool_relic", 1),), gate=("collapse>=", 3)),
                option("choice_ro3_bat4_3"),
            ),
            "scene_ro3_bat4_1": (option("choice_ro3_bat4_4"),),
        },
        "battle": {"choice_ro3_bat4_4": "ro3_t_4"},
    },
    "scene_ro3_bat5_enter": {
        "floors": (3, 4),
        "scenes": {
            "scene_ro3_bat5_enter": (
                option("choice_ro3_bat5_1", costs=(("rogue_3_hp", 3),)),
                option("choice_ro3_bat5_2", gate=("vision>", 1)),
                option("choice_ro3_bat5_3"),
            ),
            "scene_ro3_bat5_1": (option("choice_ro3_bat5_4"), option("choice_ro3_bat5_5")),
        },
        "battle": {"choice_ro3_bat5_4": "ro3_ev_1"},
    },
    "scene_ro3_bat6_enter": {
        "floors": (3, 4),
        "scenes": {
            "scene_ro3_bat6_enter": (
                option("choice_ro3_bat6_1"),
                option("choice_ro3_bat6_2", (("pool_rare_totem", 1),), (("rogue_3_gold", 12),)),
                option("choice_ro3_bat6_3"),
            ),
            "scene_ro3_bat6_1": (option("choice_ro3_bat6_4"),),
        },
        "battle": {"choice_ro3_bat6_4": "ro3_ev_2"},
    },
    "scene_ro3_bat7_enter": {
        "floors": (4, 5),
        "scenes": {
            "scene_ro3_bat7_enter": (
                option("choice_ro3_bat7_1"),
                option(
                    "choice_ro3_bat7_2", (("rogue_3_gold", 6), ("rogue_3_population", 3)), gate=("vision>", 5),
                ),
                option("choice_ro3_bat7_3"),
            ),
            "scene_ro3_bat7_1": (option("choice_ro3_bat7_4"),),
        },
        "battle": {"choice_ro3_bat7_4": "ro3_ev_3"},
    },
    "scene_ro3_bat8_enter": {
        "floors": (5, 6, 7),
        "scenes": {
            "scene_ro3_bat8_enter": (option("choice_ro3_bat8_1"), option("choice_ro3_bat8_2")),
            "scene_ro3_bat8_1": (option("choice_ro3_bat8_3"),),
        },
        "battle": {"choice_ro3_bat8_3": "ro3_ev_4"},
    },
    "scene_ro3_bat9_enter": {
        "floors": (5, 6, 7),
        "scenes": {
            "scene_ro3_bat9_enter": (
                option("choice_ro3_bat9_1", (("rogue_3_shield", 1),)),
                option("choice_ro3_bat9_2", (("rogue_3_shield", 3),), gate=("vision>", 3)),
                option("choice_ro3_bat9_3"),
            ),
            "scene_ro3_bat9_1": (option("choice_ro3_bat9_4"),),
            "scene_ro3_bat9_3": (option("choice_ro3_bat9_5"),),
        },
        "battle": {"choice_ro3_bat9_4": "ro3_ev_5", "choice_ro3_bat9_5": "ro3_ev_5"},
    },
}


class SamiIncidents(IncidentNodes):
    """The events of a rogue_3 run."""

    def enter_scene(self, route, rng):
        """A node which 密文板 turn into an event gets one of its floor while one is left."""
        if self.content(route) is None:
            return None
        floor = route.logical_floor(route.player_data["rlv2"]["current"]["player"]["cursor"]["zone"])
        pool = self.candidates(route, floor)
        return rng.choice(pool) if pool else super().enter_scene(route, rng)

    def gate_open(self, route, gate):
        if gate == FLYER:
            facts = route.player_data.extra_save.save_obj[RUN_PROGRESS].get("facts", ())
            return any(fact["kind"] == "choice_resolve" and fact["choiceId"] == gate[1] for fact in facts)
        if gate is not None and gate[0] == "collapse>=":
            return collapse_level(route.player_data["rlv2"]["current"]) >= gate[1]
        return super().gate_open(route, gate)


register_season_content(THEME, "INCIDENT", SamiIncidents())


def resolve_event_pool(run, pool_id, key):
    """The item a pool id of an event row stands for; `key` ends with the number of the draw."""
    theme = roguelike_theme(run.theme_id)
    if pool_id in _TOTEM_POOLS:
        rarity = _TOTEM_POOLS[pool_id]
        pool = supported_pool(theme, totem_definitions())
        return Random(key).choice([
            item_id for item_id in pool if rarity is None or theme["items"][item_id]["rarity"] == rarity
        ])
    if pool_id == "pool_double_ticket":
        return Random(key).choice(_DOUBLE_TICKETS)
    if pool_id not in _RELIC_POOLS and pool_id != "pool_battle_only":
        return pool_id
    current = run.player_data["rlv2"]["current"]
    relics = available_run_relics(theme, current["inventory"], grade=current["game"]["modeGrade"])
    if pool_id == "pool_battle_only":
        # 斗争之物 in the archive, including inherited battle relics.
        archive = theme["archiveComp"]["relic"]["relic"]
        pool = [relic for relic in relics if relic[0] in archive and archive[relic[0]]["relicGroupId"] == 3]
        if not pool:
            return None
    else:
        rarity = _RELIC_POOLS[pool_id]
        pool = [relic for relic in relics if rarity is None or relic[1] == rarity]
    # One order per option, so that two draws of it differ.
    base, number = key.rsplit(":", 1)
    return draw_relics(Random(base), pool, len(pool), economy("event.relic_rarity"))[int(number)][0]
