"""act3autochess 卫戍协议:规程: the funds, the stock, the shop, and every way a piece comes or goes."""

from ...util.run_random import weighted_sample
from . import board, effects, pieces
from .state import rules, season_table
from .wire import GOODS_REWARD, GameState


MAX_COIN = 255
REWARD_CHOICES = 3


# Funds

def gain_coins(run, count, *, later=False):
    """Pay `count` out now, or at the start of the next rest phase when this is none or `later` is set."""
    game = run["game"]
    key = "nextCoin" if later or game["state"] != GameState.PREPARE else "coin"
    game[key] = min(game[key] + count, MAX_COIN)


def spend(run, count, *, purchase=None):
    game = run["game"]
    game["coin"] -= count
    game["thisRound"]["coinCost"] += count
    game["stats"]["coinCost"] += count
    # The paid piece takes the last place before a spending gift can claim it.
    if purchase is not None:
        gain(run, purchase)
    if count:
        board.fire(run, "spent", count)


# Stock

def open_stock(operators):
    """The stock of a new game: the shop's operators [identifier, tier] and the items it sells, once built."""
    counts, item_counts = rules()["chessStock"], rules()["itemStock"]
    own_counts, unsold = rules()["itemStockOf"].copy(), rules()["unsoldItems"].copy()
    stock = {str(identifier): counts[tier - 1] for identifier, tier in operators}
    for identifier, piece in pieces.shop_pieces():
        if piece.is_item and piece.chess_id not in unsold and effects.supported(piece.effect_id):
            stock[str(identifier)] = own_counts.get(piece.chess_id, item_counts[piece.tier - 1])
    return stock


def candidates(run, *, items=False, tier=None, max_tier=None, bond=None, identifiers=None):
    """{identifier: copies left} of the unmerged pieces that fit, the weights of a draw."""
    found = {}
    for key, count in run["game"]["stock"].items():
        identifier = int(key)
        piece = pieces.catalog()[identifier]
        if (
            count > 0 and piece.is_item == items
            and (tier is None or piece.tier == tier) and (max_tier is None or piece.tier <= max_tier)
            and (bond is None or bond in run["ownBonds"].get(key, piece.bonds))
            and (identifiers is None or identifier in identifiers)
        ):
            found[identifier] = count
    return found


def pool(run, name):
    """{identifier: weight} of a pool the tables only name."""
    row = rules()["pools"][name].copy()
    if "weights" in row:
        return {pieces.identifier_of(chess_id): weight for chess_id, weight in row["weights"].items()}
    return candidates(run, **row)


def _stock(run, identifier, change):
    """Take a piece from the stock or give it back; pieces handed out that the stock does not hold are ignored."""
    piece = pieces.catalog()[identifier]
    stock, key = run["game"]["stock"], str(piece.base)
    if key in stock:
        stock[key] += change * piece.copies


# Pieces

def _record_gain(run, identifier):
    game = run["game"]
    piece = pieces.catalog()[identifier]
    _stock(run, identifier, -1)
    count = game["thisRound"]["gained"]
    count[str(identifier)] = count.get(str(identifier), 0) + 1
    count = game["stats"]["gained"]
    count[str(piece.base)] = count.get(str(piece.base), 0) + 1
    return piece


def copy_with_equipment(run, char):
    """Copy the operator through the usual merge path. Its gear arrives worn, without fusing with the source."""
    identifier = char["chessIdentifier"]
    if not _has_room(run, identifier):
        return False
    items = [item["chessIdentifier"] for item in board.worn(run, char)]
    copy = gain(run, identifier)
    for item_id in items:
        _record_gain(run, item_id)
        item = board.add(run, item_id)
        _wear(copy, item)
        _announce(run, item)
    return True


def gain(run, identifier):
    """Hand the player a piece; returns its row, or that of what it merged into. The third equal operator and the
    second equal item merge; a full hand lets the piece wait for a place."""
    piece = _record_gain(run, identifier)
    game = run["game"]
    rows = game["equips" if piece.is_item else "chars"]

    equal = [row for row in rows if row["chessIdentifier"] == identifier]
    partner = next((row for row in rows if row["chessIdentifier"] == piece.fuses_with), None)
    merged = True
    if piece.merged is not None and len(equal) >= piece.merge_count - 1:
        row = board.merge(run, equal[:piece.merge_count - 1], piece.merged)
    elif piece.fuses_with is not None and partner is not None:
        row = board.merge(run, [partner], piece.fuses_to)
    else:
        row, merged = board.add(run, identifier), False
    board.tidy(run)
    if merged:
        if not piece.is_item:
            game["stats"]["merges"] += 1
            offer_reward(run)
        board.fire(run, "merged", row)
    _announce(run, row)
    return row


def gain_from(run, name, count):
    """Hand out `count` pieces of a named pool, each drawn from all of it."""
    for _ in range(count):
        for identifier in weighted_sample(effects.draws(run, name), pool(run, name)):
            gain(run, identifier)


def gain_any(run, count=1, **fits):
    """Hand out `count` pieces of the candidates that fit, each drawn from all of them."""
    for _ in range(count):
        for identifier in weighted_sample(effects.draws(run, "gain"), candidates(run, **fits)):
            gain(run, identifier)


def _announce(run, row):
    if "equipInstIds" in row:
        board.fire_traits(run, "SERVER_GAIN", [row])
    board.fire(run, "gained", row)


def promote(run, char):
    """Make an operator its merged self on its place, without the reward of a merge; None for one that is."""
    piece = board.piece_of(char)
    if piece.merged is None:
        return None
    row = board.merge(run, [char], piece.merged)
    _stock(run, piece.merged, -1)
    _stock(run, piece.base, 1)
    board.tidy(run)
    _announce(run, row)
    return row


def discard(run, row):
    """Take a piece away and give it back to the stock."""
    _stock(run, row["chessIdentifier"], 1)
    board.remove(run, row)
    board.tidy(run)


def sell(run, inst_id):
    """Sell an operator or destroy an item in the hand."""
    game = run["game"]
    char = board.find(game["chars"], inst_id)
    item = board.find(game["equips"], inst_id)
    if item is not None and board.wearer(run, item) is None:
        discard(run, item)
    if char is None or any(board.fire(run, "selling", char)):
        return
    active = board.in_force(run)
    discard(run, char)
    game["stats"]["sold"] += 1
    gain_coins(run, char["soldPrice"])
    board.fire_traits(run, "SERVER_CHESS_SOLD", [char])
    board.fire(run, "sold", char, effects=active)


def equip(run, char_id, item_id, replace, unload_id):
    """Give an item from the hand to an operator; `replace` destroys the worn item `unload_id` for it."""
    game = run["game"]
    char, item = board.find(game["chars"], char_id), board.find(game["equips"], item_id)
    if char is None or item is None or board.piece_of(item).magic or board.wearer(run, item) is not None:
        return
    answers = board.fire(run, "equipped", effects=board.item_effects(char, item))
    if effects.REFUSED in answers:
        return
    if effects.USED in answers:
        discard(run, item)
    elif replace and unload_id in char["equipInstIds"]:
        discard(run, board.find(game["equips"], unload_id))
        _wear(char, item)
    elif len(char["equipInstIds"]) < board.piece_of(char).slots:
        _wear(char, item)
    else:
        return
    game["stats"]["equipped"] += 1
    board.tidy(run)


def _wear(char, item):
    char["equipInstIds"].append(item["instId"])
    item["position"] = None


# Offers: free pieces that cover the shop until enough are taken

def offer(run, identifiers, *, picks=1, kind=GOODS_REWARD):
    """Lay out free pieces of which the player takes `picks`; several offers follow one another. The client shows
    as many as the shop has slots."""
    if identifiers:
        goods = [{"slotId": slot, "chessIdentifier": identifier} for slot, identifier in enumerate(identifiers)]
        run["game"]["offers"].append({"kind": kind, "picks": min(picks, len(goods)), "goods": goods})


def offer_reward(run):
    """The reward of a merged operator: one of three, a tier above the shop."""
    tier = min(run["game"]["shopLevel"] + 1, pieces.TOP_TIER)
    offer(run, weighted_sample(effects.draws(run, "reward"), candidates(run, tier=tier), REWARD_CHOICES))


# Goods

def level_row(run, level=None):
    levels = season_table()["shopLevelDataDict"][run["modeId"]]
    return levels[str(run["game"]["shopLevel"] if level is None else level)]


def price(run, identifier):
    from .bonds import quoted_price

    piece = pieces.catalog()[identifier]
    value = piece.price
    for trait in piece.traits:
        kind = effects.TRAITS.get(trait.kind)
        if kind is not None and kind.price is not None:
            value = kind.price(run, trait, value)
    value = board.fold(run, "price", value, identifier)
    return max(quoted_price(run, piece, identifier, value), 0)


def _draw(run, rng, items, wish=None):
    """One piece for the shop, of the wished kind if there is one: any copy left up to the shop level."""
    level = run["game"]["shopLevel"]
    shown = [good["chessIdentifier"] for good in run["game"]["goods"]]

    def pick(**fits):
        left = {key: count - shown.count(key) for key, count in candidates(run, items=items, **fits).items()}
        return weighted_sample(rng, left)

    picked = wish is not None and pick(**{"max_tier": level, **wish}) or pick(max_tier=level)
    return picked[0] if picked else None


def fill(run, wish=None, wished=None):
    """Fill the empty slots. The operators of the first `wished` slots, all by default, are drawn from the
    candidates that fit `wish` as long as there are any."""
    game, row = run["game"], level_row(run)
    rng = effects.draws(run, "shop")
    for items, size in ((False, row["charChessCount"]), (True, row["itemCount"])):
        present = sum(pieces.catalog()[good["chessIdentifier"]].is_item == items for good in game["goods"])
        for number in range(size - present):
            wanted = wish if not items and (wished is None or number < wished) else None
            identifier = _draw(run, rng, items, wanted)
            if identifier is None:
                continue
            taken = {good["slotId"] for good in game["goods"]}
            slot = next(slot for slot in range(row["charChessCount"] + row["itemCount"]) if slot not in taken)
            game["goods"].append({"slotId": slot, "chessIdentifier": identifier, "isFrozen": False})
    game["refreshSeq"] += 1
    board.fire(run, "drawn")


def renew(run, wish=None, wished=None):
    """Replace all goods at once, as a command or an item does."""
    run["game"]["goods"] = []
    fill(run, wish, wished)


def plan_refresh(run, wish, wished=None):
    """Make the player's next refresh a special one, see `fill`."""
    run["game"]["wishes"].append({"wish": wish, "wished": wished})


def refresh_price(run):
    # The client refuses a click it cannot pay, free ones included.
    return 0 if run["game"]["freeRefresh"] else board.constant("shopRefreshPrice")


def refresh(run):
    """The player's own click."""
    game, cost = run["game"], refresh_price(run)
    if game["offers"] or cost > game["coin"]:
        return
    if game["freeRefresh"]:
        game["freeRefresh"] -= 1
    spend(run, cost)
    game["thisRound"]["refreshes"] += 1
    game["stats"]["refreshes"] += 1
    renew(run, **(game["wishes"].pop(0) if game["wishes"] else {}))
    board.fire_traits(run, "SERVER_REFRESH_SHOP")
    board.fire(run, "refreshed")


def freeze(run, frozen):
    for good in run["game"]["goods"]:
        good["isFrozen"] = frozen


def upgrade(run):
    game = run["game"]
    if game["shopLevel"] >= pieces.TOP_TIER or game["upgradePrice"] > game["coin"]:
        return
    spend(run, game["upgradePrice"])
    game["shopLevel"] += 1
    game["upgradePrice"] = level_row(run)["initialUpgradePrice"]
    game["stats"]["upgrades"] += 1
    board.fire(run, "upgraded")


def _has_room(run, identifier):
    """Whether the hand can take a piece, which it can when the piece merges."""
    piece = pieces.catalog()[identifier]
    if board.free_places(run, piece.is_item):
        return True
    held = [row["chessIdentifier"] for row in run["game"]["equips" if piece.is_item else "chars"]]
    return piece.fuses_with in held or (
        piece.merged is not None and held.count(identifier) >= piece.merge_count - 1
    )


def buy(run, slot, special):
    """Take a good, from the offer that covers the shop when there is one; False when that is not possible."""
    game = run["game"]
    if special != bool(game["offers"]):
        return False
    goods = game["offers"][0]["goods"] if special else game["goods"]
    good = next((row for row in goods if row["slotId"] == slot), None)
    if good is None:
        return False
    identifier = good["chessIdentifier"]
    cost = 0 if special else price(run, identifier)
    handed = identifier if special else board.fold(run, "bought_as", identifier)
    if cost > game["coin"] or not _has_room(run, handed):
        return False
    goods.remove(good)
    if special:
        game["offers"][0]["picks"] -= 1
        if not game["offers"][0]["picks"]:
            game["offers"].pop(0)
    spend(run, cost, purchase=handed)
    if not special:
        board.fire(run, "bought", identifier)
    return True
