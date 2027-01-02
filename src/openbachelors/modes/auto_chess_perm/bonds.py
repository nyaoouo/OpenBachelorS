"""act3autochess 卫戍协议:规程: the server's part of bond effects, `effects.Effect` entries."""

from ...util.run_random import weighted_sample
from . import board, effects, pieces, shop
from .effects import Effect
from .state import common_table


def _own_layers(run, effect):
    return run["game"]["layers"].get(effect.bond, 0)


def _per_layers(reward):
    """The hooks of a reward for every `layer` layers. Those gathered while the bond was not active count as soon as
    it gains more, or at the end of a rest phase."""
    def give(run, effect):
        kept, key = run["game"]["kept"], f"{effect.bond}:{effect.key}"
        reached, given = _own_layers(run, effect) // effect.params["layer"], kept.get(key, 0)
        kept[key] = reached
        if reached > given:
            reward(run, effect, (reached - given) * effect.params["count"])

    def layers(run, effect, bond, before, after):
        if bond == effect.bond:
            give(run, effect)

    return {"layers": layers, "prep_fin": give}


def _pay(run, effect, count):
    # Funds that come at the end of a rest phase would be lost with the rest of the round's.
    shop.gain_coins(run, count, later=run["game"]["ready"] is not None)


def _discount(run, effect, identifier, price):
    piece = pieces.catalog()[identifier]
    if effect.params["bond"] not in run["ownBonds"].get(str(piece.base), piece.bonds):
        return price
    steps = map(int, effect.params["layer_list"].split(","))
    return price - effect.params["discount"] * sum(_own_layers(run, effect) >= step for step in steps)


def _keep_discount(run, effect, *_):
    if _own_layers(run, effect) >= effect.params["layer"]:
        run["game"]["kept"]["charDiscount"] = effect.params["discount"]


def _keep_tiered_discount(run, effect, *_):
    layers, params = _own_layers(run, effect), effect.params
    if layers >= params["layer1"]:
        kept = run["game"]["kept"]
        kept["charDiscount"] = params["discount"]
        kept["discountBond"] = params["bond"] if layers < params["layer2"] else None


def _price_first_refresh(run, effect):
    game = run["game"]
    if game["thisRound"]["refreshes"] != 1 or _own_layers(run, effect) < effect.params["layer"]:
        return
    items = [good["chessIdentifier"] for good in game["goods"] if board.piece_of(good).is_item]
    game["thisRound"]["equipOffer"] = {
        "seq": game["refreshSeq"], "items": items[:effect.params["count"]], "price": effect.params["price"],
    }


def quoted_price(run, piece, identifier, price):
    """A permanent discount and a price quoted for one refresh survive the loss of their bonds."""
    game = run["game"]
    if not piece.is_item:
        bond = game["kept"].get("discountBond")
        if bond and bond not in run["ownBonds"].get(str(piece.base), piece.bonds):
            return price
        return price - game["kept"].get("charDiscount", 0)
    offer = game["thisRound"].get("equipOffer")
    if offer and offer["seq"] == game["refreshSeq"] and identifier in offer["items"]:
        return min(price, offer["price"])
    return price


def _maybe_free(run, effect):
    params = effect.params
    if effects.draws(run, "free refresh").random() < params["baseprob"] + params["prob"] * _own_layers(run, effect):
        run["game"]["freeRefresh"] += 1


def _maybe_free_at_start(run, effect):
    # Goods that lie there before the refill were frozen.
    if not run["game"]["goods"]:
        _maybe_free(run, effect)


def _show_shop_tier(run, effect):
    """Put an operator of the shop's level into the last slot when there is none."""
    game = run["game"]
    if _own_layers(run, effect) < effect.params["layer"]:
        return
    chars = [good for good in game["goods"] if not board.piece_of(good).is_item]
    fresh = [good for good in chars if not good["isFrozen"]]
    if fresh and all(board.piece_of(good).tier != game["shopLevel"] for good in chars):
        fits = shop.candidates(run, tier=game["shopLevel"])
        for identifier in weighted_sample(effects.draws(run, "shop tier"), fits):
            max(fresh, key=lambda good: good["slotId"])["chessIdentifier"] = identifier


def _repeat_traits(run, effect, char, event, times):
    if event == effect.params["event"] and _own_layers(run, effect) >= effect.params["layer"]:
        return max(times, effect.params["count"])
    return times


def _add_to_active(run, effect):
    params = effect.params
    many = board.bond_counts(run)[effect.bond][0] >= params["count"]
    board.add_layers(run, board.active_bonds(run), params["more_layer" if many else "layer"])


def _count_more(run, effect, bond, count):
    core = common_table()["bondInfoDict"][bond]["isPower"]
    return count + effect.params["count"] if core and count else count


ENTRIES = (
    Effect(id="bond_layer_gain_coin", **_per_layers(_pay)),
    Effect(
        id="bond_layer_added_reward_equip",
        **_per_layers(lambda run, effect, count: shop.gain_from(run, effect.params["pool"], count)),
    ),
    Effect(id="bond_goods_disc_tier2", price=_discount),
    Effect(id="bond_layer_char_goods_price_discount", layers=_keep_discount, gained=_keep_discount, prep_start=_keep_discount),
    Effect(
        id="bond_multi_layer_char_goods_price_bond_discount", layers=_keep_tiered_discount,
        gained=_keep_tiered_discount, prep_start=_keep_tiered_discount,
    ),
    Effect(id="bond_layer_refresh_shop_award_equip", refreshed=_price_first_refresh),
    Effect(id="bond_refresh_shop_next_free", prep_start=_maybe_free_at_start, refreshed=_maybe_free),
    Effect(id="bond_layer_shop_same_tier", drawn=_show_shop_tier),
    Effect(id="bond_layer_char_garrison_bonus", trait_times=_repeat_traits),
    Effect(id="bond_activated_add_layer", prep_fin=_add_to_active),
    Effect(id="other_bond_add_trigger_cnt", bond_count=_count_more),
)
