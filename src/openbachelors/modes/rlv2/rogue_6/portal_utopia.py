"""乌托邦: what each of them does while the player is in its side floor."""
from collections.abc import Callable
from dataclasses import dataclass

from ....registry import Entry, Registry
from ..game import record_roguelike_fact
from ..items import apply_run_resource
from .incidents import GOLD
from .portal_redraw import redraw_portal_floor
from .portal_residents import mark_portal_residents, settle_portal_residents
from .portal_tired import note_duel_squad, rest_operators, tire_duel_squad
from .weather import _weather_buff


@dataclass(frozen=True, kw_only=True)
class Utopia(Entry):
    """One 乌托邦; the id is its key in `variationData`."""

    # added to every battle of the side floor: (buff key, *blackboard pairs) each; the tables have no such rows
    battle_rows: tuple = ()
    # its side floor is built, before cells are hidden: (manager, zone)
    floor_built: Callable | None = None
    # the player stands on the start cell: (manager, current)
    entered: Callable | None = None
    # the player moved to another cell, before its page opens: (manager, current)
    moved: Callable | None = None
    # a battle on a node was won, before its reward page opens: (manager, current, node)
    battle_won: Callable | None = None
    # a node is finished for the first time, right before its cell is marked: (manager, current, node)
    node_finished: Callable | None = None
    # the player goes back to the forest: (manager, current)
    left: Callable | None = None


def _pay_ingots(count, kind=None):
    """The payment for each finished node, or only for those of one kind."""
    def pay(manager, current, node):
        if kind is not None and manager.node_type_name(node) != kind:
            return
        apply_run_resource(current["player"]["property"], "GOLD", count)
        record_roguelike_fact(
            manager.player_data, "item_gain", itemId=GOLD, count=count, source="utopia",
        )
    return pay


_ENTRIES = (
    Utopia(id="variation_1", battle_rows=(
        ("char_attribute_mul", ("atk", 0.5)),
        ("char_ability_new", ("key", "rogue_6_wooden_weather_1"), ("range_id", "x-4"), ("damage_scale", 0.2)),
    )),
    Utopia(id="variation_2", battle_rows=(
        ("char_skill_cost_mul", ("scale", 0.6)),
        ("global_buff_normal", ("key", "rogue_6_wooden_weather_2"), ("cooldown", 3), ("scale", 1)),
    )),
    Utopia(id="variation_3", battle_rows=(
        ("global_buff_normal", ("key", "rogue_6_wooden_weather_3"), ("enemy_damage", 0.005), ("ally_damage", 0.03)),
    )),
    Utopia(id="variation_4", battle_rows=((
        "char_ability_new", ("key", "rogue_6_wooden_weather_4"),
        ("rogue_6_wooden_weather_4[real].attack_speed", 30), ("rogue_6_wooden_weather_4[down].attack_speed", -50),
    ),)),
    Utopia(id="variation_5", moved=redraw_portal_floor),
    Utopia(id="variation_6", floor_built=settle_portal_residents, entered=mark_portal_residents),
    # The client counts the held ingots at the start of a battle.
    Utopia(id="variation_7", node_finished=_pay_ingots(10), battle_rows=((
        "global_buff_normal", ("key", "rogue_6_wooden_weather_7"), ("value", 1), ("atk", 0.004), ("max_hp", 0.01),
        ("atk_max", 0.4), ("max_hp_max", 1),
    ),)),
    Utopia(
        id="variation_8", battle_won=note_duel_squad, node_finished=tire_duel_squad, left=rest_operators,
    ),
    Utopia(id="variation_9", node_finished=_pay_ingots(5, "SACRIFICE")),
)
UTOPIAS: Registry[Utopia] = Registry("rlv2-utopias", lambda: _ENTRIES)


def utopia_buffs(utopia):
    return [_weather_buff(key, *values) for key, *values in utopia.battle_rows]


def utopias_met(record):
    """The 乌托邦 of all side floors of a run; the record of an older run names only its last one."""
    return record.get("met", [record["variation"]]) if record else []
