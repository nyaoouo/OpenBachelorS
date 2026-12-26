"""The medal templates of 卫戍协议 (auto_chess_perm), read from what the account's games left behind."""
from ..modes.auto_chess_perm import settle
from ..modes.auto_chess_perm.missions import claimed_missions
from ..modes.auto_chess_perm.shops import SPENT
from ..modes.auto_chess_perm.state import SEASON, current_version, saved, season_state, season_table
from .base import Counter
from .counters import has_write


def _written(pending):
    # A settled game, a purchase and a claimed mission all change the synced season.
    return has_write(pending.get("autochessPerm", {}))


def _counter(template, count, target=-1):
    """A counter of the season its first parameter names; `count` is (player_data, params) -> int and `target` the
    place of the number to reach."""
    def value(data, params):
        if params[0] != SEASON or current_version() is None or "autochessPerm" not in data.player_data:
            return None
        return count(data.player_data, params), int(params[target])

    return Counter(id=template, value=value, written=_written)


def _best_layers(player_data, params):
    """The layers that as many of the named bonds reached as the medal asks for."""
    layers = settle.totals(player_data)["maxLayers"]
    return sorted((layers.get(bond, 0) for bond in params[1].split(",")), reverse=True)[int(params[2]) - 1]


def _badges(player_data, params):
    """Strategies with as many clears as their first badge takes."""
    bands = season_table()["bandDataListDict"]
    return sum(
        row["passCnt"] >= bands[band_id]["victorCount"]
        for band_id, row in season_state(player_data)["band"] if band_id in bands
    )


ENTRIES = (
    _counter("ActivityCoinCost", lambda player_data, params: saved(player_data).get(SPENT, 0)),
    _counter(
        "ActivityAutoChessPassGame",
        lambda player_data, params: settle.clears(player_data, params[2].split(";")), target=1,
    ),
    _counter("ActivityAutoChessCharChessUpgrade", lambda player_data, params: settle.totals(player_data)["merges"]),
    _counter(
        "ActivityAutoChessPassWithBandAccumulative",
        lambda player_data, params: sum(row["passCnt"] > 0 for _, row in season_state(player_data)["band"]),
    ),
    _counter("AutoChessMissionsSome", lambda player_data, params: claimed_missions(player_data)),
    _counter("AutoChessBondAtLeastLayer", _best_layers),
    _counter(
        "ActivityAutoChessPassWithBondAccumulative",
        lambda player_data, params: len(settle.totals(player_data)["wonBonds"]),
    ),
    _counter("ActivityAutoChessBandBadgeCount", _badges),
)
