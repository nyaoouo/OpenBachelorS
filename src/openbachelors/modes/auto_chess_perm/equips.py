"""act3autochess 卫戍协议:规程: the server's part of the items operators take, `effects.Effect` entries."""

from ...util.run_random import weighted_sample
from . import board, effects, pieces, rounds, shop
from .effects import REFUSED, USED, Effect
from .wire import GOODS_EFFECT


COMMAND_CHOICES = 3


def _spent(act):
    """The hook of an item that is used up: `act(run, effect)`, False when there is nothing to be had for it."""
    return lambda run, effect: REFUSED if act(run, effect) is False else USED


def _first_bond(run, effect):
    return board.bonds_of(run, effect.char)[0]


def _level(run):
    return run["game"]["shopLevel"]


# Funds

def _pay_random(run, effect):
    shop.gain_coins(run, effects.draws(run, "item").randint(effect.params["min"], effect.params["max"]))


def _pay_next(run, effect):
    shop.gain_coins(run, effect.params["count"], later=True)


def _pay_paired_on_gain(run, effect, piece):
    if "equipInstIds" not in piece or effect.params["bond"] not in board.bonds_of(run, effect.char):
        return
    partners = effect.params["other_equip"].split(",")
    if not any(board.piece_of(item).chess_id in partners for item in board.worn(run, effect.char)):
        return
    counts = run["game"]["thisRound"].setdefault(effect.key, {})
    key = str(effect.item["instId"])
    if counts.get(key, 0) < effect.params["max"]:
        counts[key] = counts.get(key, 0) + 1
        shop.gain_coins(run, effect.params["count"])


def _pay_each_round(run, effect, coins):
    # The used item goes on as an extra.
    return coins + effect.params["count"] if effect.extra is not None else coins


def _saved_up(run, effect):
    params = effect.params
    return params["value"] + effect.item.get("held", 0) // params["n"] * params["delta"]


def _hold(run, effect):
    effect.item["held"] = effect.item.get("held", 0) + 1


# Layers

def _add_layers(run, effect):
    board.add_layers(run, board.bonds_of(run, effect.char), effect.params["layer"])


def _add_at_end(run, effect):
    if board.on_board(effect.char):
        board.add_layers(run, board.bonds_of(run, effect.char), effect.params["count"], only_active=True)


# Pieces

def _take_goods(run, effect):
    game = run["game"]
    goods = {good["slotId"]: good for good in game["goods"] if not board.piece_of(good).is_item}
    slots = weighted_sample(effects.draws(run, "item"), dict.fromkeys(goods, 1), effect.params["count"])
    for slot in slots:
        game["goods"].remove(goods[slot])
        shop.gain(run, goods[slot]["chessIdentifier"])
    return bool(slots)


def _give_first_bond(run, effect):
    shop.gain_any(run, effect.params["count"], bond=_first_bond(run, effect))


def _give_same_tier(run, effect):
    piece = board.piece_of(effect.char)
    if sum(char["chessIdentifier"] == piece.base for char in run["game"]["chars"]) >= 2:
        shop.gain(run, piece.base)
    else:
        shop.gain_any(run, tier=piece.tier)


def _offer(run, options, picks, without=None, **fits):
    fitting = shop.candidates(run, **fits)
    fitting.pop(without, None)
    found = weighted_sample(effects.draws(run, "item"), fitting, options)
    shop.offer(run, found, picks=picks, kind=GOODS_EFFECT)
    return bool(found)


def _offer_first_bond(run, effect):
    """Others of the bond, as the text of 集结指示 says of this item."""
    return _offer(
        run, effect.params["option_count"], effect.params["select_count"], without=board.piece_of(effect.char).base,
        bond=_first_bond(run, effect), max_tier=_level(run),
    )


def _offer_items(run, effect):
    return _offer(run, effect.params["option_count"], effect.params["select_count"], items=True, max_tier=_level(run))


def _exchange(run, effect):
    piece = board.piece_of(effect.char)
    if str(piece.base) in run["ownBonds"]:
        return False
    shop.discard(run, effect.char)
    return _offer(run, effect.params["refresh_cnt"], effect.params["choice_cnt"], tier=piece.tier)


def _refresh_first_bond(run, effect):
    shop.renew(run, {"bond": _first_bond(run, effect)})


def _sharing_bonds(run, effect, max_tier=None):
    bonds = set(board.bonds_of(run, effect.char))
    return [
        key for key in shop.candidates(run, max_tier=max_tier)
        if bonds.intersection(run["ownBonds"].get(str(key), pieces.catalog()[key].bonds))
    ]


def _give_shared_bonds(run, effect):
    eligible = _sharing_bonds(run, effect)
    if not eligible:
        return False
    shop.gain_any(run, effect.params["count"], identifiers=eligible)


def _mimic(run, effect):
    base = board.piece_of(effect.char).base
    if sum(char["chessIdentifier"] == base for char in run["game"]["chars"]) >= 2:
        shop.gain(run, base)
    else:
        eligible = _sharing_bonds(run, effect)
        if not eligible:
            return False
        shop.gain_any(run, identifiers=eligible)


def _offer_shared_bonds(run, effect):
    return _offer(
        run, effect.params["refresh_cnt"], effect.params["choice_cnt"],
        identifiers=_sharing_bonds(run, effect, _level(run)),
    )


def _refresh_shared_bonds(run, effect):
    eligible = _sharing_bonds(run, effect, _level(run))
    if not eligible:
        return False
    shop.renew(run, {"identifiers": eligible})
    # The usual refresh fills spare slots from the general stock. This item promises matches only.
    goods = run["game"]["goods"]
    goods[:] = [good for good in goods if good["chessIdentifier"] in eligible]


def _sale_due(effect):
    item = effect.item
    count = item.get("sold", 0) + 1
    item["sold"] = count % effect.params["count"]
    return item["sold"] == 0


def _copy_wearer_on_sale(run, effect, sold):
    if _sale_due(effect):
        shop.gain(run, board.piece_of(effect.char).base)


def _shared_bond_on_sale(run, effect, sold):
    if _sale_due(effect):
        shop.gain_any(run, identifiers=_sharing_bonds(run, effect, _level(run)))


def _transform_wearer(run, effect, left):
    char = effect.char
    if board.wearer(run, effect.item) is not char:
        return
    piece = board.piece_of(char)
    if piece.tier >= pieces.TOP_TIER:
        return
    candidates = shop.candidates(run, tier=piece.tier + 1)
    picked = weighted_sample(effects.draws(run, "item"), candidates)
    if not picked:
        return
    identifier = pieces.catalog()[picked[0]].merged if piece.golden else picked[0]
    items = board.worn(run, char)
    shop.discard(run, char)
    replacement = shop.gain(run, identifier)
    if board.on_board(char) and not board.on_board(replacement):
        replacement.update(position=char["position"], direction=char["direction"])
    for item in items:
        if len(replacement["equipInstIds"]) < board.piece_of(replacement).slots:
            replacement["equipInstIds"].append(item["instId"])
            item["position"] = None
    board.tidy(run)


def _promote(run, effect):
    return shop.promote(run, effect.char) is not None


def _promote_next_round(run, effect):
    char = board.wearer(run, effect.item)
    if char is not None:
        shop.discard(run, effect.item)
        shop.promote(run, char)


def _refuse_golden(run, effect):
    return REFUSED if board.piece_of(effect.char).golden else None


# Commands

def _offer_commands(run, effect):
    from . import skills

    picked = effects.draws(run, "command").sample(skills.commands(run), COMMAND_CHOICES)
    rounds.offer_commands(run, effect.params["choice_event"], picked)


def _set_deployment(run, effect):
    run["game"]["maxDeployment"] = effect.params["count"]


ENTRIES = (
    Effect(id="use_equip_reward_char_chess", equipped=_spent(_mimic)),
    Effect(id="equip_destory_deployment_cnt_change", equipped=_spent(_set_deployment)),
    Effect(id="sell_char_count_gain_equip_owner_bond", sold=_shared_bond_on_sale),
    Effect(id="use_equip_reward_special_goods_char_chess", equipped=_spent(_offer_shared_bonds)),
    Effect(id="equip_with_another_gain_coin_when_gain_char", gained=_pay_paired_on_gain),
    Effect(id="use_equip_recruit_new_char_and_give_char_to_player_most_bond", equipped=_spent(_exchange)),
    Effect(id="use_equip_reward_char_chess_with_same_bond", equipped=_spent(_give_shared_bonds)),
    Effect(id="use_equip_reward_random_char_chess_in_shop", equipped=_spent(_take_goods)),
    Effect(id="use_equip_gain_coin_when_next_round_start", equipped=_spent(_pay_next)),
    Effect(id="use_equip_reward_char_chess_bond_layer", equipped=_spent(_add_layers)),
    Effect(id="char_chess_transformation_equip", battle_fin=_transform_wearer),
    Effect(id="sell_char_count_gain_equip_owner_original", sold=_copy_wearer_on_sale),
    Effect(id="use_equip_add_goods_rule_with_refresh_shop", equipped=_spent(_refresh_shared_bonds)),
    Effect(id="equip_destory_gain_random_coin", equipped=_spent(_pay_random)),
    Effect(id="use_equip_next_gold", equipped=_spent(_pay_next)),
    Effect(
        id="gain_coin_when_round_start", income=_pay_each_round,
        equipped=_spent(lambda run, effect: rounds.add_extra(run, effect.effect_id)),
    ),
    Effect(
        id="equip_destory_gain_coin", held=_hold, shown=_saved_up,
        equipped=_spent(lambda run, effect: shop.gain_coins(run, _saved_up(run, effect))),
    ),
    Effect(id="use_equip_bond_layer", equipped=_spent(_add_layers)),
    Effect(id="prep_end_act_bond", prep_fin=_add_at_end),
    Effect(id="use_equip_take_shop", equipped=_spent(_take_goods)),
    Effect(id="equip_destory_first_bond_char", equipped=_spent(_give_first_bond)),
    Effect(id="use_equip_reward_same_tier", equipped=_spent(_give_same_tier)),
    Effect(id="use_equip_spe_goods_first_bond", equipped=_spent(_offer_first_bond)),
    Effect(id="use_equip_spe_goods_equip", equipped=_spent(_offer_items)),
    Effect(id="equip_tier_recr_gift", equipped=_spent(_exchange)),
    Effect(id="equip_use_main_bond", equipped=_spent(_refresh_first_bond)),
    Effect(id="use_equip_upgrade_char", equipped=_spent(_promote)),
    Effect(id="equip_round_start_upgrade_char", equipped=_refuse_golden, prep_start=_promote_next_round),
    Effect(id="equip_destory_skill_pool", equipped=_spent(_offer_commands)),
    Effect(id="equip_use_deploy", equipped=_spent(_set_deployment)),
)
