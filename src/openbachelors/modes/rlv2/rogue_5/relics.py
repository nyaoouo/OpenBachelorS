"""rogue_5 岁的界园志异: its relics with play of their own, and what they give around its 通宝 and 岁兽残识."""
from ....util import run_random
from ..battle_report import reported_counter
from ..effects import Relic, RelicEffect
from ..game import roguelike_theme
from ..items import apply_run_resource
from ..relics import add_relic_layers, relic_fields
from .copper import LEVELS, coin_levels, count_level
from .memory import YAN_SCOPE
from .wrath import TOWER


THEME = "rogue_5"
SKY_CANDLE = "rogue_5_sky_ap"


def _held(current, key, *, squad=False):
    return relic_fields(roguelike_theme(THEME), current["inventory"], key, squad=squad)


def _in_range(fields, level, count):
    least, most = f"{level.lower()}_min", f"{level.lower()}_max"
    return (least not in fields or count >= fields[least]["value"]) and (
        most not in fields or count <= fields[most]["value"]
    )


def throw_rewards(current, keys, *, divine):
    """(item id, count) the squad and the relics pay for the kinds of coins in one throw.

    PRTS: each row pays once a throw, and the relics only for a throw whose coins take effect (`divine`).
    """
    bag = current["module"]["copper"]["bag"]
    thrown = [coin_levels(bag[key]["id"]) for key in keys]
    counts = {level: sum(level in levels for levels in thrown) for level in LEVELS}
    for fields in _held(current, "copper_draw_reward_lucky_level", squad=True):
        if (divine or "divine_type" not in fields) and all(_in_range(fields, *entry) for entry in counts.items()):
            yield fields["id"]["valueStr"], int(fields["count"]["value"])


def count_throw(current, keys):
    """Raise the layer of the relics which count throws, by more for a throw of one kind only."""
    theme, key = roguelike_theme(THEME), "layer_copper_draw"
    bag = current["module"]["copper"]["bag"]
    steps = 1 + sum(
        int(fields["rule_bonus"]["value"]) for fields in _held(current, key)
        if all(fields["rule_lucky_level_all"]["valueStr"] in coin_levels(bag[coin]["id"]) for coin in keys)
    )
    for _ in range(steps):
        add_relic_layers(theme, current, key)


def joined_rewards(current, coin_id):
    """(item id, count) the relics pay for a coin which joins the box."""
    for fields in _held(current, "copper_gain_reward"):
        if fields["lucky_level"]["valueStr"] in coin_levels(coin_id):
            yield fields["id"]["valueStr"], int(fields["count"]["value"])


def sky_candles(current, zone_from=None):
    """The candles the relics light on entering 岁兽残识; the entry counts for the relics which wear off by it.

    zone_from: the zone id of the floor left, which adds the squad's rows; some light one from one floor only.
    """
    add_relic_layers(roguelike_theme(THEME), current, "layer_teleport_in")
    return sum(
        int(fields["count"]["value"])
        for fields in _held(current, "secret_into_reward", squad=zone_from is not None)
        if fields["id"]["valueStr"] == SKY_CANDLE
        and ("zone_from" not in fields or fields["zone_from"]["valueStr"] == zone_from)
    )


def thrown_experience(current):
    """The factor on battle experience for the coins now thrown."""
    factor = 1
    for fields in _held(current, "battle_extra_exp_copper_draw"):
        factor += fields["ratio"]["value"] * count_level(current, fields["lucky_level"]["valueStr"], drawn=True)
    return factor


def bank_share(current):
    """Ingots an ending puts from the purse into the bank."""
    gold = current["player"]["property"]["gold"]
    return sum(
        min(int(fields["limit"]["value"]), int(gold * fields["ratio"]["value"] + 1e-4))
        for fields in _held(current, "game_pass_count_item_to_bank")
    )


def battle_life_cost(current, player_data, payload):
    """无封长盒 counts the 雕伥 still alive at game over, independently of kills."""
    return sum(
        int(fields["count"]["value"]) * reported_counter(player_data, payload, fields["event_args"]["valueStr"])
        for fields in _held(current, "battle_event_cost") if fields["id"]["valueStr"] == "rogue_5_hp"
    )


def _coins_owned(theme, current, fields):
    return count_level(current, fields["lucky_level"]["valueStr"])


def _own(theme, fields, troop):
    return theme["gameConst"]["goldItemId"] == f"{THEME}_gold"


def _lights_candles(theme, fields, troop):
    return fields["id"]["valueStr"] == SKY_CANDLE


def _double_one(theme, prop, buff, is_band):
    """三足金雏: one of the listed resources, drawn, is multiplied; hope as far as it is not spent."""
    fields = {field["key"]: field for _, field in buff["blackboard"]}
    kind = theme["items"][run_random.choice(fields["ids"]["valueStr"].split(","))]["type"]
    held = {
        "GOLD": prop["gold"], "SHIELD": prop["shield"],
        "POPULATION": prop["population"]["max"] - prop["population"]["cost"],
    }[kind]
    apply_run_resource(prop, kind, held * (int(fields["multiplier"]["value"]) - 1))
    return ()


EFFECTS = (
    RelicEffect(id="battle_event_cost", pooled=False),
    RelicEffect(id="item_rand_multiply", picked_up=_double_one),
    RelicEffect(id="wrath_pacify"),
    RelicEffect(id="layer_copper_owned", owned_layer=_coins_owned),
    RelicEffect(id="copper_draw_reward_lucky_level"),
    RelicEffect(id="copper_gain_reward"),
    RelicEffect(id="copper_pop_out_prob_base"),
    RelicEffect(id="battle_extra_exp_copper_draw"),
    RelicEffect(id="layer_copper_draw", counted=True),
    RelicEffect(id="layer_teleport_in", counted=True),
    RelicEffect(id="layer_battle_get_candle", counted=True),
    RelicEffect(id="layer_select_choice", counted=True),
    RelicEffect(id="secret_into_reward", droppable=_lights_candles),
    # What works in 岁兽残识 or on a way into it: only a run with one drops these, see on_route below.
    RelicEffect(id="layer_pass_sky_battle", counted=True, pooled=False),
    *(RelicEffect(id=key, pooled=False) for key in (
        "secret_into_reward_once", "spzone_node_rand_unlock", "node_finish_all_reward", "spzone_battle_temp_char",
        "portal_teleport", "unlock_system",
    )),
    RelicEffect(id="game_pass_count_item_to_bank", droppable=_own),
)

RELICS = (
    Relic(id=YAN_SCOPE, own_route=True),
    Relic(id=TOWER, handed_out=True),
    Relic(id="rogue_5_relic_richg_1", handed_out=True),
    # 四方绘料 and 四时丹青毫 come from 禳解 only (PRTS), that of a floor and that of 岁兽残识.
    *(Relic(id=f"rogue_5_relic_cardg_{number}", handed_out=True) for number in (1, 2)),
    # PRTS: 烟烛 lies at a fixed place of the first shop.
    Relic(id="rogue_5_relic_legacy_151", handed_out=True),
    # 镇陵哨: on the first shelf behind the first floor.
    Relic(id="rogue_5_relic_explore_13", handed_out=True),
    # 家常小炒, 罗德岛应急救援车, 子武剑, 午商梭, 申铸轮
    *(Relic(id=f"rogue_5_relic_explore_{number}", on_route=True) for number in (3, 4, 7, 8, 9)),
    # PRTS: these eight 典训 and the permission card lie only on the shelf of the first floor.
    *(Relic(id=f"rogue_5_relic_legacy_{number}", first_floor=True) for number in range(1, 10)),
)
