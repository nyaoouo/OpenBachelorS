"""act3autochess 卫戍协议:规程: the server's part of operator traits, `effects.TraitKind` entries."""

from ...util.run_random import weighted_sample
from . import board, effects, pieces, shop
from .effects import TraitKind
from .state import season_table
from .wire import GOODS_EFFECT


GAIN = "SERVER_GAIN"


# Layers

def _add(run, trait, bonds, count):
    """The texts ask for an active bond everywhere but at <获得时>."""
    board.add_layers(run, bonds, count, only_active=trait.event != GAIN)


def _layers(count_of):
    """A trait that adds `count_of(run, char, trait)` layers to the bonds it names, or to those of its operator."""
    def fire(run, char, trait):
        count = count_of(run, char, trait)
        limit = trait.params.get("max", trait.params.get("max_layer"))
        if limit is not None:
            # The limit is one of the round, however often the trait fires.
            added, key = run["game"]["thisRound"], f"{char['instId']}:{trait.id}"
            count = min(count, limit - added.get(key, 0))
            added[key] = added.get(key, 0) + count
        named = trait.params.get("bond", "SELF")
        _add(run, trait, board.bonds_of(run, char) if named == "SELF" else named.split(","), count)

    return fire


def _multiple_bonds(run, char, trait):
    bonds = trait.params["bond"].split(",")
    counts = map(int, trait.params["count"].split(","))
    for bond, count in zip(bonds, counts, strict=True):
        _add(run, trait, [bond], count)


def _layers_each(chars_of, count_of=lambda other, trait: trait.params["count"]):
    """A trait that adds `count_of(other, trait)` layers to the bonds of each operator of `chars_of`."""
    def fire(run, char, trait):
        for other in chars_of(run, char, trait):
            _add(run, trait, board.bonds_of(run, other), count_of(other, trait))

    return fire


def _count(run, char, trait):
    return trait.params["count"]


def _gained(run):
    """The operators that came in this round."""
    gained = run["game"]["thisRound"]["gained"]
    return sum(count for identifier, count in gained.items() if not pieces.catalog()[int(identifier)].is_item)


def _by_method(run, char, trait):
    fielded = board.fielded(run)
    bond = trait.params["bond"].split(",")[0]
    return trait.params["multi"] * {
        "shoplv": run["game"]["shopLevel"],
        "hand_count": len(board.in_hand(run)),
        "round_gain_char": _gained(run),
        "same_row": sum(
            board.on_board(char) and other["position"] >> 16 == char["position"] >> 16 for other in fielded
        ),
        "same_bond_diff_lv": len({
            board.piece_of(other).tier for other in fielded if bond in board.bonds_of(run, other)
        }),
    }[trait.params["add_method"]]


def _by_alive(run, char, trait):
    game = run["game"]
    alive = game["thisRound"].get("alive")
    fielded = board.fielded(run)
    # A leader round reports no operators.
    return trait.params["count"] * sum(alive is None or other["instId"] in alive for other in fielded)


def _by_items(run, char, trait):
    return trait.params["count"] * sum(bool(other["equipInstIds"]) for other in board.fielded(run))


def _by_sale_prices(run, char, trait):
    return trait.params["multi"] * sum(other["soldPrice"] for other in board.fielded(run))


def _by_coins(run, char, trait):
    return run["game"]["thisRound"]["coinCost"] // trait.params["count"] * trait.params["layer"]


def _by_refreshes(run, char, trait):
    return run["game"]["thisRound"]["refreshes"] * trait.params["multiplier"]


def _at_refresh(run, char, trait):
    return trait.params["layer"] if run["game"]["thisRound"]["refreshes"] == trait.params["refresh_cnt"] else 0


def _beside(run, char, trait):
    """The operator and the one in front of it or behind it."""
    other = board.ahead(run, char, 1 if trait.params["dir"] == "front" else -1)
    return [char] if other is None else [char, other]


def _add_to_highest(run, char, trait):
    layers, table = run["game"]["layers"], season_table()["bondInfoDict"]
    active = [bond for bond in board.active_bonds(run) if not table[bond]["noStack"]]
    if active:
        _add(run, trait, [max(active, key=lambda bond: layers.get(bond, 0))], trait.params["count"])


def _random_active(run, char, trait):
    table = season_table()["bondInfoDict"]
    active = [bond for bond in board.active_bonds(run) if not table[bond]["noStack"]]
    if active:
        rng = effects.draws(run, trait.kind)
        for _ in range(trait.params["rand_count"]):
            board.add_layers(run, [rng.choice(active)], trait.params["count"])


def _highest_by_tier(run, char, trait):
    layers, table = run["game"]["layers"], season_table()["bondInfoDict"]
    active = [bond for bond in board.active_bonds(run) if not table[bond]["noStack"]]
    if active:
        bond = max(active, key=lambda key: layers.get(key, 0))
        tiers = {board.piece_of(other).tier for other in board.fielded(run) if bond in board.bonds_of(run, other)}
        board.add_layers(run, [bond], len(tiers) * trait.params["multi"])


def _front_line(run, char, trait):
    """All occupied tiles along the facing direction, even beyond an empty tile."""
    row, col = divmod(char["position"], 1 << 16)
    dr, dc = board.AHEAD[char["direction"]]
    for other in board.fielded(run):
        r, c = divmod(other["position"], 1 << 16)
        if (c == col and (r - row) * dr > 0) or (r == row and (c - col) * dc > 0):
            yield other


def _keep_layers(count_of):
    """A trait that makes temporary layers of the fight lasting ones."""
    def fire(run, char, trait):
        bond, layers = trait.params["bond"], run["game"]["tempLayers"]
        count = min(count_of(run, char, trait), layers.get(bond, 0))
        layers[bond] = layers.get(bond, 0) - count
        board.add_layers(run, [bond], count)

    return fire


def _by_members(run, char, trait):
    return trait.params["count"] * sum(
        trait.params["bond2"] in board.bonds_of(run, other) for other in board.fielded(run)
    )


# Traits that grow each time, or each `n` times, one of their operators came in

def _grown(run, piece, trait):
    params, fired = trait.params, run["game"]["kept"].get(f"{trait.kind}:{piece.base}", 0)
    return params["count"] + min(fired // params.get("n", 1) * params["delta_count"], params["max_count"])


def _growing(use):
    def fire(run, char, trait):
        piece, kept = board.piece_of(char), run["game"]["kept"]
        count, key = _grown(run, piece, trait), f"{trait.kind}:{piece.base}"
        kept[key] = kept.get(key, 0) + 1
        use(run, trait, count)

    return fire


def _add_grown(run, trait, count):
    _add(run, trait, [trait.params["bond"]], count)


def _refresh_free(run, trait, count):
    run["game"]["freeRefresh"] += count


# Pieces and funds

def _give(run, char, trait):
    for _ in range(trait.params["count"]):
        shop.gain(run, pieces.identifier_of(trait.params["chess"]))


def _give_from_pool(run, char, trait):
    shop.gain_from(run, trait.params["pool"], trait.params["count"])


def _give_on_rounds(run, char, trait):
    if str(run["game"]["round"]) in trait.params["round_list"].split(","):
        _give_from_pool(run, char, trait)


def _give_item(run, char, trait):
    shop.gain_any(run, items=True, max_tier=run["game"]["shopLevel"])


def _give_from_largest_bond(run, char, trait):
    """An operator of the bond with the most operators; another than the trait's own, up to the shop level."""
    own, found = board.piece_of(char).base, {}
    for bond, (count, _) in board.bond_counts(run).items():
        fits = shop.candidates(run, max_tier=run["game"]["shopLevel"], bond=bond)
        fits.pop(own, None)
        if count and fits:
            found.setdefault(count, []).append(fits)
    if found:
        rng = effects.draws(run, "largest bond")
        shop.gain(run, weighted_sample(rng, rng.choice(found[max(found)]))[0])


def _pay_later(run, char, trait):
    shop.gain_coins(run, trait.params["count"], later=True)


def _pay_with_bond(run, char, trait):
    if board.on_board(char) or set(trait.params["bond"].split(",")).intersection(board.active_bonds(run)):
        _pay_later(run, char, trait)


def _raise_sale_price(run, char, trait):
    limit = board.piece_of(char).sold_price + trait.params["max"]
    char["soldPrice"] = max(char["soldPrice"], min(char["soldPrice"] + trait.params["count"], limit))


def _set_sale_price(run, char, trait):
    char["soldPrice"] = trait.params["price"]


def _plan_refresh(run, char, trait):
    shop.plan_refresh(run, {"bond": trait.params["bond"]}, trait.params["count"])


def _recruit(run, char, trait):
    fits = shop.pool(run, trait.params[f"pool{run['game']['shopLevel']}"])
    shop.offer(run, weighted_sample(effects.draws(run, "recruit"), fits, shop.REWARD_CHOICES), kind=GOODS_EFFECT)


def _upgrade_items(run, char, trait):
    for item in board.worn(run, char):
        merged = board.piece_of(item).merged
        if merged is not None:
            shop.discard(run, item)
            shop.equip(run, char["instId"], shop.gain(run, merged)["instId"], False, 0)


# Traits of other operators

def _trigger_ahead(run, char, trait):
    if trait.params.get("scope") == "farright":
        event = trait.params["event"]
        for other in sorted(board.fielded(run), key=lambda row: row["position"], reverse=True):
            if any(
                own.event == event and (entry := effects.TRAITS.get(own.kind)) is not None
                and entry.fire is not None and board._condition_holds(run, other, own)
                for own in board.piece_of(other).traits
            ):
                board.fire_traits(run, event, [other])
                break
        return
    others = [board.ahead(run, char, step + 1) for step in range(trait.params.get("count", 1))]
    board.fire_traits(run, trait.params["event"], [other for other in others if other is not None])


def _act_as_ahead(run, char, trait):
    if not board.on_board(char):
        return
    other = board.ahead(run, char)
    for own in board.piece_of(other).traits if other is not None else ():
        if own.event != trait.event or own.kind == trait.kind:
            continue
        entry = effects.TRAITS.get(own.kind)
        if entry is not None and entry.fire is not None and board._condition_holds(run, char, own):
            entry.fire(run, char, own)


ENTRIES = (
    TraitKind(id="SERVER_ADD_BOND", fire=_layers(_count)),
    TraitKind(id="SERVER_ADD_MULTIPLE_BOND", fire=_multiple_bonds),
    TraitKind(id="SERVER_ADD_BOND_CHESS_ALL", fire=_layers(_count)),
    TraitKind(
        id="SERVER_ADD_BOND_METHOD", fire=_layers(_by_method),
        shown=lambda run, piece, trait: _gained(run) if trait.params["add_method"] == "round_gain_char" else None,
    ),
    TraitKind(id="SERVER_ADD_ACTIVATED_BOND_BY_ALIVE_CHAR", fire=_layers(_by_alive)),
    TraitKind(id="SERVER_ADD_BOND_BOARD_EQUIP_CHAR", fire=_layers(_by_items)),
    TraitKind(id="SERVER_ADD_BOND_BOARD_SELL_PRICE", fire=_layers(_by_sale_prices)),
    TraitKind(
        id="SERVER_ADD_BOND_ROUND_COIN_COST", fire=_layers(_by_coins),
        shown=lambda run, piece, trait: run["game"]["thisRound"]["coinCost"],
    ),
    TraitKind(
        id="SERVER_ADD_REFRESH_CNT_MULTIPLIER_BOND_LAYER", fire=_layers(_by_refreshes),
        shown=lambda run, piece, trait: run["game"]["thisRound"]["refreshes"],
    ),
    TraitKind(id="SERVER_GAIN_BOND_LAYER_BY_REFRESH_CNT", fire=_layers(_at_refresh)),
    TraitKind(id="SERVER_ADD_BOND_ACTIVATED_MOST_LAYER", fire=_add_to_highest),
    TraitKind(id="SERVER_ADD_BOND_ACTIVATED_RANDOM", fire=_random_active),
    TraitKind(id="SERVER_ADD_ACT_BOND_DIFF_LV_MOST_LAYER", fire=_highest_by_tier),
    TraitKind(id="SERVER_ADD_BOND_FRONT_ALL_LAYER", fire=_layers_each(_front_line)),
    TraitKind(id="SERVER_ADD_BOND_IN_HAND", fire=_layers_each(lambda run, char, trait: board.in_hand(run))),
    TraitKind(id="SERVER_ADD_BOND_POSITION", fire=_layers_each(_beside)),
    TraitKind(
        id="SERVER_ADD_BOND_POSITION_COUNT_SELL_PRICE",
        fire=_layers_each(_beside, lambda other, trait: other["soldPrice"] * trait.params["multi"]),
    ),
    TraitKind(id="SERVER_CONVERT_TEMP_BOND", fire=_keep_layers(_count)),
    TraitKind(id="SERVER_CONVERT_TEMP_BOND_BY_BOND_CHAR", fire=_keep_layers(_by_members)),
    TraitKind(id="SERVER_ADD_BOND_UPGRADE_LAYER", fire=_growing(_add_grown), shown=_grown),
    TraitKind(id="SERVER_GAIN_FREE_REFRESH_UPGRADE_COUNT", fire=_growing(_refresh_free), shown=_grown),
    TraitKind(
        id="SERVER_GAIN_FREE_REFRESH_COUNT",
        fire=lambda run, char, trait: _refresh_free(run, trait, trait.params["count"]),
    ),
    TraitKind(id="SERVER_GAIN_EQUIP", fire=_give),
    TraitKind(id="SERVER_GAIN_CHAR", fire=_give),
    TraitKind(id="SERVER_GAIN_RANDOM_EQUIP", fire=_give_item),
    TraitKind(id="SERVER_GAIN_RANDOM_EQUIP_CHESS_IN_POOL", fire=_give_on_rounds),
    TraitKind(id="SERVER_POOL_CHAR", fire=_give_from_pool),
    TraitKind(id="SERVER_POOL_EQUIP", fire=_give_from_pool),
    TraitKind(id="SERVER_MOST_BOND", fire=_give_from_largest_bond),
    TraitKind(id="SERVER_ONCE_GOLD", fire=_pay_later),
    TraitKind(id="SERVER_ONCE_GOLD_WITH_BOND_CONDITION", fire=_pay_with_bond),
    # The table says 2, the text the player reads 1.
    TraitKind(id="SERVER_CHESS_PRICE", price=lambda run, trait, price: 1),
    TraitKind(id="SERVER_SELF_SELL_PRICE_DELTA", fire=_raise_sale_price),
    TraitKind(id="SERVER_SELF_SELL_PRICE_FIXED", fire=_set_sale_price),
    TraitKind(id="SERVER_GAIN_SPECIAL_REFRESH_BOND_CHAR", fire=_plan_refresh),
    TraitKind(id="SERVER_SELL_CHESS_GAIN_SPECIAL_GOODS", fire=_recruit),
    TraitKind(id="SERVER_UPGRADE_SELF_EQUIP", fire=_upgrade_items),
    TraitKind(id="SERVER_TRIGGER_ANOTHER", fire=_trigger_ahead),
    TraitKind(id="SERVER_TRIGGER_FRONT_COUNT", fire=_trigger_ahead),
    TraitKind(id="SERVER_FRONT_SAME_EFFECT_PREP_START", fire=_act_as_ahead),
    TraitKind(id="SERVER_FRONT_SAME_EFFECT_PREP_FIN", fire=_act_as_ahead),
)
