"""act3autochess 卫戍协议:规程: the server's part of the effects and commands of strategies, `effects.Effect` entries."""

from ...util.run_random import weighted_sample
from . import board, effects, pieces, rounds, shop
from .effects import Effect
from .state import season_table
from .wire import GOODS_EFFECT


COMMAND_CHOICES = 2
FIRST_BOND_REFRESHES = 2  # 广交豪杰: the text gives the number of refreshes, the parameter the number of operators.
ELITE_MIN_TIER = 4  # 定制铳械


# Counts, marks and draws

def _tally(run, effect, goal, step=0, book="thisRound"):
    """Count `step` more for the effect, in this round or in the whole game (`kept`), and show it on the command."""
    counts = run["game"][book]
    count = counts[effect.key] = counts.get(effect.key, 0) + step
    tag = season_table()["effectInfoDataDict"][effect.effect_id]["showTag"]
    if tag:
        board.set_mark(run, 0, board.BAND_MARK, tag, min(count, effect.params[goal]), effect.params[goal])
    return count


def _restart(run, effect, goal):
    run["game"]["kept"][effect.key] = 0
    _tally(run, effect, goal, book="kept")


def _shown(goal, book="thisRound"):
    """The hooks that show the count of an effect from the start."""
    def show(run, effect):
        _tally(run, effect, goal, book=book)

    return {"taken": show, "prep_start": show}


def _draw(run, count=1, without=(), **fits):
    """Pieces for a command, `fits` as in `shop.candidates`."""
    fitting = shop.candidates(run, **fits)
    return weighted_sample(
        effects.draws(run, "command"), {key: left for key, left in fitting.items() if key not in without}, count,
    )


def _hand_out(run, count=1, **fits):
    picked = _draw(run, count, **fits)
    for identifier in picked:
        shop.gain(run, identifier)
    return bool(picked)


def _shop_level(run):
    return run["game"]["shopLevel"]


def _of_bond(run, effect, identifier):
    piece = pieces.catalog()[identifier]
    return effect.params["bond"] in run["ownBonds"].get(str(piece.base), piece.bonds)


# Funds and prices

def _round_funds(run, effect, coins):
    return effect.params["coin"] if run["game"]["round"] == effect.params["round"] else coins


def _carry_over(run, effect, kept):
    coin = run["game"]["coin"]
    if coin >= effect.params["capital"]:
        shop.gain_coins(run, effect.params["interest"], later=True)
    return kept + coin


def _refund_refresh(run, effect):
    if _tally(run, effect, "refresh_count", 1) == effect.params["refresh_count"]:
        shop.gain_coins(run, effect.params["coin"])


def _pay_for_bond(run, effect, identifier):
    if _of_bond(run, effect, identifier) and _tally(run, effect, "max_count", 1) <= effect.params["max_count"]:
        shop.gain_coins(run, effect.params["count"], later=True)


def _bond_price(run, effect, identifier, price):
    bought = run["game"]["thisRound"].get(effect.key, 0)
    if _of_bond(run, effect, identifier) and bought < effect.params.get("n", 1):
        return min(price, effect.params["price"])
    return price


def _bond_bought(run, effect, identifier):
    if _of_bond(run, effect, identifier):
        _tally(run, effect, "n", 1)


def _first_purchase(run, effect, identifier):
    if _of_bond(run, effect, identifier):
        run["game"]["thisRound"][effect.key] = 1


def _save_discount(run, effect, target):
    kept = run["game"]["kept"]
    kept[effect.key] = kept.get(effect.key, 0) + effect.params["count"]


def _discounted(run, effect, identifier, price):
    return price - run["game"]["kept"].get(effect.key, 0) if pieces.catalog()[identifier].is_item else price


def _discount_used(run, effect, identifier):
    if pieces.catalog()[identifier].is_item:
        run["game"]["kept"][effect.key] = 0


def _cheaper_level(run, effect, piece):
    game = run["game"]
    if "equipInstIds" in piece and effect.params["bond"] in board.bonds_of(run, piece):
        if _tally(run, effect, "count", 1, "kept") == effect.params["count"]:
            game["upgradePrice"] = max(game["upgradePrice"] - effect.params["value"], 0)


def _random_funds(run, effect, target):
    game = run["game"]
    coins = effects.draws(run, "command").randint(effect.params["mingold"], effect.params["maxgold"])
    shop.gain_coins(run, coins)
    game["skill"]["availableRound"] = game["round"] + coins


# Pieces handed out

def _spending_gift(run, effect, paid):
    cost, step = run["game"]["stats"]["coinCost"], effect.params["coin_cnt"]
    for _ in range(cost // step - (cost - paid) // step):
        shop.gain_any(run, effect.params["count"], max_tier=_shop_level(run))


def _elite_on_spending(run, effect, paid):
    cost = run["game"]["stats"]["coinCost"]
    if cost - paid < effect.params["coin_cnt"] <= cost:
        choices = {
            piece.merged: weight for identifier, weight in shop.pool(run, effect.params["pool"]).items()
            if (piece := pieces.catalog()[identifier]).tier >= ELITE_MIN_TIER and piece.merged is not None
        }
        for identifier in weighted_sample(effects.draws(run, "command"), choices, effect.params["count"]):
            shop.gain(run, identifier)


def _periodic_gift(run, effect):
    if run["game"]["round"] % effect.params["round"] == 0:
        for _ in range(effect.params["count"]):
            shop.gain(run, pieces.identifier_of(effect.params["chess"]))


def _offer_on_upgrade(run, effect):
    pool = shop.pool(run, effect.params["pool"])
    goods = weighted_sample(effects.draws(run, "command"), pool, effect.params["count"])
    shop.offer(run, goods, picks=effect.params["choice"], kind=GOODS_EFFECT)


def _periodic_offer(run, effect):
    params = effect.params
    if run["game"]["round"] % params["round"] == 0:
        pool = shop.pool(run, params["pool"])
        goods = weighted_sample(effects.draws(run, "command"), pool, params["refresh_cnt"])
        shop.offer(run, goods, picks=params["choice_cnt"], kind=GOODS_EFFECT)


def _round_layers(run, effect):
    params = effect.params
    if run["game"]["round"] == params["round"]:
        bonds = board.active_bonds(run)
        board.add_layers(run, bonds, params["count1"] if len(bonds) == params["factioncount"] else params["count2"])


def _item_of_level(run, effect):
    if run["game"]["round"] == effect.params["round"]:
        _hand_out(run, items=True, tier=_shop_level(run))


def _piece_in_round(run, effect):
    if run["game"]["round"] == effect.params["round"]:
        for _ in range(effect.params["count"]):
            shop.gain(run, pieces.identifier_of(effect.params["chess"]))


def _pool_in_round(run, effect):
    # The pools are in no table; "pool_chess_shop_2_reward" stands for 随机2阶干员.
    if run["game"]["round"] == effect.params["round"]:
        _hand_out(run, effect.params["count"], tier=int(effect.params["pool"].split("_")[3]))


def _bond_char_by_rounds(run, effect):
    since = run["game"]["round"] - effect.params["round"]
    if since >= 0 and since % effect.params["preround"] == 0:
        _gain_bond_char(run, effect)


def _gain_bond_char(run, effect, target=None):
    return _hand_out(run, effect.params["count"], bond=effect.params["bond"], max_tier=_shop_level(run))


def _bond_char_for_refreshes(run, effect):
    count = _tally(run, effect, "refresh_count", 1)
    step = effect.params["refresh_count"]
    if count % step == 0 and count <= step * effect.params["max_count"]:
        _hand_out(run, bond=effect.params["bond"], max_tier=_shop_level(run))


def _item_for_bond(run, effect, identifier):
    if _of_bond(run, effect, identifier) and _tally(run, effect, "count", 1, "kept") >= effect.params["count"]:
        _restart(run, effect, "count")
        _hand_out(run, effect.params["count2"], items=True, max_tier=_shop_level(run))


def _extra_reward(run, effect, piece):
    if "equipInstIds" in piece and _tally(run, effect, "n", 1) <= effect.params["n"]:
        for _ in range(effect.params["count"]):
            shop.offer_reward(run)


def _extra_items(run, effect, piece):
    # What different items become (`fuses_to`) is one piece of the stock and no 进阶.
    kind = board.piece_of(piece)
    if kind.is_item and kind.copies > 1 and _tally(run, effect, "n", 1) <= effect.params["n"]:
        items = _draw(run, effect.params["count"], items=True, max_tier=_shop_level(run) + 1)
        shop.offer(run, items, picks=effect.params["select_count"], kind=GOODS_EFFECT)


# Commands on the shop

def _shop_operators(run):
    return [good for good in run["game"]["goods"] if not pieces.catalog()[good["chessIdentifier"]].is_item]


def _first_refreshes(run, effect):
    wish = {"wish": {"bond": effect.params["bond"]}, "wished": effect.params["count"]}
    run["game"]["wishes"][:0] = [wish] * FIRST_BOND_REFRESHES


def _expire_refreshes(run, effect):
    game = run["game"]
    left = max(0, FIRST_BOND_REFRESHES - game["thisRound"]["refreshes"])
    del game["wishes"][:left]


def _plan_pair(run, effect):
    if not run["game"]["wishes"]:
        shop.plan_refresh(run, {})


def _pair_on_refresh(run, effect):
    _plan_pair(run, effect)
    operators = _shop_operators(run)
    if len(operators) < 2:
        return
    rng = effects.draws(run, "command")
    tier = max(board.piece_of(good).tier for good in operators)
    first = rng.choice([good for good in operators if board.piece_of(good).tier == tier])
    operators.remove(first)
    same = [good for good in operators if good["chessIdentifier"] == first["chessIdentifier"]]
    copy = rng.choice(same or operators)
    copy.update(chessIdentifier=first["chessIdentifier"], isFrozen=True)


def _take(run, goods):
    for good in goods:
        run["game"]["goods"].remove(good)
        shop.gain(run, good["chessIdentifier"])
    return bool(goods)


def _take_some(run, effect, target):
    goods = _shop_operators(run)
    return _take(run, effects.draws(run, "command").sample(goods, min(effect.params["count"], len(goods))))


def _plan_shop_gift(run, effect):
    game = run["game"]
    if game["round"] % effect.params["round"] == 0:
        game["thisRound"][effect.key] = True


def _take_shop_gift(run, effect):
    if run["game"]["thisRound"].pop(effect.key, False):
        _take_some(run, effect, None)


def _take_all(run, effect, target):
    return _take(run, _shop_operators(run))


def _exchange(run, good, **fits):
    """Put another piece in the place of an operator in the shop."""
    piece = pieces.catalog()[good["chessIdentifier"]]
    picked = [] if piece.is_item else _draw(run, without=(piece.base,), **fits)
    if picked:
        good["chessIdentifier"] = picked[0]
    return bool(picked)


def _exchange_tier(run, effect, good):
    return _exchange(run, good, tier=pieces.catalog()[good["chessIdentifier"]].tier)


def _exchange_item(run, effect, target):
    """A new item for the one in the shop, or for the one that was bought."""
    game, operators, row = run["game"], _shop_operators(run), shop.level_row(run)
    shown = [good["chessIdentifier"] for good in game["goods"] if good not in operators]
    picked = _draw(run, items=True, max_tier=_shop_level(run), without=shown)
    if picked:
        taken = {good["slotId"] for good in operators}
        slot = next(slot for slot in range(row["charChessCount"] + row["itemCount"]) if slot not in taken)
        game["goods"] = [*operators, {"slotId": slot, "chessIdentifier": picked[0], "isFrozen": False}]
    return bool(picked)


def _share_item(run, effect, good):
    piece = pieces.catalog()[good["chessIdentifier"]]
    if not piece.is_item or piece.instant:
        return False
    run["game"]["goods"].remove(good)
    board.add_special_effect(run, effect.params["tag"], good["chessIdentifier"], once=True)
    return True


def _refresh_tier(run, effect, target):
    tier = min(_shop_level(run) + effect.params["lv_up"], pieces.TOP_TIER)
    shop.renew(run, {"tier": tier, "max_tier": None}, effect.params["count"])


def _refresh_bond(run, effect, target):
    shop.renew(run, {"bond": effect.params["bond"]}, effect.params["count"])


def _refresh_fielded(run, effect, target):
    fielded = [board.piece_of(char).base for char in board.fielded(run)]
    if not fielded:
        return False
    shop.renew(run, {"identifiers": fielded, "max_tier": None})
    return True


def _plan_bond_refresh(run, effect):
    if str(_shop_level(run)) in effect.params["lvlist"].split(","):
        shop.plan_refresh(run, {"bond": effect.params["bond"]})
        run["game"]["freeRefresh"] += 1  # `price` is 0


# Commands on an operator

def _promote(run, effect, char):
    return shop.promote(run, char) is not None


def _copy(run, effect, char):
    items = [item["chessIdentifier"] for item in board.worn(run, char)]
    for identifier in (char["chessIdentifier"], *items):
        shop.gain(run, identifier)


def _change(run, effect, char):
    """Another operator one tier up takes the place; a merged one stays merged."""
    piece = board.piece_of(char)
    picked = _draw(run, tier=min(piece.tier + 1, pieces.TOP_TIER), without=(piece.base,))
    if not picked:
        return False
    place = {"position": char["position"], "direction": char["direction"]} if board.on_board(char) else None
    shop.discard(run, char)
    row = shop.gain(run, pieces.catalog()[picked[0]].merged if piece.golden else picked[0])
    if place and not board.on_board(row):
        row.update(place)
        board.tidy(run)
    return True


def _swap_for_bond(run, effect, target):
    """An operator, own or in the shop, for one of the bond that is no tier above it."""
    in_shop = effect.params["in_shop"]
    piece = pieces.catalog()[target["chessIdentifier"]]
    fits = {"bond": effect.params["bond"], "max_tier": piece.tier}
    if in_shop:
        return _exchange(run, target, **fits)
    picked = _draw(run, without=(piece.base,), **fits)
    if picked:
        shop.discard(run, target)
        shop.gain(run, picked[0])
    return bool(picked)


def _swap_sold(run, effect, char):
    """The first unmerged operator sold in a round goes into the shop for one that lies there."""
    goods = _shop_operators(run)
    if board.piece_of(char).golden or not goods or _tally(run, effect, "count") >= effect.params["count"]:
        return False
    _tally(run, effect, "count", 1)
    good = effects.draws(run, "command").choice(goods)
    identifier, good["chessIdentifier"] = good["chessIdentifier"], char["chessIdentifier"]
    shop.discard(run, char)
    shop.gain(run, identifier)
    return True


def _sell_for_layers(run, effect, char):
    shop.sell(run, char["instId"])
    board.add_layers(run, board.active_bonds(run), board.piece_of(char).tier)


def _raise_bonds(run, effect, char):
    bonds = [bond for bond in board.bonds_of(run, char) if bond in board.active_bonds(run)]
    board.add_layers(run, bonds, effect.params["initial_count"])
    return bool(bonds)


def _raise_bonds_by_tier(run, effect):
    tiers = {}
    for char in board.fielded(run):
        tiers.setdefault(board.piece_of(char).tier, []).append(char)
    for _, chars in sorted(tiers.items()):
        char = effects.draws(run, "command").choice(chars)
        board.add_layers(run, board.bonds_of(run, char), effect.params["layer"], only_active=True)


def _has_trait(effect, char):
    return any(trait.event == effect.params["event"] for trait in board.piece_of(char).traits)


def _trigger_rightmost(run, effect):
    event = effect.params["event_type"]
    # Columns increase to the right, rows increase upwards.
    for char in sorted(board.fielded(run), key=lambda row: -(row["position"] & 0xFFFF)):
        if any(
            trait.event == event and (entry := effects.TRAITS.get(trait.kind)) is not None
            and entry.fire is not None and board._condition_holds(run, char, trait)
            for trait in board.piece_of(char).traits
        ):
            board.fire_traits(run, event, [char])
            break


def _fire_trait(run, effect, char):
    if not _has_trait(effect, char):
        return False
    for _ in range(effect.params["count"]):
        board.fire_traits(run, effect.params["event"], [char])
    return True


def _mark_for_round(run, effect, char):
    """Remember the operator until the round ends and let the client show it."""
    run["game"]["thisRound"].setdefault(effect.key, []).append(char["instId"])
    board.add_special_effect(run, effect.effect_id, char["instId"], once=True)


def _prepare_trait(run, effect, char):
    if not _has_trait(effect, char):
        return False
    _mark_for_round(run, effect, char)
    return True


def _more_trait_times(run, effect, char, event, times):
    marked = run["game"]["thisRound"].get(effect.key, ())
    return times + effect.params["count"] * marked.count(char["instId"]) if event == effect.params["event"] else times


def _raise_limit(run, effect, char):
    char["bondMaxAdd"] += run["game"]["round"]
    _mark_for_round(run, effect, char)


def _lower_limit(run, effect, left):
    game = run["game"]
    for char in game["chars"]:
        char["bondMaxAdd"] -= game["round"] * game["thisRound"].get(effect.key, []).count(char["instId"])


def _mark_char(run, effect, char):
    if effect.params.get("cond") == "gold" and board.piece_of(char).golden:
        return False
    board.add_special_effect(run, effect.params["tag"], char["instId"], once=True)
    return True


# Commands on a tile, and enemies

def _mark_tile(run, effect, position):
    tag = effect.params["tag"]
    if any((row["effectId"], row["param"]) == (tag, position) for row in run["game"]["specialEffects"]):
        return False
    board.add_special_effect(run, tag, position, once=True)
    return True


def _place_guarded(run, effect, position):
    rounds.add_enemies(
        run, effect.params["enemy_id"], 1, effect.params["coin"], rounds=run["rounds"] + 1, guarded=True,
        position=position,
    )


def _replace_enemies(run, effect):
    """The last groups of enemies in the round may become others that pay."""
    # PRTS saw the last one or two groups replaced; how `minweight` and `maxweight` choose them is not known.
    game, params = run["game"], effect.params
    if game["round"] < params["round"]:
        return
    rng = effects.draws(run, "enemies")
    groups = sorted(
        (row for row in game["enemies"] if row["round"] == game["round"]), key=lambda row: -row["actionIndex"],
    )
    for row in groups[:rng.randint(params["min"], params["max"])]:
        enemy = rng.choice(params["enemylist"].split(","))
        rounds.add_enemies(run, enemy, row["count"], params["count"], group=row["actionIndex"])


# The command itself

def _change_cost(run, change):
    skill = run["game"]["skill"]
    skill["cost"] = max(skill["cost"] + change, 0)


def _reset_cost(run, effect):
    run["game"]["skill"]["cost"] = season_table()["skillInfoDataDict"][effect.effect_id]["skillCost"]


def _cheaper_by_bond(run, effect, identifier):
    if _of_bond(run, effect, identifier):
        _change_cost(run, -effect.params["count"])


def commands(run):
    """The commands with a use that the player can be given in this game, each in the stage the game has reached."""
    season, bonds = season_table(), set(board.bonds_in_play(run))
    found = []
    for band_id, band in season["bandDataListDict"].copy().items():
        closed = run["modeId"] in band["inactiveModeIdList"] or not bonds.issuperset(band["relateBondList"] or ())
        if closed or not effects.band_supported(band_id):
            continue
        effect_id = band["effectId"]
        row = season["skillInfoDataDict"][effect_id]
        # The locked form of a command is passed over, unlocked or not.
        while row["unlockEffectId"] and (
            row["skillType"] == "NONE" or rounds.growth(run, row) >= int(row["unlockParam"][0])
        ):
            effect_id = row["unlockEffectId"]
            row = season["skillInfoDataDict"][effect_id]
        if row["skillType"] == "ACTIVE":
            found.append(effect_id)
    return found


def _keep_offering(run, effect):
    # The strategy goes on when its command is replaced: the effect stays in force like an extra.
    if effect.extra is None:
        run["game"]["extras"].append({"effectInstId": board.new_inst(run), "effectId": effect.effect_id})


def _offer_commands(run, effect):
    if effect.extra is not None:
        choice = effects.draws(run, "command").sample(commands(run), COMMAND_CHOICES)
        rounds.offer_commands(run, effect.params["choice_event"], choice)


ENTRIES = (
    Effect(id="round_start_activate_char_chess_effect_in_board", prep_start=_trigger_rightmost),
    Effect(id="first_sell_char_chess_exchange_char_chess_in_shop", selling=_swap_sold),
    Effect(id="round_start_gain_char_chess_in_shop_every_n_round", prep_start=_plan_shop_gift, drawn=_take_shop_gift),
    Effect(id="round_start_gain_coin_by_bond_char_chess_buy", bought=_pay_for_bond),
    Effect(id="preparation_start_add_special_goods_every_n_round", prep_start=_periodic_offer),
    Effect(id="band_first_self_refresh_present_char", prep_start=_first_refreshes, prep_fin=_expire_refreshes),
    Effect(id="band_shop_refresh_copy_max_lv_char", prep_start=_plan_pair, refreshed=_pair_on_refresh),
    Effect(id="band_coin_cost_gain_random_char_by_shop_level", spent=_spending_gift),
    Effect(id="up_shop_next_refresh_must_present_bond_char", upgraded=_plan_bond_refresh),
    Effect(id="first_buy_in_round_char_price_change", price=_bond_price, bought=_first_purchase),
    Effect(id="band_cost_coin_reach_cnt_gain_chess_from_pool", spent=_elite_on_spending),
    Effect(id="round_start_bond_check_gain_layer", prep_start=_round_layers),
    Effect(id="preparation_start_gain_chess_every_n_round", prep_start=_periodic_gift),
    Effect(id="up_shop_add_special_goods", upgraded=_offer_on_upgrade),
    Effect(id="give_coin_in_round", income=_round_funds),
    Effect(id="coin_carry_over", carry=_carry_over),
    Effect(id="n_round_refresh_cnt_gain_coin", refreshed=_refund_refresh, **_shown("refresh_count")),
    Effect(id="buy_bond_char_gain_coin", bought=_pay_for_bond, **_shown("max_count")),
    Effect(id="round_buy_bond_char_price", price=_bond_price, bought=_bond_bought, **_shown("n")),
    Effect(id="skill_next_equip_buy_discount", use=_save_discount, price=_discounted, bought=_discount_used),
    Effect(
        id="gain_bond_cnt_shop_up_discount", gained=_cheaper_level, **_shown("count", "kept"),
        upgraded=lambda run, effect: _restart(run, effect, "count"),
    ),
    Effect(id="skill_gain_gold_cd_by_gold", use=_random_funds),
    Effect(id="prep_start_random_equip_in_round", prep_start=_item_of_level),
    Effect(id="preparation_start_gain_chess_from_round", prep_start=_piece_in_round),
    Effect(id="prep_start_gain_chess_from_pool_in_round", prep_start=_pool_in_round),
    Effect(id="gain_bond_char_per_round", prep_start=_bond_char_by_rounds),
    Effect(id="skill_gain_bond_char", use=_gain_bond_char),
    Effect(
        id="refresh_shop_count_gain_coin_bond_char_chess", refreshed=_bond_char_for_refreshes,
        **_shown("refresh_count"),
    ),
    Effect(id="buy_bond_char_cnt_gain_equip", bought=_item_for_bond, **_shown("count", "kept")),
    Effect(id="promote_char_extra_award", merged=_extra_reward, **_shown("n")),
    Effect(id="promote_equip_extra_award", merged=_extra_items),
    Effect(id="skill_take_shop_char", use=_take_some),
    Effect(id="skill_gain_all_shop_char", use=_take_all),
    Effect(id="skill_transform_char_same_tier", use=_exchange_tier),
    Effect(id="skill_change_shop_equip", use=_exchange_item),
    Effect(id="skill_mark_shop_equip_tag", use=_share_item),
    Effect(id="skill_refresh_shop_high_tier", use=_refresh_tier),
    Effect(id="skill_refresh_shop_bond_char", use=_refresh_bond),
    Effect(id="skill_refresh_shop_board_char", use=_refresh_fielded),
    Effect(id="shop_up_bond_refresh_once", upgraded=_plan_bond_refresh),
    Effect(id="skill_upgrade_char", use=_promote),
    Effect(id="skill_copy_char_with_equip", use=_copy),
    Effect(id="skill_transform_char_up_tier", use=_change),
    Effect(id="skill_remove_gain_bond_char", use=_swap_for_bond),
    Effect(id="sell_char_swap_shop_char", selling=_swap_sold, **_shown("count")),
    Effect(id="skill_sell_char_bond_layer", use=_sell_for_layers),
    Effect(id="skill_act_bond_grow_garr_cnt", use=_raise_bonds),
    Effect(id="prep_finish_char_bond_add_layer", prep_fin=_raise_bonds_by_tier),
    Effect(id="skill_trigger_garr_event", use=_fire_trait),
    Effect(id="skill_garr_event_extra_exec", use=_prepare_trait, trait_times=_more_trait_times),
    Effect(id="skill_layer_limit_grow_round", use=_raise_limit, battle_fin=_lower_limit),
    Effect(id="skill_mark_char_inst_tag", use=_mark_char),
    Effect(id="skill_mark_pos_grow_use_cnt", use=_mark_tile),
    Effect(id="skill_add_pos_effect_enemy", use=_place_guarded),
    Effect(id="round_start_all_player_change_enemy_2", prep_fin=_replace_enemies),
    Effect(id="skill_cost_grow_per_use", used=lambda run, effect: _change_cost(run, effect.params["count"])),
    Effect(id="skill_cost_reduce_on_buy_bond", bought=_cheaper_by_bond, used=_reset_cost),
    Effect(
        id="skill_cost_round_grow_reset_on_use", used=_reset_cost,
        prep_fin=lambda run, effect: _change_cost(run, -effect.params["delta"]),
    ),
    Effect(id="gain_band_skill_from_pool_in_prep", taken=_keep_offering, prep_start=_offer_commands),
    # A player alone is the one with the fewest hit points: there is nothing to give.
    Effect(id="skill_drop_hp_to_low_gain_coin", use=lambda run, effect, target: False),
)
