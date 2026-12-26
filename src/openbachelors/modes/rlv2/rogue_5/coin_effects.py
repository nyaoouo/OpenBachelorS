"""rogue_5 岁的界园志异: what a row of a 通宝 does, by the effect key of the table."""
from collections.abc import Callable
from dataclasses import dataclass

from ....registry import Entry, Registry
from ..game import roguelike_theme
from ..items import apply_run_resource
from ..relics import level_rewards
from .copper import copper_data, change_coin, copper_effects, count_level
from .relics import SKY_CANDLE
from .squads import squad_relic


THEME = "rogue_5"
# Pools of the table without contents; LOCAL: the coins a battle can drop, of one kind if given.
COIN_POOLS = {"pool_reroll_copper": None, "pool_reroll_copper_high": "HIGH", "pool_reroll_copper_low": "LOW"}
# LOCAL: these pools of the table have no contents either and stand for any relic the run may still find.
RELIC_POOLS = frozenset(("pool_relic_rdm", "pool_battle_1", "pool_sacrifice_rdm"))
# Run progress in the stash state: candles which wait for the next way into 岁兽残识.
SKY_CANDLES = "skyCandles"
SKY_OPENERS = "skyOpeners"  # likewise the items which open nodes of it
NODE_OPENER = "rogue_5_copper_buff_U_6_sp"  # 载道远
REST_MEAL = "ro5_rest_update_lv"
NO_EXPERIENCE, VERTICAL_PATH = "BATTLE_NO_EXP", "MOVE_ADD_VERTICAL_PATH"


@dataclass(frozen=True, kw_only=True)
class CoinEffect(Entry):
    """What applies one effect key of a coin; the id is the key of the official table."""

    # triggers of the rows the server applies; empty = the client reads the row off a thrown coin by itself
    triggers: tuple[str, ...] = ()
    # a coin is asked for: (fields) -> whether this row is served; None = every one
    served: Callable | None = None
    # a coin is thrown, joins the box or leaves it: (route, current, coin, fields, place) -> items gained
    paid: Callable | None = None


def spendable(current, item_id):
    """What the run can give of an item: life never falls below 1."""
    prop = current["player"]["property"]
    kind = roguelike_theme(THEME)["items"][item_id]["type"]
    return {"GOLD": prop["gold"], "HP": prop["hp"]["current"] - 1, "HPMAX": prop["hp"]["max"] - 1}[kind]


def _give(route, current, coin, fields, place):
    count = int(fields["count"]["value"])
    if "per_lucky_level_drawn" in fields:
        count *= count_level(current, fields["per_lucky_level_drawn"]["valueStr"], drawn=True)
    return route.gain_from_coin(current, fields["id"]["valueStr"], count, place)


def _take(route, current, coin, fields, place):
    route.spend_for_coin(current, fields["id"]["valueStr"], int(fields["count"]["value"]))
    return []


def _give_per_held(route, current, coin, fields, place):
    held = spendable(current, fields["id_a"]["valueStr"]) // int(fields["divisor"]["value"])
    count = min(int(fields["limit_max"]["value"]), held)
    return route.gain_from_coin(current, fields["id_b"]["valueStr"], count, place)


def _trade(route, current, coin, fields, place):
    price, item_id = int(fields["per_a"]["value"]), fields["id_a"]["valueStr"]
    count = min(int(fields["limit_cost"]["value"]), spendable(current, item_id)) // price
    route.spend_for_coin(current, item_id, count * price)
    return route.gain_from_coin(current, fields["id_b"]["valueStr"], count * int(fields["per_b"]["value"]), place)


def _give_layers(route, current, coin, fields, place):
    count = coin["layer"] * int(fields["count"]["value"])
    return route.gain_from_coin(current, fields["id"]["valueStr"], count, place)


def _wait_for_sky(route, current, coin, fields, place):
    state, item_id, count = route.stash_state(), fields["id"]["valueStr"], int(fields["count"]["value"])
    if item_id == SKY_CANDLE:
        state[SKY_CANDLES] = state.get(SKY_CANDLES, 0) + count
    else:
        state.setdefault(SKY_OPENERS, []).extend([item_id] * count)
    return []


def _set_count_down(route, current, coin, fields, place):
    coin["countDown"] = int(fields["count"]["value"])
    return []


def exchange_coin(coin, coin_id):
    """A replacement joins the box with its own refresh count."""
    change_coin(coin, coin_id)
    for fields in copper_effects(coin_id, "copper_gain_count_down", "GAIN"):
        coin["countDown"] = int(fields["count"]["value"])


def _change_unthrown(route, current, coin, fields, place):
    from .coin_gain import exchanged_coins

    bag, level = current["module"]["copper"]["bag"], COIN_POOLS[fields["id"]["valueStr"]]
    unthrown = {key: level for key, other in bag if not other["isDrawn"]}
    for key, coin_id in exchanged_coins(bag, unthrown, place).items():
        exchange_coin(bag[key], coin_id)
    return []


def _raise_level(route, current, coin, fields, place):
    """The next command level with what it brings; the experience toward it is kept."""
    theme, prop = roguelike_theme(THEME), current["player"]["property"]
    for _ in range(int(fields["level"]["value"])):
        level = prop["level"] + 1
        if level > prop["maxLevel"]:
            break
        row = theme["detailConst"]["playerLevelTable"][str(level)]
        prop["level"] = level
        if level == prop["maxLevel"]:
            prop["exp"] = 0
        for kind, count in (
            ("POPULATION", row["populationUp"]), ("SQUAD_CAPACITY", row["squadCapacityUp"]), ("HPMAX", row["maxHpUp"]),
        ):
            if count:
                apply_run_resource(prop, kind, count)
        for item_id, count in level_rewards(theme, current["inventory"], level - 1, level):
            apply_run_resource(prop, theme["items"][item_id]["type"], count)
    return []


def _known_target(fields):
    target = fields["id"]["valueStr"]
    return target in COIN_POOLS or target in copper_data()


def _known_system(fields):
    return fields["type"]["valueStr"] in (NO_EXPERIENCE, VERTICAL_PATH)


_ENTRIES = (
    *(CoinEffect(id=key) for key in (
        "char_ability_new", "char_attribute_add", "char_attribute_mul", "char_random_target_attribute",
        "char_skill_cost_mul", "enemy_ability_new", "enemy_attribute_add", "enemy_attribute_mul", "global_buff_layer",
        "global_buff_normal", "layer_char_attribute_add", "layer_char_attribute_mul", "level_char_limit_add",
        "level_cost_increase_time_mul", "level_hidden_group_disable", "level_hidden_group_enable",
        "level_init_cost_add", "level_life_point_add", "misc_add_env_system", "misc_insert_token_card",
        "misc_shuffle_deck_atk",
    )),
    CoinEffect(id="immediate_reward", triggers=("TAKE_OUT", "GAIN", "COST"), paid=_give),
    CoinEffect(id="immediate_cost", triggers=("TAKE_OUT", "GAIN"), paid=_take),
    CoinEffect(id="count_a_extra_b", triggers=("TAKE_OUT",), paid=_give_per_held),
    CoinEffect(id="convert_a_to_b", triggers=("TAKE_OUT", "COST"), paid=_trade),
    CoinEffect(id="copper_layer_reward", triggers=("COST",), paid=_give_layers),
    CoinEffect(id="player_level_up", triggers=("TAKE_OUT",), paid=_raise_level),
    CoinEffect(id="copper_gain_count_down", triggers=("GAIN", "TAKE_OUT"), paid=_set_count_down),
    CoinEffect(id="copper_clear_count_down", triggers=("PUT_BACK",)),
    CoinEffect(id="expedition_extra_pool_reward", triggers=("GAIN",)),
    CoinEffect(
        id="set_force_reroll_type_copper", triggers=("TAKE_OUT",),
        served=lambda fields: fields["node_type"]["valueStr"] in ("EXPEDITION", "BATTLE_SHOP", "PORTAL"),
    ),
    CoinEffect(
        id="secret_into_reward_once", triggers=("GAIN", "TAKE_OUT"), paid=_wait_for_sky,
        served=lambda fields: fields["id"]["valueStr"] in (SKY_CANDLE, NODE_OPENER),
    ),
    # Thrown it changes the coins left in the box here; the put back of CoinMoments asks for the other trigger.
    CoinEffect(
        id="copper_exchange_cond", triggers=("TAKE_OUT", "PUT_BACK"), paid=_change_unthrown, served=_known_target,
    ),
    # The moments of these ask for the key among the coins in force.
    CoinEffect(id="copper_exchange", triggers=("PUT_BACK",), served=_known_target),
    CoinEffect(id="unlock_system", triggers=("GAIN",), served=_known_system),
    CoinEffect(
        id="set_choice_dynamic_param", triggers=("TAKE_OUT", "PUT_BACK", "COST"),
        served=lambda fields: fields["key"]["valueStr"] == REST_MEAL,
    ),
    *(CoinEffect(id=key, triggers=("TAKE_OUT", "GAIN")) for key in (
        "copper_unlock_layer", "battle_extra_drop", "node_finish_reward", "node_finish_cost", "node_extra_exp",
    )),
    *(CoinEffect(id=key, triggers=("TAKE_OUT",)) for key in (
        "change_reward", "copper_pop_out_prob", "battle_extra_reward", "battle_event_drop_extra", "gift_on_buy",
        "gift_on_sacrifice", "extra_gain_on_gain_add", "shop_discount_rarity",
    )),
)

COIN_EFFECTS: Registry[CoinEffect] = Registry("rlv2-coin-effects", lambda: _ENTRIES)


def copper_supported(coin_id):
    """Whether the client or the server applies every effect of a coin."""
    theme = roguelike_theme(THEME)
    for _, item_id in copper_data()[coin_id]["buffItemIdList"]:
        for _, buff in theme["relics"][item_id]["buffs"]:
            effect = COIN_EFFECTS.get(buff["key"])
            if effect is None:
                return False
            fields = {field["key"]: field for _, field in buff["blackboard"]}
            trigger = fields["trig_type"]["valueStr"] if "trig_type" in fields else "TAKE_OUT"
            if effect.triggers and trigger not in effect.triggers:
                return False
            if effect.served is not None and not effect.served(fields):
                return False
    return True


def draw_relics(route, current, pool_id, count, place):
    """Take relics of a pool into the run; returns the ids. One which opens a ticket needs a scene and is left out."""
    drawn = []
    for number in range(count):
        item_id = squad_relic(current, pool_id, f"{place}:relic:{number}")
        if item_id is not None:
            route.add_run_relic(item_id)
            drawn.append(item_id)
    return drawn
