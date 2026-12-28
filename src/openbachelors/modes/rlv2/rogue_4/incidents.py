"""rogue_4 萨卡兹的无终奇语: 不期而遇 events without a battle: their rows, prices and reward pools."""
from random import Random

from ...run_economy import economy
from ..game import roguelike_theme
from ..incident import INCIDENT_NODES, IncidentNodes
from ..incident_events import ALL, WISH_POOL, option
from ..items import available_run_relics
from ..relic_draw import draw_relics
from .disaster import ENTER_PROSPERITY
from .rules import IDEA, inspiration_items


LIFE = "rogue_4_hp"
HOPE_GRAFFITI = "rogue_4_relic_explore_2"
HATRED_GRAFFITI = "rogue_4_relic_explore_3"
BELL = "rogue_4_relic_explore_5"
# 国王的新枪, 国王的铠甲, 国王的延伸.
KING_RELICS = ("rogue_4_relic_legacy_150", "rogue_4_relic_fight_7", "rogue_4_relic_fight_8")
# The tickets of two professions each.
PAIR_TICKETS = tuple(f"rogue_4_recruit_ticket_double_{number}" for number in range(1, 5))
# Local: an option that takes all ingots needs at least the price of the option beside it.
LEAST_OF_ALL_GOLD = 8


INCIDENTS = {
    "scene_ro4_res1_enter": {
        "floors": (1, 2, 3),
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
        "floors": (1, 2, 3),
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
        "floors": (1, 2, 3, 4),
        "scenes": {"scene_ro4_res4_enter": (
            option("choice_ro4_res4_1", (("rogue_4_fragment_D_07", 1),)),
            option("choice_ro4_res4_2", (("rogue_4_fragment_D_08", 2),)),
            option("choice_ro4_res4_3"),
        )},
    },
    "scene_ro4_res5_enter": {
        "floors": (2, 3, 4, 5, 6),
        "scenes": {"scene_ro4_res5_enter": (
            option("choice_ro4_res5_1", (("rogue_4_fragment_I_1", 3),)),
            option("choice_ro4_res5_2", (("rogue_4_fragment_I_1", 5),), gate=("relic", "rogue_4_relic_explore_2")),
        )},
    },
    "scene_ro4_normal2_enter": {
        "floors": (2, 3),
        "scenes": {"scene_ro4_normal2_enter": (
            option("choice_ro4_normal2_1", (("rogue_4_fragment_D_09", 1),)),
            option("choice_ro4_normal2_2"),
        )},
    },
    "scene_ro4_normal3_enter": {
        "floors": (3, 4),
        "scenes": {"scene_ro4_normal3_enter": (
            option("choice_ro4_normal3_1", (("rogue_4_squad_capacity", 1), (BELL, 1))),
            option("choice_ro4_normal3_2", (("rogue_4_gold", 5), (BELL, 1))),
            option("choice_ro4_normal3_3"),
        )},
    },
    # 修正时代
    "scene_ro4_normal6_enter": {
        "floors": (3, 4, 5, 6),
        "effects": {"choice_ro4_normal6_1": ENTER_PROSPERITY, "choice_ro4_normal6_2": ENTER_PROSPERITY},
        "scenes": {"scene_ro4_normal6_enter": (
            option("choice_ro4_normal6_1", costs=(("rogue_4_gold", 5),)),
            option("choice_ro4_normal6_2", costs=((IDEA, 1),)),
            option("choice_ro4_normal6_3"),
        )},
    },
    "scene_ro4_normal7_enter": {
        "floors": (3,),
        "scenes": {"scene_ro4_normal7_enter": (
            option("choice_ro4_normal7_1", (("rogue_4_population", 5),)),
            option("choice_ro4_normal7_2", (("rogue_4_population", 2),)),
        )},
    },
    "scene_ro4_normal1_enter": {
        "floors": (1, 2, 3),
        "scenes": {"scene_ro4_normal1_enter": (
            option("choice_ro4_normal1_1", (("pool_inspiration", 2),)),
            option("choice_ro4_normal1_2", ((WISH_POOL, 2),)),
            option("choice_ro4_normal1_3"),
        )},
    },
    "scene_ro4_fin2_enter": {
        "floors": (4, 5),
        "scenes": {"scene_ro4_fin2_enter": (
            option("choice_ro4_fin2_1", (("rogue_4_population", 3),)),
            option("choice_ro4_fin2_2", ((LIFE, 6),)),
            option("choice_ro4_fin2_3", (("rogue_4_relic_final_3", 1),)),
            option("choice_ro4_fin2_4", (("rogue_4_gold", 5),)),
            option("choice_ro4_fin2_5", (("pool_thought_rare", 1),)),
        )},
    },
    "scene_ro4_res6_enter": {
        "floors": (2, 3, 4),
        "scenes": {"scene_ro4_res6_enter": (
            option("choice_ro4_res6_1", (("rogue_4_max_weight", 5), ("rogue_4_fragment_F_26", 2))),
            option(
                "choice_ro4_res6_2",
                (("rogue_4_max_weight", 5), ("rogue_4_fragment_F_26", 2), ("rogue_4_relic_fight_29", 1)),
                gate=("relic", HOPE_GRAFFITI),
            ),
            option("choice_ro4_res6_3"),
        )},
    },
    "scene_ro4_pick1_enter": {
        "floors": (1, 2, 3, 4),
        "scenes": {"scene_ro4_pick1_enter": (
            option("choice_ro4_pick1_1", ((HOPE_GRAFFITI, 1),)),
            option("choice_ro4_pick1_2", ((HATRED_GRAFFITI, 1),)),
            option("choice_ro4_pick1_3"),
            option("choice_ro4_pick1_4", (("rogue_4_relic_explore_6", 1),)),
        )},
    },
    "scene_ro4_normal11_enter": {
        "floors": (2, 3, 4, 5, 6),
        "scenes": {"scene_ro4_normal11_enter": (
            option("choice_ro4_normal11_1", (("pool_relic", 2),), (("rogue_4_gold", 8),)),
            option("choice_ro4_normal11_2", (("pool_relic", 3),), (("rogue_4_gold", ALL),)),
            option("choice_ro4_normal11_3", (("pool_relic", 3),), gate=("relic", HOPE_GRAFFITI)),
            option("choice_ro4_normal11_4"),
        )},
    },
    "scene_ro4_normal12_enter": {
        "floors": (4, 5),
        "scenes": {"scene_ro4_normal12_enter": (
            option("choice_ro4_normal12_1", (("pool_relic_rare", 1),)),
            option("choice_ro4_normal12_2", (("rogue_4_relic_explore_7", 1),), ((IDEA, 2),)),
            option("choice_ro4_normal12_3"),
        )},
    },
    "scene_ro4_relic1_enter": {
        "floors": (3, 4, 5, 6),
        "scenes": {"scene_ro4_relic1_enter": (
            option("choice_ro4_relic1_1", (("pool_relic_king", 1),)),
            option("choice_ro4_relic1_2", (("pool_relic_king", 2),), ((LIFE, 5),)),
            option("choice_ro4_relic1_3", tuple((item_id, 1) for item_id in KING_RELICS), gate=("life==", 1)),
            option("choice_ro4_relic1_4", ((LIFE, 3),)),
        )},
    },
    "scene_ro4_relic2_enter": {
        "floors": (3, 4, 5, 6),
        "scenes": {
            "scene_ro4_relic2_enter": (
                option("choice_ro4_relic2_1"),
                option("choice_ro4_relic2_2", costs=((LIFE, 4),), gate=("relic", HATRED_GRAFFITI)),
                option("choice_ro4_relic2_3", ((LIFE, 4),), gate=("relic", HOPE_GRAFFITI)),
                option("choice_ro4_relic2_4"),
            ),
            "scene_ro4_relic2_1": (
                option("choice_ro4_relic2_5", (("pool_relic_rare", 1),)),
            ),
            "scene_ro4_relic2_2": (
                option("choice_ro4_relic2_6", (("rogue_4_relic_legacy_171", 1),)),
            ),
            "scene_ro4_relic2_3": (
                option("choice_ro4_relic2_7", (("rogue_4_relic_legacy_187", 1),)),
            ),
        },
    },
    "scene_ro4_rec3_enter": {
        "floors": (3, 4, 5, 6),
        "scenes": {"scene_ro4_rec3_enter": (
            option("choice_ro4_rec3_1", (("rogue_4_upgrade_ticket_all", 1),)),
            option("choice_ro4_rec3_2", (("rogue_4_upgrade_ticket_all", 2),), gate=("relic", HOPE_GRAFFITI)),
        )},
    },
    "scene_ro4_rec2_enter": {
        "floors": (3, 4, 5, 6),
        "scenes": {"scene_ro4_rec2_enter": (
            option("choice_ro4_rec2_1", (("rogue_4_recruit_ticket_all", 1),)),
            option("choice_ro4_rec2_2"),
            option(
                "choice_ro4_rec2_3", (("rogue_4_population", 2), ("rogue_4_recruit_ticket_all", 1)),
                gate=("relic", HOPE_GRAFFITI),
            ),
        )},
    },
    # 温暖余韵, only at the end of the 诡谲断章 a protecting relic opens.
    "scene_ro4_spring_enter": {
        "floors": (),
        "scenes": {"scene_ro4_spring_enter": (
            option("choice_ro4_spring_1", ((LIFE, ALL),)),
            option("choice_ro4_spring_2"),
        )},
    },
    "scene_ro4_rec1_enter": {
        "floors": (2, 3),
        "scenes": {"scene_ro4_rec1_enter": (
            option("choice_ro4_rec1_1", (("pool_recruit_pair", 1),), (("rogue_4_gold", 2),)),
            option("choice_ro4_rec1_2", (("rogue_4_recruit_ticket_all", 1),), ((IDEA, 2),)),
            option("choice_ro4_rec1_3", (("rogue_4_recruit_ticket_all", 1),), gate=("relic", BELL)),
            option("choice_ro4_rec1_4"),
        )},
    },
}


def _relics(route, rarity=None):
    """The (id, rarity) pairs the run may still draw, of the rarity while one is left."""
    current = route.player_data["rlv2"]["current"]
    theme = roguelike_theme(route.theme_id)
    found = available_run_relics(theme, current["inventory"], grade=current["game"]["modeGrade"])
    return [relic for relic in found if relic[1] == rarity] or found


def _shuffled(rng, items):
    return rng.sample(items, len(items))


def _drawn(rng, relics):
    """The ids of the relics in the order of their draw."""
    return [item_id for item_id, _ in draw_relics(rng, relics, len(relics), economy("event.relic_rarity"))]


def _held(route):
    return {relic["id"] for _, relic in route.player_data["rlv2"]["current"]["inventory"]["relic"]}


def _rare_thoughts(route):
    items = roguelike_theme(route.theme_id)["items"]
    return [item_id for item_id, item in items if item["type"] == "FRAGMENT" and item["rarity"] == "RARE"]


# Reward pools of the rows above; each gives its picks in drawn order, then what fills up when they run out.
REWARD_POOLS = {
    "pool_relic": lambda route, rng: _drawn(rng, _relics(route)),
    "pool_relic_rare": lambda route, rng: _drawn(rng, _relics(route, "RARE")),
    "pool_relic_king": lambda route, rng: (
        _shuffled(rng, [item_id for item_id in KING_RELICS if item_id not in _held(route)])
        + _drawn(rng, [relic for relic in _relics(route) if relic[0] not in KING_RELICS])
    ),
    "pool_inspiration": lambda route, rng: list(dict.fromkeys(_shuffled(rng, inspiration_items()))),
    "pool_thought_rare": lambda route, rng: _shuffled(rng, _rare_thoughts(route)),
    "pool_recruit_pair": lambda route, rng: _shuffled(rng, PAIR_TICKETS),
}


class ThemeIncidents(IncidentNodes):
    """The events of a rogue_4 run, whose prices depend on what the run has."""

    def gate_open(self, route, gate):
        if gate is not None and gate[0] == "life==":
            return route.player_data["rlv2"]["current"]["player"]["property"]["hp"]["current"] == gate[1]
        return super().gate_open(route, gate)

    def price(self, prop, item_id, count):
        if count == ALL:
            return max(prop["gold"], LEAST_OF_ALL_GOLD)
        # PRTS: an option that costs life is always open and takes life down to 1.
        return min(count, prop["hp"]["current"] - 1) if item_id == LIFE else count

    def available(self, route, scene_id, record):
        """The open options with their prices of this moment; a relic already held is not handed out again."""
        prop, held = route.player_data["rlv2"]["current"]["player"]["property"], _held(route)
        entries = []
        for choice, costs, rewards, gate in super().available(route, scene_id, record):
            priced = ((item_id, self.price(prop, item_id, count)) for item_id, count in costs)
            costs = tuple((item_id, count) for item_id, count in priced if count)
            entries.append((choice, costs, tuple(row for row in rewards if row[0] not in held), gate))
        return entries


SARKAZ_INCIDENTS = ThemeIncidents()


class IncidentsMixin:
    """What a rogue_4 run does for its 不期而遇."""

    def hosted_content(self, scene_id):
        content = super().hosted_content(scene_id)
        return SARKAZ_INCIDENTS if content is INCIDENT_NODES else content

    def resolve_node_pool(self, pool_id, key):
        if pool_id not in REWARD_POOLS:
            return super().resolve_node_pool(pool_id, key)
        # The picks of one option share a draw, so that they do not repeat.
        draw, _, number = key.rpartition(":")
        return REWARD_POOLS[pool_id](self, Random(draw))[int(number)]
