"""act3autochess 卫戍协议:规程: the server's part of the extras chosen in 机变, `effects.Effect` entries."""

from . import board, pieces, rounds, shop
from .effects import Effect


PERFECT_BOUNTY = "add_enemy_selfbattle_win_gain_coin"


def _add_bounty(run, effect):
    params = effect.params
    rounds.add_enemies(
        run, params["enemy_id"], params["count"], params["coin"], rounds=params.get("round", 1),
        inst_id=effect.extra["effectInstId"], on_win=effect.key == PERFECT_BOUNTY,
    )


def _give_items(run, effect):
    shop.gain_from(run, effect.params["pool"], effect.params["count"])


def _give_operator(run, effect):
    shop.gain_any(run, effect.params["count"], bond=effect.params["bond"], max_tier=run["game"]["shopLevel"])


def _add_layers(run, effect):
    board.add_layers(run, effect.params["bond_list"].split(","), effect.params["count"])


def _refresh_free(run, effect):
    run["game"]["freeRefresh"] += effect.params["count"]


def _next_golden(items):
    """The hooks of an extra that turns the next `count` bought operators, or items, into their merged self."""
    def fits(identifier):
        piece = pieces.catalog()[identifier]
        return piece.is_item == items and piece.merged is not None

    def taken(run, effect):
        extras = run["game"]["extras"]
        first = next(extra for extra in extras if extra["effectId"] == effect.effect_id)
        first["left"] = first.get("left", 0) + effect.params["count"]
        if first is not effect.extra:
            extras.remove(effect.extra)

    def bought_as(run, effect, identifier):
        return pieces.catalog()[identifier].merged if fits(identifier) else identifier

    def bought(run, effect, identifier):
        if fits(identifier):
            effect.extra["left"] -= 1
            if not effect.extra["left"]:
                run["game"]["extras"].remove(effect.extra)

    return {"taken": taken, "bought_as": bought_as, "bought": bought}


def _in_fights(run, effect):
    board.add_special_effect(run, effect.effect_id)


def _in_fight_when(holds):
    """The hook of an extra that works in the next fight when `holds(run, count)` at the end of the rest phase."""
    def prep_fin(run, effect):
        if holds(run, effect.params["count"]):
            board.add_special_effect(run, effect.effect_id, once=True)

    return prep_fin


def _full_row(run, count):
    rows = [char["position"] >> 16 for char in board.fielded(run)]
    return any(rows.count(row) >= count for row in rows)


ENTRIES = (
    Effect(id="add_enemy_kill_gain_coin", taken=_add_bounty),
    Effect(id=PERFECT_BOUNTY, taken=_add_bounty),
    Effect(id="global_special_choice_gain_equip", taken=_give_items),
    Effect(id="single_special_choice_gain_bond_chess", taken=_give_operator),
    Effect(id="global_special_choice_bond_addlayer", taken=_add_layers),
    Effect(
        id="global_special_choice_gain_coin", taken=lambda run, effect: shop.gain_coins(run, effect.params["count"]),
    ),
    Effect(id="global_special_choice_refresh_free", taken=_refresh_free),
    Effect(id="single_special_choice_gloden_equip_chess", **_next_golden(items=True)),
    Effect(id="single_special_choice_gloden_char_chess", **_next_golden(items=False)),
    Effect(id="global_special_choice_all_activated", taken=_in_fights),
    Effect(
        id="global_special_choice_prep_finish_bench_at_least",
        prep_fin=_in_fight_when(lambda run, count: len(board.in_hand(run)) >= count),
    ),
    Effect(
        id="global_special_choice_prep_finish_bench_at_most",
        prep_fin=_in_fight_when(lambda run, count: len(board.in_hand(run)) <= count),
    ),
    Effect(id="global_special_choice_prep_finish_same_row_at_least", prep_fin=_in_fight_when(_full_row)),
)
