"""rogue_5 岁的界园志异: 不期而遇 events: their rows, conditions, offered 通宝, throws and pit bonus."""
from math import inf
from random import Random

from ...run_economy import economy
from ..battle_report import enemy_totals, report_stats
from ..game import RUN_PROGRESS, roguelike_theme
from ..incident import IncidentNodes, event_of
from ..incident_events import ALL, option
from ..nodes import register_season_content
from .coin_gain import ANY_RARITY, coin_pool, offered_coin, unlike_held
from .copper import coin_name, count_level, draw_event, throw_levels
from .masters import RADIAN
from .sky import RANDOM_RELIC, SMALL_RELIC, has_sky
from .sky_events import (
    EDICT_COIN, FIELD_COINS, FIGHT_COINS, GOLD, HOPE, KIT, LIFE, PAINTS, SEALS, SHIELD, TICKET, Outcomes, _coin,
    _swap_page, odds,
)


THEME = "rogue_5"
LOAN_TOKEN = "rogue_5_relic_richg_1"  # 鲍老板的凭证
TOKEN_COIN = "rogue_5_change_copper_R_06_a"  # 诡意代币
# 为崖作伥, whose enemies can fall into pits.
PIT_STAGES = ("ro5_t_10", "ro5_e_t_10")
# 海中来客: (a 花 thrown, the 厉 thrown, two or more alike) -> (scene, number of its sign).
SEA_ANSWERS = {
    (True, 0): (3, 3), (False, 0): (4, 4), (True, 1): (5, 5), (False, 1): (7, 52), (True, 2): (6, 6),
    (False, 2): (8, 53),
}


def _any_coin(name):
    return True


def _field_coin(name):
    return name in FIELD_COINS


def _fight_coin(name):
    return name.startswith(FIGHT_COINS) and name not in FIELD_COINS


def _seals():
    """集印: a first and a second character name one of nine 宝印."""
    rows = [(character, second) for character in (1, 2, 3) for second in SEALS[character]]
    return {
        "scene_ro5_double3_enter": tuple(option(f"choice_ro5_double3_{character}") for character in (1, 2, 3)),
        **{
            f"scene_ro5_double3_{character}": tuple(
                option(f"choice_ro5_double3_{second}") for second, _, _ in SEALS[character]
            ) for character in (1, 2, 3)
        },
        **{
            f"scene_ro5_double3_{scene}": (
                option(f"choice_ro5_double3_{take}", ((f"rogue_5_relic_custog_{number}", 1),)),
                option("choice_ro5_double3_11"),
            ) for number, (_, (_, scene, take)) in enumerate(rows, 1)
        },
    }


def _sip(found):
    """禳解: a further sip finds the next thing, or nothing and the start again."""
    return Outcomes(
        (f"scene_ro5_double6_{found}", "scene_ro5_double6_2"), lambda: odds(economy("sky.sip_chance")),
    )


# Floors and conditions from PRTS 事件一览, amounts and next scenes from the choice table. "when" keeps an event away
# from a run which cannot use it; "coins" maps a choice to the 通宝 drawn and shown for it.
EVENTS = {
    "scene_ro5_double2_enter": {
        "floors": (1, 2),
        "scenes": {"scene_ro5_double2_enter": (
            option("choice_ro5_double2_1", ((SHIELD, 2),)),
            option("choice_ro5_double2_2", (("rogue_5_recruit_ticket_temp_5_up", 1),), ((GOLD, 6),)),
            option("choice_ro5_double2_3"),
        )},
    },
    "scene_ro5_relic1_enter": {
        "floors": (1, 2, 3),
        "scenes": {"scene_ro5_relic1_enter": (
            option("choice_ro5_relic1_1", ((SMALL_RELIC, 1),), ((GOLD, 4),)),
            option("choice_ro5_relic1_3", ((SMALL_RELIC, 3),), ((GOLD, 15),)),
            option("choice_ro5_relic1_2"),
        )},
    },
    "scene_ro5_res4_enter": {
        "floors": (2, 3, 4, 5), "when": ("sky", True),
        "scenes": {"scene_ro5_res4_enter": (
            option("choice_ro5_res4_1", (("rogue_5_feature_ap_res4_1", 1),)),
            option("choice_ro5_res4_3", (("rogue_5_feature_ap_res4_2", 1),), ((LIFE, 5),)),
            option("choice_ro5_res4_2"),
        )},
    },
    # 孤钓: the scene behind a bait enters 岁兽残识.
    "scene_ro5_res5a_enter": {
        "floors": (3, 4, 5), "when": ("sky", True),
        "scenes": {
            "scene_ro5_res5a_enter": (
                option("choice_ro5_res5a_1", (("rogue_5_feature_ap_res5a_1", 1),), ((KIT, 1),)),
                option("choice_ro5_res5a_3", (("rogue_5_feature_ap_res5a_2", 1),), gate=("char", RADIAN)),
                option("choice_ro5_res5a_2"),
            ),
            "scene_ro5_res5a_1": (option("choice_ro5_res5a_4"),),
            "scene_ro5_res5a_3": (option("choice_ro5_res5a_5"),),
        },
    },
    "scene_ro5_double3_enter": {"floors": (1, 2, 3, 4, 5, 6), "scenes": _seals()},
    "scene_ro5_pick1_enter": {
        "floors": (2, 3, 4),
        "scenes": {"scene_ro5_pick1_enter": (
            option("choice_ro5_pick1_1", ((GOLD, 20), (LOAN_TOKEN, 1))),
            option("choice_ro5_pick1_3", ((GOLD, 40), (LOAN_TOKEN, 1)), gate=("at_most", LIFE, 1)),
            option("choice_ro5_pick1_2"),
        )},
    },
    "scene_ro5_double1_enter": {
        "floors": (1, 2, 3, 4, 5), "when": ("box", True),
        "coins": {"choice_ro5_double1_3": _field_coin, "choice_ro5_double1_4": _fight_coin},
        "effects": {"choice_ro5_double1_3": "offered_coin", "choice_ro5_double1_4": "offered_coin"},
        "scenes": {
            "scene_ro5_double1_enter": (
                option("choice_ro5_double1_1"), option("choice_ro5_double1_2"), option("choice_ro5_double1_7"),
            ),
            "scene_ro5_double1_1": (option("choice_ro5_double1_3"), option("choice_ro5_double1_5")),
            "scene_ro5_double1_2": (option("choice_ro5_double1_4"), option("choice_ro5_double1_6")),
        },
    },
    "scene_ro5_res3_enter": {
        "floors": (1, 2, 3, 4, 5), "when": ("box", True),
        "coins": {"choice_ro5_res3_1": _any_coin, "choice_ro5_res3_4": _any_coin},
        "effects": {"choice_ro5_res3_1": "offered_coin", "choice_ro5_res3_4": "offered_coin"},
        "scenes": {
            "scene_ro5_res3_enter": (
                option("choice_ro5_res3_1"),
                option("choice_ro5_res3_3", gate=("coins", ("HIGH", 1))),
                option("choice_ro5_res3_2"),
            ),
            "scene_ro5_res3_2": (option("choice_ro5_res3_4"), option("choice_ro5_res3_5")),
        },
    },
    "scene_ro5_double4_enter": {
        "floors": (2, 3, 4, 5), "when": ("box", True),
        "effects": {"choice_ro5_double4_1": "edict_coin"},
        "scenes": {"scene_ro5_double4_enter": (
            option("choice_ro5_double4_1", costs=((GOLD, ALL),)), option("choice_ro5_double4_2"),
        )},
    },
    # LOCAL: the sips follow the next scenes of the table, one find after the other, as in the legend form.
    "scene_ro5_double6_enter": {
        "floors": (4, 5, 6),
        "outcomes": {
            "choice_ro5_double6_5": _sip(5), "choice_ro5_double6_8": _sip(8), "choice_ro5_double6_11": _sip(10),
        },
        "scenes": {
            "scene_ro5_double6_enter": (
                option("choice_ro5_double6_1", costs=((LIFE, 1),)), option("choice_ro5_double6_2"),
            ),
            "scene_ro5_double6_4": (
                option("choice_ro5_double6_1", costs=((LIFE, 1),)), option("choice_ro5_double6_2"),
            ),
            "scene_ro5_double6_2": (option("choice_ro5_double6_4"),),
            "scene_ro5_double6_1": (option("choice_ro5_double6_3", ((GOLD, 4),)),),
            "scene_ro5_double6_3": (
                option("choice_ro5_double6_5", costs=((LIFE, 1),)), option("choice_ro5_double6_9"),
            ),
            "scene_ro5_double6_5": (
                option("choice_ro5_double6_6", ((SHIELD, 2),)), option("choice_ro5_double6_7", ((HOPE, 2),)),
            ),
            "scene_ro5_double6_6": (
                option("choice_ro5_double6_8", costs=((LIFE, 1),)), option("choice_ro5_double6_9"),
            ),
            "scene_ro5_double6_8": (option("choice_ro5_double6_10", ((KIT, 2),)),),
            "scene_ro5_double6_9": (
                option("choice_ro5_double6_11", costs=((LIFE, 2),)), option("choice_ro5_double6_12"),
            ),
            "scene_ro5_double6_10": (
                option("choice_ro5_double6_13", ((PAINTS, 1),)),
                option("choice_ro5_double6_14", ((RANDOM_RELIC, 1),)),
            ),
        },
    },
    "scene_ro5_bat1_enter": {
        "floors": (1, 2),
        "scenes": {
            "scene_ro5_bat1_enter": (
                option("choice_ro5_bat1_1"), option("choice_ro5_bat1_2", gate=("chars", 4)),
                option("choice_ro5_bat1_3"),
            ),
            "scene_ro5_bat1_1": (option("choice_ro5_bat1_4"),),
            "scene_ro5_bat1_2": (option("choice_ro5_bat1_5"),),
        },
        "battle": {"choice_ro5_bat1_4": "ro5_t_1", "choice_ro5_bat1_5": "ro5_e_t_1"},
    },
    "scene_ro5_bat2_enter": {
        "floors": (2, 3),
        "scenes": {
            "scene_ro5_bat2_enter": (
                option("choice_ro5_bat2_1"), option("choice_ro5_bat2_2", costs=((HOPE, 2),)),
                option("choice_ro5_bat2_3"),
            ),
            "scene_ro5_bat2_1": (option("choice_ro5_bat2_4"),),
            "scene_ro5_bat2_2": (option("choice_ro5_bat2_5"),),
        },
        "battle": {"choice_ro5_bat2_4": "ro5_t_2", "choice_ro5_bat2_5": "ro5_e_t_2"},
    },
    "scene_ro5_bat3_enter": {
        "floors": (3, 4),
        "scenes": {
            "scene_ro5_bat3_enter": (
                option("choice_ro5_bat3_1"), option("choice_ro5_bat3_2", costs=((HOPE, 1),)),
                option("choice_ro5_bat3_6", ((LIFE, 3),), gate=("char", RADIAN)), option("choice_ro5_bat3_3"),
            ),
            "scene_ro5_bat3_1": (option("choice_ro5_bat3_4"),),
            "scene_ro5_bat3_2": (option("choice_ro5_bat3_5"),),
        },
        "battle": {"choice_ro5_bat3_4": "ro5_t_3", "choice_ro5_bat3_5": "ro5_e_t_3"},
    },
    "scene_ro5_bat4_enter": {
        "floors": (4, 5, 6),
        "scenes": {
            "scene_ro5_bat4_enter": (
                option("choice_ro5_bat4_1", ((RANDOM_RELIC, 3), (KIT, 10)), gate=("guests", (0, 0))),
                option("choice_ro5_bat4_2", gate=("guests", (1, 5))),
                option("choice_ro5_bat4_6", gate=("guests", (6, inf))),
                option("choice_ro5_bat4_3", costs=((GOLD, 15),)),
            ),
            "scene_ro5_bat4_2": (option("choice_ro5_bat4_4"),),
            "scene_ro5_bat4_4": (option("choice_ro5_bat4_5"),),
        },
        "battle": {"choice_ro5_bat4_4": "ro5_t_4", "choice_ro5_bat4_5": "ro5_e_t_4"},
    },
    "scene_ro5_bat5_enter": {
        "floors": (4, 5, 6),
        "scenes": {
            "scene_ro5_bat5_enter": (
                option("choice_ro5_bat5_1"), option("choice_ro5_bat5_2", gate=("at_least", GOLD, 20)),
                option("choice_ro5_bat5_3"),
            ),
            "scene_ro5_bat5_1": (option("choice_ro5_bat5_4"),),
            "scene_ro5_bat5_2": (option("choice_ro5_bat5_5"),),
        },
        "battle": {"choice_ro5_bat5_4": "ro5_t_5", "choice_ro5_bat5_5": "ro5_e_t_5"},
    },
    "scene_ro5_bat6_enter": {
        "floors": (4, 5), "when": ("box", True),
        "effects": {"choice_ro5_bat6_4": "token_coin", "choice_ro5_bat6_6": "token_coin"},
        "scenes": {
            "scene_ro5_bat6_enter": (
                option("choice_ro5_bat6_1", costs=((GOLD, 50),)),
                option("choice_ro5_bat6_2", costs=((GOLD, 20), (LOAN_TOKEN, 1))),
                option("choice_ro5_bat6_3"),
            ),
            "scene_ro5_bat6_1": (option("choice_ro5_bat6_4"),),
            "scene_ro5_bat6_4": (option("choice_ro5_bat6_6"),),
            "scene_ro5_bat6_2": (option("choice_ro5_bat6_5"),),
        },
        "battle": {"choice_ro5_bat6_5": "ro5_t_6"},
    },
    "scene_ro5_bat7_enter": {
        "floors": (3, 4, 5),
        "scenes": {
            "scene_ro5_bat7_enter": (
                option("choice_ro5_bat7_1"), option("choice_ro5_bat7_2", gate=("coins", ("LOW", 3))),
                option("choice_ro5_bat7_3"),
            ),
            "scene_ro5_bat7_1": (option("choice_ro5_bat7_4"),),
            "scene_ro5_bat7_2": (option("choice_ro5_bat7_5"),),
        },
        "battle": {"choice_ro5_bat7_4": "ro5_t_7", "choice_ro5_bat7_5": "ro5_e_t_7"},
    },
    # 海中来客: the throw picks the scene, see SEA_ANSWERS.
    "scene_ro5_bat9_enter": {
        "floors": (3, 4, 5, 6), "when": ("box", True),
        "effects": {"choice_ro5_bat9_3": "sea_throw"},
        "scenes": {
            "scene_ro5_bat9_enter": (option("choice_ro5_bat9_1"), option("choice_ro5_bat9_2", ((SHIELD, 3),))),
            "scene_ro5_bat9_1": (option("choice_ro5_bat9_3"),),
            **{f"scene_ro5_bat9_{scene}": (option(f"choice_ro5_bat9_{scene + 1}"),) for scene in range(3, 9)},
        },
        "battle": {
            "choice_ro5_bat9_4": "ro5_t_9_a",
            "choice_ro5_bat9_5": tuple(f"ro5_n_4_{number}" for number in range(1, 7)),
            "choice_ro5_bat9_6": "ro5_t_9_b", "choice_ro5_bat9_7": "ro5_t_9_c",
            "choice_ro5_bat9_8": "ro5_e_t_9_b", "choice_ro5_bat9_9": "ro5_e_t_9_c",
        },
    },
    "scene_ro5_bat10_enter": {
        "floors": (3, 4, 5, 6),
        "scenes": {
            "scene_ro5_bat10_enter": (
                option("choice_ro5_bat10_1"),
                option("choice_ro5_bat10_2", gate=("coins", ("LOW", 3))),
                option("choice_ro5_bat10_6", ((TICKET, 1),), gate=("coins", ("HIGH", 2))),
                option("choice_ro5_bat10_3"),
            ),
            "scene_ro5_bat10_1": (option("choice_ro5_bat10_4"),),
            "scene_ro5_bat10_2": (option("choice_ro5_bat10_5"),),
        },
        "battle": {"choice_ro5_bat10_4": "ro5_t_10", "choice_ro5_bat10_5": "ro5_e_t_10"},
    },
}


def _progress(route):
    return route.player_data.extra_save.save_obj[RUN_PROGRESS]


def guests_beaten(route):
    """鸭爵 and his men which the battle reports of this run count as beaten."""
    guests = tuple(roguelike_theme(THEME)["gameConst"]["mimicEnemyIds"].copy())
    return sum(
        count for fact in _progress(route).get("facts", ()) if fact["kind"] == "battle_finish"
        for enemy, count in fact.get("enemyKills", {}).items() if enemy.startswith(guests)
    )


def _coins_owned(route, wanted):
    level, least = wanted
    return count_level(route.player_data["rlv2"]["current"], level) >= least


def _guests_within(route, bounds):
    least, most = bounds
    return least <= guests_beaten(route) <= most


# gate kind -> (route, wanted), beside those of every theme and of the same form: a kind and one value
CONDITIONS = {
    "sky": lambda route, wanted: has_sky(_progress(route)) is wanted,
    "box": lambda route, wanted: route.takes_coins(route.player_data["rlv2"]["current"]) is wanted,
    "coins": _coins_owned,
    "chars": lambda route, least: len(route.player_data["rlv2"]["current"]["troop"]["chars"]) >= least,
    "guests": _guests_within,
}


class ThemeIncidents(IncidentNodes):
    """The events of a rogue_5 run: conditions of their own and 通宝 shown before they are taken."""

    def gate_open(self, route, gate):
        if gate is not None and gate[0] in CONDITIONS:
            return CONDITIONS[gate[0]](route, gate[1])
        return super().gate_open(route, gate)

    def available(self, route, scene_id, record):
        """A price of all ingots is what the run has now, and none without ingots."""
        gold = route.player_data["rlv2"]["current"]["player"]["property"]["gold"]
        return [
            (
                choice,
                tuple((item_id, gold if count == ALL else count) for item_id, count in costs if count != ALL or gold),
                rewards, gate,
            )
            for choice, costs, rewards, gate in super().available(route, scene_id, record)
        ]

    def scene(self, route, scene_id, record):
        pending = super().scene(route, scene_id, record)
        scene = pending["content"]["scene"]
        for choice, listed in self.content(route)[event_of(scene_id)].get("coins", {}).items():
            if choice in scene["choices"]:
                coin = self.offered(route, choice, listed)
                scene["choiceAdditional"][choice]["rewards"] = [route.item_entry(coin, 1)]
        return pending

    def offered(self, route, choice, listed):
        """The change item of the 通宝 a choice offers, drawn once a node."""
        coins = route.node_record(self, create=True).setdefault("coins", {})
        if choice not in coins:
            current = route.player_data["rlv2"]["current"]
            pool = [coin for coin in coin_pool(ANY_RARITY) if listed(coin_name(coin))]
            rng = Random(f"{route.procedural_seed()}:incident-coin:{route.node_record_key()}:{choice}")
            picked = rng.choice(unlike_held(pool, route.held_coins(current)) or pool)
            coins[choice] = offered_coin(picked, current["game"]["modeGrade"], rng)
        return coins[choice]


YAN_INCIDENTS = ThemeIncidents()
register_season_content(THEME, YAN_INCIDENTS.kind, YAN_INCIDENTS)


def _take_offered(route, key):
    return _swap_page(route, route.node_record(YAN_INCIDENTS)["coins"][route.request_json["choice"]])


def _sea_throw(route, key):
    """The page of the throw, which opens above the scene and leads on to the battle it picks."""
    from .nodes import HOSTED_DRAW

    current = route.player_data["rlv2"]["current"]
    page = draw_event(current, f"{key}:throw")
    draw = page["content"]["drawCopper"]
    levels = throw_levels(current, draw["copper"])
    scene, sign = SEA_ANSWERS["HIGH" in levels, min(levels.count("LOW"), 2)]
    draw["divineEventId"] = f"rogue_5_copperEve_{sign}"
    _progress(route)[HOSTED_DRAW] = {
        "kind": "EVENT", "choice": None, "scene": None, "next": f"scene_ro5_bat9_{scene}",
    }
    return page


EFFECTS = {
    "offered_coin": _take_offered, "edict_coin": _coin(EDICT_COIN), "token_coin": _coin(TOKEN_COIN),
    "sea_throw": _sea_throw,
}


class IncidentsMixin:
    """What a rogue_5 run does for its 不期而遇."""

    def node_effect(self, effect, key):
        return EFFECTS[effect](self, key) if effect in EFFECTS else super().node_effect(effect, key)

    def extra_drop_rows(self, current):
        rows = super().extra_drop_rows(current)
        stage_id = self.node_stage(self.get_current_node())
        if stage_id not in PIT_STAGES:
            return rows
        stats = report_stats(self.player_data, self.request_json, stage_id, True)
        fallen = sum(enemy_totals(stats, "FALLDOWN", 1).values())
        return [*rows, *(
            {"id": {"valueStr": item_id}, "count": {"value": count}}
            for least, item_id, count in economy("event.pit_drops") if fallen >= least
        )]
