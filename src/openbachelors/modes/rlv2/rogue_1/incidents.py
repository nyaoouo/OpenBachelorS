"""rogue_1 傀影与猩红孤钻: the 不期而遇, but for the scenes at the end of a floor."""
from random import Random

from ...run_economy import economy
from ..effects import RELIC_EFFECTS
from ..game import roguelike_theme
from ..incident import IncidentNodes
from ..incident_events import option
from ..nodes import register_season_content
from ..relic_draw import draw_relics
from .capsule import TICKETS
from .relics import FEATHERS, relic_candidates
from .scene import DOLL, SCISSORS


SHOES = ("rogue_1_relic_m08", "rogue_1_relic_m09")
DOUBLE_TICKETS = tuple(f"rogue_1_recruit_ticket_double_{number}" for number in range(1, 5))
FEATHER_POOL, SHOE_POOL = "pool_rogue_1_feather", "pool_rogue_1_shoes"
TICKET_POOL, RELIC_POOL = "pool_rogue_1_double_ticket", "pool_rogue_1_relic"
SINGLE_TICKET_POOL = "pool_rogue_1_single_ticket"
RARE_RELIC_POOL = "pool_rogue_1_rare_relic"
POOLS = {
    FEATHER_POOL: FEATHERS, SHOE_POOL: SHOES, TICKET_POOL: DOUBLE_TICKETS, SINGLE_TICKET_POOL: TICKETS,
}
# Scene id -> how many of its options one visit shows, and the one which is always there besides.
OFFERS = {"scene_exchange_enter": (3, "choice_exchange_6"), "scene_6_1": (3, None)}
# Options which end in a relic the server may not support yet: offered only once every effect of it is.
ENDS_IN = {"choice_6_2": "rogue_1_relic_m12", "choice_bottle4_1": "rogue_1_relic_m15"}

FIRST_FLOORS, LATER_FLOORS = (2, 3, 4, 5), (3, 4, 5)
EVERY_FLOOR = (1, 2, 3, 4, 5)


def _event(name, floors, *options, when=None, effects=None, battle=None, outcomes=None, repeats=False, **scenes):
    """An event row; `scenes` maps the number of a later scene to its options."""
    enter = f"scene_{name}_enter"
    row = {"floors": floors, "scenes": {enter: options}}
    row["scenes"].update({f"scene_{name}_{number[1:]}": entries for number, entries in scenes.items()})
    row.update((key, spec) for key, spec in (
        ("when", when), ("effects", effects), ("battle", battle), ("outcomes", outcomes), ("repeats", repeats),
    ) if spec)
    return enter, row


def _battle_event(name, floors, stages):
    """An event whose first option leads to a battle on one of these stages, its second one away."""
    return _event(
        name, floors, option(f"choice_{name}_1"), option(f"choice_{name}_2"),
        battle={f"choice_{name}_3": stages}, _1=(option(f"choice_{name}_3"),),
    )


def _relic(number):
    return (f"rogue_1_relic_{number}", 1)


def _gold(count):
    return ("rogue_1_gold", count)


def _life(count):
    return ("rogue_1_hp", count)


def _hope(count):
    return ("rogue_1_population", count)


def _song(number):
    """The results of a request of 音乐挑战: each failed one makes the next likelier by 20 percent."""
    gift, silence = {"next": "scene_3_5"}, {"next": f"scene_3_{number}"}
    return ((20 * number, gift), (100 - 20 * number, silence)) if number < 5 else ((100, gift),)


# Floors and stages from PRTS 事件一览, amounts and chances from the choice descriptions of the topic table.
INCIDENTS = dict((
    _event(
        "side2", FIRST_FLOORS, option("choice_side2_1", costs=(_life(1),)), option("choice_side2_5"),
        when=("relic", DOLL),
        _1=(option("choice_side2_2", costs=(_life(1),)), option("choice_side2_5")),
        _2=(option("choice_side2_3", costs=(_life(1),)), option("choice_side2_5")),
        _3=(option("choice_side2_4", (_relic("m17"),)),),
    ),
    _event("side3", (4, 5), option("choice_side3_1", (_relic("m18"),)), when=("relic", SCISSORS)),
    _event("hp", EVERY_FLOOR, option("choice_hp_1", (_life(3),)), repeats=True),
    _event("gold", EVERY_FLOOR, option("choice_gold_1", (_gold(5),)), repeats=True),
    _event("population", EVERY_FLOOR, option("choice_population_1", (_hope(2),)), repeats=True),
    _event(
        "recruit1", FIRST_FLOORS,
        option("choice_recruit1_1", ((TICKET_POOL, 1),), (_gold(2),)),
        option("choice_recruit1_2", (("rogue_1_recruit_ticket_all", 1),), (_gold(5),)),
        option("choice_recruit1_3"),
    ),
    _event(
        "recruit2", LATER_FLOORS,
        option("choice_recruit2_1", ((TICKET_POOL, 1),)),
        option("choice_recruit2_2", (("rogue_1_recruit_ticket_all_premium", 1),), (_gold(8),)),
    ),
    _event("up1", (2,), option("choice_up1_1", (("rogue_1_upgrade_ticket_5star", 1),))),
    _event("up2", LATER_FLOORS, option("choice_up2_1", (("rogue_1_upgrade_ticket_all", 1),))),
    _event(
        "trade1", (1, 2),
        option("choice_trade1_1", (_gold(8),), (_life(2),)), option("choice_trade1_2"),
        repeats=True,
    ),
    _event(
        "trade2", FIRST_FLOORS,
        option("choice_trade2_1", (_hope(3),), (_gold(5),)), option("choice_trade2_2"),
    ),
    _event(
        "trade3", FIRST_FLOORS,
        option("choice_trade3_1", ((RELIC_POOL, 1),), (_hope(2),)), option("choice_trade3_2"),
    ),
    _event(
        "exchange", (4, 5),
        option("choice_exchange_1", (_life(8),), (_gold(10),)),
        option("choice_exchange_2", (_hope(6),), (_gold(10),)),
        option("choice_exchange_3", (_life(10),), (_hope(4),)),
        option("choice_exchange_4", (_hope(8),), (_life(5),)),
        option("choice_exchange_5", (_gold(15),), (_life(5),)),
        option("choice_exchange_6"),
    ),
    _event("1", LATER_FLOORS, option("choice_1_1", ((FEATHER_POOL, 1),), (_life(1),)), option("choice_1_2")),
    _event("2", LATER_FLOORS, option("choice_2_1", ((SHOE_POOL, 1),), (_gold(3),)), option("choice_2_2")),
    _event(
        "3", LATER_FLOORS,
        option("choice_3_1", costs=(_gold(3),)), option("choice_3_7"),
        outcomes={f"choice_3_{number}": _song(number) for number in range(1, 6)},
        **{
            f"_{number}": (option(f"choice_3_{number + 1}", costs=(_gold(3),)), option("choice_3_8"))
            for number in range(1, 5)
        },
        _5=(option("choice_3_6", (_relic("m03"),)),),
    ),
    _event(
        "4", LATER_FLOORS,
        option("choice_4_1", (_relic("m05"),)), option("choice_4_2", (_relic("m04"),)), option("choice_4_3"),
    ),
    _event(
        "5", LATER_FLOORS,
        option("choice_5_1", (_relic("m06"),)), option("choice_5_2"),
        effects={"choice_5_1": "spend_all_gold"},
    ),
    _event(
        "6", LATER_FLOORS,
        option("choice_6_1", costs=(_gold(4),)), option("choice_6_10"),
        _1=tuple(option(f"choice_6_{number}") for number in (2, 3, 4, 5)),
        _2=(option("choice_6_6", (_relic("m12"),)),),
        _3=(option("choice_6_7", (_relic("m10"),)),),
        _4=(option("choice_6_8", (_relic("m11"),)),),
        _5=(option("choice_6_9", (_gold(3),)),),
    ),
    _event(
        "blood1", EVERY_FLOOR,
        option("choice_blood1_1", (_relic("m07"),), (_life(3),)), option("choice_blood1_2", (_gold(4),)),
    ),
    _event(
        "blood2", FIRST_FLOORS,
        option("choice_blood2_1", (_gold(20),), gate=("relic", "rogue_1_relic_m07")),
        option("choice_blood2_2", (_hope(3),), (_life(2),)),
        option("choice_blood2_3", (_life(3),)),
    ),
    _event(
        "bottle1", FIRST_FLOORS,
        option("choice_bottle1_1", (_relic("m13"),)), option("choice_bottle1_2", (_hope(2),)),
    ),
    _event(
        "bottle2", FIRST_FLOORS,
        option("choice_bottle2_1", (_life(3),)), option("choice_bottle2_2", (_relic("m14"),)),
    ),
    _event(
        "bottle3", LATER_FLOORS,
        option("choice_bottle3_1", (_gold(15),), gate=("relic", "rogue_1_relic_m13")),
        option("choice_bottle3_2", ((RELIC_POOL, 1),), (_gold(6),)),
        option("choice_bottle3_3"),
    ),
    _event(
        "bottle4", (5,),
        option(
            "choice_bottle4_1", (_relic("m15"),),
            gate=("all", ("relic", "rogue_1_relic_m13"), ("relic", "rogue_1_relic_m14")),
        ),
        option("choice_bottle4_2", (_hope(3),), gate=("relic", "rogue_1_relic_m13")),
        option("choice_bottle4_3", (_gold(5),), gate=("relic", "rogue_1_relic_m14")),
        option("choice_bottle4_4"),
    ),
    _battle_event("bat1", (2,), tuple(f"ro1_e_1_{number}" for number in range(1, 5))),
    _battle_event("bat2", (3, 4), "ro1_ev_2"),
    _battle_event("bat3", (4,), "ro1_ev_1"),
    _battle_event("bat4", (4, 5), "ro1_ev_3"),
    _battle_event("t1", (1, 2), "ro1_t_1"),
    _battle_event("t2", (3,), "ro1_t_2"),
    _battle_event("t3", (4,), "ro1_t_3"),
    _battle_event("t4", (5,), "ro1_t_4"),
))


class PhantomIncidents(IncidentNodes):
    """INCIDENT content whose odds the difficulty changes."""

    def weight(self, route, enter):
        weight = super().weight(route, enter)
        for row in route.get_difficulty_buff_lst(route.player_data["rlv2"]["current"]["game"]["modeGrade"]):
            if row["key"] == "change_event_weight":
                fields = {field["key"]: field for field in row["blackboard"]}
                if enter in fields["events"]["valueStr"].split(","):
                    weight *= fields["ratio"]["value"]
        return weight


register_season_content("rogue_1", PhantomIncidents.kind, PhantomIncidents())


class EventRoute:
    """What the events above and the 幕间余兴 need beyond the shared incident engine."""

    def resolve_node_pool(self, pool_id, key):
        if pool_id in POOLS:
            return Random(key).choice(POOLS[pool_id])
        if pool_id in (RELIC_POOL, RARE_RELIC_POOL):
            pool = relic_candidates(self.theme_id, self.player_data["rlv2"]["current"])
            if pool_id == RARE_RELIC_POOL:
                pool = [relic for relic in pool if relic[1] != "NORMAL"] or pool
            return draw_relics(Random(key), pool, weights=economy("event.relic_rarity"))[0][0]
        return super().resolve_node_pool(pool_id, key)

    def node_effect(self, effect, key):
        if effect != "spend_all_gold":
            return super().node_effect(effect, key)
        prop = self.player_data["rlv2"]["current"]["player"]["property"]
        self.record_node_fact("item_spend", itemId="rogue_1_gold", count=prop["gold"], source="scene")
        prop["gold"] = 0
        return None

    def hosted_scene(self, content, scene_id):
        pending = super().hosted_scene(content, scene_id)
        if content.kind != "INCIDENT":
            return pending
        scene = pending["content"]["scene"]
        shown = self.shown_choices(scene_id, scene["choices"])
        for key in ("choices", "choiceAdditional"):
            scene[key] = {choice: value for choice, value in scene[key].items() if choice in shown}
        return pending

    def shown_choices(self, scene_id, choices):
        relics = roguelike_theme(self.theme_id)["relics"]
        shown = [
            choice for choice in choices
            if choice not in ENDS_IN or all(
                RELIC_EFFECTS.get(buff["key"]) is not None for _, buff in relics[ENDS_IN[choice]]["buffs"]
            )
        ]
        if scene_id not in OFFERS:
            return shown
        count, always = OFFERS[scene_id]
        drawn = [choice for choice in shown if choice != always]
        rng = Random(f"{self.procedural_seed()}:event-offer:{self.node_record_key()}:{scene_id}")
        picked = rng.sample(drawn, min(count, len(drawn)))
        return [choice for choice in shown if choice == always or choice in picked]

    def select_hosted_scene(self, content, scene_id):
        known = self.recruit_slots()
        super().select_hosted_scene(content, scene_id)
        if content.kind in ("INCIDENT", "ENTERTAINMENT") and self.recruit_slots() != known:
            # The client opens a ticket only from a RECRUIT above the scene.
            self.surface_new_tickets(known, "SCENE")
