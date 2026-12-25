"""rogue_5 岁的界园志异: its relics with play of their own, and what they give around its 通宝 and 岁兽残识."""
from ..effects import Relic, RelicEffect
from ..game import roguelike_theme
from ..relics import add_relic_layers, relic_fields
from .copper import LEVELS, coin_levels, count_level
from .memory import YAN_SCOPE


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


def sky_candles(current):
    """The candles the relics light on entering 岁兽残识; the entry counts for the relics which wear off by it."""
    add_relic_layers(roguelike_theme(THEME), current, "layer_teleport_in")
    return sum(
        int(fields["count"]["value"]) for fields in _held(current, "secret_into_reward")
        if fields["id"]["valueStr"] == SKY_CANDLE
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


def _coins_owned(theme, current, fields):
    return count_level(current, fields["lucky_level"]["valueStr"])


def _own(theme, fields, troop):
    return theme["gameConst"]["goldItemId"] == f"{THEME}_gold"


def _lights_candles(theme, fields, troop):
    return fields["id"]["valueStr"] == SKY_CANDLE


EFFECTS = (
    RelicEffect(id="layer_copper_owned", owned_layer=_coins_owned),
    RelicEffect(id="copper_draw_reward_lucky_level"),
    RelicEffect(id="copper_gain_reward"),
    RelicEffect(id="copper_pop_out_prob_base"),
    RelicEffect(id="battle_extra_exp_copper_draw"),
    RelicEffect(id="layer_copper_draw", counted=True),
    RelicEffect(id="layer_teleport_in", counted=True),
    RelicEffect(id="layer_battle_get_candle", counted=True),
    RelicEffect(id="secret_into_reward", droppable=_lights_candles),
    RelicEffect(id="game_pass_count_item_to_bank", droppable=_own),
)

RELICS = (
    Relic(id=YAN_SCOPE, own_route=True),
    Relic(id="rogue_5_relic_richg_1", handed_out=True),
    # PRTS: 烟烛 lies at a fixed place of the first shop.
    Relic(id="rogue_5_relic_legacy_151", handed_out=True),
    # PRTS: these eight 典训 and the permission card lie only on the shelf of the first floor.
    *(Relic(id=f"rogue_5_relic_legacy_{number}", first_floor=True) for number in range(1, 10)),
)
