"""What the server does with the effects of relic table buffs: one entry per `buffs[].key`, shared by all themes.

A relic with a buff whose effect has no entry, or one which is not pooled, never drops at random.
"""
from collections.abc import Callable
from dataclasses import dataclass

from ...registry import Entry, Registry


@dataclass(frozen=True, kw_only=True)
class RelicEffect(Entry):
    """What the server does for one effect key; the id is the key of the official table."""

    # a battle buff the client does not read off every held item: the server sends it for the others
    sent: bool = False
    # False: the server applies it to a relic which is handed out, and the relic does not drop for it
    pooled: bool = True
    # a pool is built: (theme, fields, troop) -> whether the relic of this buff may drop
    droppable: Callable | None = None
    # a relic or squad with it is gained: (theme, prop, buff, is_band) -> ids of the relics a squad is handed
    picked_up: Callable | None = None
    # a shelf is priced: (fields) -> the ratio of a price it applies to
    price: Callable | None = None
    # the layer of its relic is recounted from what the run owns: (theme, current, fields) -> layer
    owned_layer: Callable | None = None
    # the server keeps the layer of its relic from `init` on; `counted_in` limits that to one theme
    counted: bool = False
    counted_in: str | None = None
    # a battle is finished: (fields, battle_type, won, perfect, counted) -> what the layer grows by
    battle_layer: Callable | None = None


@dataclass(frozen=True, kw_only=True)
class Relic(Entry):
    """A relic the shared code treats apart from what its buffs say; the id is the relic id."""

    # a route applies its effects itself, so the shared held-relic code passes it over
    own_route: bool = False
    # an event, a choice or a squad hands it out: it never drops at random
    handed_out: bool = False
    # at random it lies only on the shelf of the first floor
    first_floor: bool = False
    # a run which records its unlocks has it in the random pool, whatever its effects
    on_route: bool = False


ENTRIES = (
    # The client reads these off held RELIC and BAND items in battle; those of other items come from the server.
    *(RelicEffect(id=key, sent=True) for key in (
        "char_ability_new", "char_ability_new_at_root", "char_attribute_add", "char_attribute_mul",
        "char_skill", "deck_card_buff", "global_buff_normal",
        "global_buff_stack", "level_char_limit_add", "squad_attribute_add", "squad_attribute_mul", "zone_into_buff",
    )),
    # The client's RoguelikeBattleManager applies these by itself for a held relic.
    *(RelicEffect(id=key) for key in (
        "char_attribute_final_scaler", "char_random_target_attribute",
        "char_random_target_attribute_random_multi", "char_skill_cost_mul", "char_specific_target_attribute_cost",
        "char_squad_attribute_add", "char_squad_attribute_mul", "char_squad_attribute_mul_ex",
        "enemy_attribute_add", "enemy_attribute_mul", "global_buff_override_blackboard", "global_buff_stack_base_one",
        "global_buff_with_condition", "level_hidden_group_disable", "level_hidden_group_enable", "level_init_cost_add",
        "level_init_cost_add_by_squad", "level_life_point_add", "level_max_cost_add", "misc_insert_token_card",
        "misc_random_insert_token_card", "misc_shuffle_deck_cost",
    )),
    # The client multiplies these by a resource of the run or by the layer the server keeps for the relic.
    *(RelicEffect(id=key) for key in (
        "global_buff_layer", "layer_char_attribute_add", "layer_char_attribute_final_scaler",
        "layer_char_attribute_mul", "layer_char_random_target_attribute", "level_init_cost_add_by_layer",
    )),
    # The server applies these where their moment is, asking for the key among the held relics.
    *(RelicEffect(id=key) for key in (
        "add_node_refresh_count", "battle_extra_recruit", "battle_extra_recruit_ticket", "battle_extra_relic",
        "change_reward", "condition_node_into_reward", "direct_upgrade", "inspiration_extra_reward",
        "next_recruit_upgrade_char_buff", "node_into_reward", "player_level_rewards", "recruit_cost",
        "recruit_extra_prob", "up_reward",
    )),
)


def _effects():
    from . import chests, extra_drop, fail_protect, items, relic_gifts, relics
    from .act12d6 import relics as act12d6
    from .rogue_1 import relics as rogue_1
    from .rogue_2 import relics as rogue_2
    from .rogue_3 import relics as rogue_3
    from .rogue_4 import relics as rogue_4
    from .rogue_5 import relics as rogue_5
    from .rogue_6 import relics as rogue_6

    return (
        *ENTRIES, *items.EFFECTS, *relics.EFFECTS, *fail_protect.EFFECTS, *extra_drop.EFFECTS, *relic_gifts.EFFECTS,
        *chests.EFFECTS,
        *act12d6.EFFECTS,
        *rogue_1.EFFECTS, *rogue_2.EFFECTS, *rogue_3.EFFECTS, *rogue_4.EFFECTS, *rogue_5.EFFECTS, *rogue_6.EFFECTS,
    )


def _relics():
    from .act12d6 import relics as act12d6
    from .rogue_1 import relics as rogue_1
    from .rogue_2 import relics as rogue_2
    from .rogue_3 import relics as rogue_3
    from .rogue_4 import relics as rogue_4
    from .rogue_5 import relics as rogue_5
    from .rogue_6 import relics as rogue_6

    return (
        *act12d6.RELICS,
        *rogue_1.RELICS, *rogue_2.RELICS, *rogue_3.RELICS, *rogue_4.RELICS, *rogue_5.RELICS, *rogue_6.RELICS,
    )


RELIC_EFFECTS: Registry[RelicEffect] = Registry("rlv2-relic-effects", _effects)
RELICS: Registry[Relic] = Registry("rlv2-relics", _relics)
