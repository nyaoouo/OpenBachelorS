"""act12d6 刻俄柏的灰蕈迷境: the 不期而遇.

Amounts and chances from the choice descriptions and `param` of the 2020 roguelike_table and from PRTS 事件一览;
the gates of the ending chain from PRTS; the floors are ours, no source names them.
"""
from random import Random

from ...run_economy import economy
from ..battle_pay import PROFESSIONS
from ..game import RUN_PROGRESS, roguelike_theme
from ..incident import IncidentNodes
from ..incident_events import option
from ..items import available_run_relics
from ..nodes import register_season_content
from ..relic_draw import draw_relics
from .out_buffs import ALL_OPEN


GOLD, LIFE, HOPE = "act12d6_gold", "act12d6_hp", "act12d6_population"
RELIC_POOL, MYSTERY_POOL = "pool_act12d6_relic", "pool_act12d6_mystery"
TICKET_POOL, DOUBLE_POOL = "pool_act12d6_ticket", "pool_act12d6_double_ticket"
TICKETS = tuple(f"act12d6_recruit_ticket_{kind}" for kind in PROFESSIONS)
DOUBLE_TICKETS = tuple(f"act12d6_recruit_ticket_double_{number}" for number in range(1, 5))
# 战术补给 hands out one of these.
MYSTERIES = ("act12d6_relic_162", "act12d6_relic_163")

ANY_FLOOR = (1, 2, 3, 4, 5, 6)
FROM_SECOND, FROM_THIRD = ANY_FLOOR[1:], ANY_FLOOR[2:]


def relic(number):
    return f"act12d6_relic_{number}"


def _event(name, floors, *options, when=None, effects=None, battle=None, outcomes=None, **scenes):
    """An event row; `scenes` maps the number of a later scene to its options."""
    enter = f"scene_{name}_enter"
    row = {"floors": floors, "scenes": {enter: options}}
    row["scenes"].update({f"scene_{name}_{number[1:]}": entries for number, entries in scenes.items()})
    extras = (("when", when), ("effects", effects), ("battle", battle), ("outcomes", outcomes))
    row.update((key, spec) for key, spec in extras if spec)
    return enter, row


def _battle_event(name, floors, stages):
    """An event whose first option leads to a battle on one of these stages, its second one away."""
    return _event(
        name, floors, option(f"choice_{name}_1"), option(f"choice_{name}_2"),
        battle={f"choice_{name}_3": stages}, _1=(option(f"choice_{name}_3"),),
    )


def _bottle(number):
    """A try at 古怪的饮料机器: one in five more each time, then the can is sure."""
    win, lose = {"next": "scene_12_5"}, {"next": f"scene_12_{number}"}
    return ((20 * number, win), (100 - 20 * number, lose)) if number < 5 else ((100, win),)


def _pay_for_bottle(number):
    return option(f"choice_12_{number}", costs=((GOLD, 3),))


INCIDENTS = dict((
    _event("1", ANY_FLOOR, option("choice_1_1", ((LIFE, 3),))),
    _event("2", (1, 2, 3), option("choice_2_1", (("act12d6_upgrade_ticket_5star", 1),))),
    _event("3", (1, 2, 3), option("choice_3_1", ((GOLD, 8),), ((LIFE, 2),)), option("choice_3_2")),
    _event("4", FROM_SECOND, option("choice_4_1", ((HOPE, 3),), ((GOLD, 5),)), option("choice_4_2")),
    _event(
        "5", FROM_SECOND,
        option("choice_5_1", ((DOUBLE_POOL, 1),), ((GOLD, 2),)),
        option("choice_5_2", (("act12d6_recruit_ticket_all", 1),), ((GOLD, 5),)),
        option("choice_5_3"),
    ),
    _battle_event("6", (1, 2), ("ro_e_1_1", "ro_e_1_2", "ro_e_1_3")),
    _event("7", FROM_SECOND, option("choice_7_1", ((RELIC_POOL, 1),), ((HOPE, 2),)), option("choice_7_2")),
    _event("8", FROM_THIRD, option("choice_8_1", (("act12d6_upgrade_ticket_all", 1),))),
    _event("9", FROM_SECOND, option("choice_9_1", ((MYSTERY_POOL, 1),), ((LIFE, 1),)), option("choice_9_2")),
    _event(
        "10", FROM_THIRD,
        option("choice_10_1", ((DOUBLE_POOL, 1),)),
        option("choice_10_2", (("act12d6_recruit_ticket_all_premium", 1),), ((GOLD, 8),)),
    ),
    _battle_event("11", (3, 4), "ro_ev_2"),
    _event(
        "12", FROM_SECOND, _pay_for_bottle(1), option("choice_leave"),
        outcomes={f"choice_12_{number}": _bottle(number) for number in range(1, 6)},
        **{f"_{number}": (_pay_for_bottle(number + 1), option("choice_leave")) for number in range(1, 5)},
        _5=(option("choice_12_6", ((relic(164), 1),)),),
    ),
    _event(
        "13", FROM_THIRD,
        option("choice_13_1", ((relic(165), 1),)), option("choice_13_2", ((relic(166), 1),)), option("choice_13_3"),
    ),
    _event(
        "14", FROM_THIRD, option("choice_14_1", ((relic(167), 1),)), option("choice_14_2"),
        effects={"choice_14_1": "spend_all_gold"},
    ),
    _battle_event("15", (4, 5), "ro_ev_1"),
    _event(
        "16", (4, 5, 6),
        option("choice_16_1", ((LIFE, 8),), ((GOLD, 10),)),
        option("choice_16_2", ((HOPE, 6),), ((GOLD, 10),)),
        option("choice_16_3", ((LIFE, 10),), ((HOPE, 4),)),
        option("choice_16_4", ((HOPE, 8),), ((LIFE, 5),)),
        option("choice_16_5", ((GOLD, 15),), ((LIFE, 5),)),
        option("choice_16_6"),
    ),
    _battle_event("17", (1, 2), "ro_t_1"),
    _battle_event("18", (3,), "ro_t_2"),
    _battle_event("19", (4, 5), "ro_t_3"),
    _event(
        "20", ANY_FLOOR,
        option("choice_20_1", ((relic(26), 1),), ((LIFE, 3),)), option("choice_20_2", ((GOLD, 4),)),
    ),
    _event(
        "21", FROM_SECOND,
        option("choice_21_1", ((GOLD, 20),), gate=("relic", relic(26))),
        option("choice_21_2", ((HOPE, 3),), ((LIFE, 2),)),
        option("choice_21_3", ((LIFE, 3),)),
    ),
    # 不存在的童话 Ⅰ to Ⅲ, then 死斗之后 and 灾祸将至: the way to the two later endings.
    _event(
        "22", (1, 2), option("choice_22_1", costs=((GOLD, 5),)), option("choice_22_2", ((GOLD, 5),)),
        when=("cleared",),
    ),
    _event(
        "23", (2, 3), option("choice_23_1", costs=((LIFE, 1),)), option("choice_23_5"),
        when=("all", ("mode", "NORMAL"), ("chosen", "choice_22_1")),
        _1=(option("choice_23_2", costs=((LIFE, 1),)), option("choice_leave")),
        _2=(option("choice_23_3", costs=((LIFE, 1),)), option("choice_leave")),
        _3=(option("choice_23_4", ((relic(160), 1),)),),
    ),
    _event(
        "24", (3, 4), option("choice_24_1", ((relic(161), 1),)),
        when=("all", ("mode", "NORMAL"), ("relic", relic(160))),
    ),
    _event(
        "25", (1, 2, 3), option("choice_25_1", ((relic(169), 1),)), option("choice_25_2", ((LIFE, 2),)),
        when=("cleared", "ro_ending_2", "ro_ending_3"),
    ),
    _event(
        "26", (4, 5), option("choice_26_1", ((relic(168), 1),)), option("choice_26_2"),
        when=("all", ("relic", relic(169)), ("relic", relic(170))),
    ),
    _event("27", ANY_FLOOR, option("choice_27_1", ((GOLD, 5),))),
    _event("28", ANY_FLOOR, option("choice_28_1", ((HOPE, 2),))),
))


class Act12D6Incidents(IncidentNodes):
    """INCIDENT content of act12d6.

    Gates of its own: ("cleared", ending id, ...) by the record of ordinary runs, ("mode", mode id) of the run and
    ("chosen", choice id) earlier in the run.
    """

    def gate_open(self, route, gate):
        kind, *wanted = gate or (None,)
        if kind == "cleared":
            if route.player_data.extra_save.save_obj[RUN_PROGRESS].get(ALL_OPEN):
                return True
            record = route.player_data["rlv2"]["outer"][route.theme_id]["record"].copy()
            endings = record.get("endingCnt", {}).get("NORMAL", {})
            return any(endings.get(ending, 0) > 0 for ending in wanted or endings)
        if kind == "mode":
            return route.player_data["rlv2"]["current"]["game"]["mode"] == wanted[0]
        if kind == "chosen":
            facts = route.player_data.extra_save.save_obj[RUN_PROGRESS].get("facts", [])
            return any(fact["kind"] == "choice_resolve" and fact["choiceId"] == wanted[0] for fact in facts)
        return super().gate_open(route, gate)


class EventRoute:
    """What the events of act12d6 need beyond the shared incident engine."""

    def resolve_node_pool(self, pool_id, key):
        rng = Random(key)
        if pool_id == TICKET_POOL:
            return rng.choice(TICKETS)
        if pool_id == DOUBLE_POOL:
            return rng.choice(DOUBLE_TICKETS)
        if pool_id not in (RELIC_POOL, MYSTERY_POOL):
            return super().resolve_node_pool(pool_id, key)
        current = self.player_data["rlv2"]["current"]
        if pool_id == MYSTERY_POOL:
            held = {item["id"] for _, item in current["inventory"]["relic"]}
            if left := [item_id for item_id in MYSTERIES if item_id not in held]:
                return rng.choice(left)
        theme = roguelike_theme(self.theme_id)
        pool = available_run_relics(theme, current["inventory"], grade=current["game"]["modeGrade"])
        return draw_relics(rng, pool, weights=economy("event.relic_rarity"))[0][0]

    def node_effect(self, effect, key):
        if effect != "spend_all_gold":
            return super().node_effect(effect, key)
        prop = self.player_data["rlv2"]["current"]["player"]["property"]
        self.record_node_fact("item_spend", itemId=GOLD, count=prop["gold"], source="scene")
        prop["gold"] = 0
        return None

    def select_hosted_scene(self, content, scene_id):
        known = self.recruit_slots()
        super().select_hosted_scene(content, scene_id)
        if self.recruit_slots() != known:
            # The client opens a ticket only from a RECRUIT above the scene.
            self.surface_new_tickets(known, "SCENE")


register_season_content("act12d6", "INCIDENT", Act12D6Incidents())
