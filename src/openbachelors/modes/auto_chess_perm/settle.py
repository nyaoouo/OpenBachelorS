"""act3autochess 卫戍协议:规程: the settlement of a game and what it leaves on the account.

What all games together brought is kept in `totals`: the strategies and the medals ask for it.
"""

from collections.abc import Callable
from dataclasses import dataclass

from ...const.filepath import CHARACTER_TABLE, CHAR_PATCH_TABLE
from ...registry import Entry, Registry
from ...util.const_json_loader import const_json_loader
from ...resource.stock_base import log_unsupported
from ...util.faketime import faketime
from . import board, effects, pieces
from .shops import pay_coins
from .state import (
    activity_rewards, band_data, refresh_unlocks, required_wins, rules, saved, season_state,
    season_table, unlock_messages,
)
from .wire import SETTLE_SUCCESS


# AutoChessSettleGamePlayerStatus; INTERRUPT (0) hides the rewards behind a warning.
DEAD, PASS = 1, 2


@dataclass(frozen=True, kw_only=True)
class Booking(Entry):
    """One thing a game leaves on the account: coins, unlocks, strategies, missions, medals, in this order."""

    # The season's state is brought up to date, at login and by syncInfo: (player_data)
    refresh: Callable | None = None
    # A game is settled, once: (player_data, run, data, timestamp), `data` is the gameSettleData of the reply.
    # What happened in the game is run["game"]["stats"].
    settled: Callable | None = None


@dataclass(frozen=True, kw_only=True)
class BandCondition(Entry):
    """What unlocks a strategy; the id is `conditionType` of bandDataDict."""

    # At every refresh and settlement: (player_data, row) -> how far the account is towards row["target"], `row` is
    # that of the strategy in `bandUnlocks` of our data
    value: Callable


def won(run):
    return run["game"]["settleState"] == SETTLE_SUCCESS


def totals(player_data):
    """What the settled games brought together, by bond where it is a dictionary."""
    return saved(player_data).setdefault("totals", {
        "coinCost": 0, "refreshes": 0, "upgrades": 0, "sold": 0, "merges": 0, "items": 0,
        # Operators gained, layers added up over the games, most layers in one game.
        "gained": {}, "layers": {}, "maxLayers": {},
        # Most operators of a bond on the board at the end of a won game, and the bonds active in won games.
        "lineup": {}, "wonBonds": [],
    })


def clears(player_data, mode_ids=None):
    """How often these modes were cleared, any mode by default; a multiplayer mode stands for the levels of its
    difficulty."""
    table, modes = season_table()["modeDataDict"], season_state(player_data)["mode"]
    if mode_ids is None:
        return sum(row["completeCnt"] for _, row in modes)
    shared = {
        table[key]["modeDifficulty"] for key in mode_ids if key in table and table[key]["modeType"] == "MULTI"
    }
    return sum(
        modes[mode_id]["completeCnt"] for mode_id, row in table
        if mode_id in modes and (mode_id in mode_ids or row["modeDifficulty"] in shared)
    )


# Coins

def pay_rounds(player_data, run, factor, timestamp=None):
    """卫戍认证 for the rounds passed and the final leader, times the factor of the mode."""
    passed, table = run["game"]["stats"]["passed"], rules()["passRoundCoins"]
    coins = table[min(passed, len(table)) - 1] if passed else 0
    if activity_rewards():
        # Historical single-player multipliers include 2.125.
        return pay_coins(
            player_data, coins * round(factor * 1000) // 1000, from_game=True,
            timestamp=int(faketime()) if timestamp is None else timestamp,
        )
    if run["game"].get("settleState") == SETTLE_SUCCESS:
        coins += rules()["finalBossCoins"]
    return pay_coins(player_data, coins * round(factor * 100) // 100, from_game=True)


def _pay_coins(player_data, run, data, timestamp):
    factor = season_table()["modeDataDict"][run["modeId"]]["factor"]
    record = data["recordInfos"]
    record["farmCoinDelta"] = pay_rounds(player_data, run, factor, timestamp)
    record["farmCoin"] = season_state(player_data)["farmCoin"]


# Levels

def _open_levels(player_data, run, data, timestamp):
    """Count the clear; the beaten hidden leader and many hit points left open one more level each."""
    if not won(run):
        return
    modes, table = season_state(player_data)["mode"], season_table()["modeDataDict"]
    modes[run["modeId"]]["completeCnt"] += 1
    refresh_unlocks(player_data)
    if table[run["modeId"]]["modeDifficulty"] == "FAST":
        return
    start = season_table()["bandDataListDict"][run["bandId"]]["totalHp"]
    bonus = any(record["isHidden"] and record["isDead"] for record in run["game"]["bossRecords"])
    bonus += run["game"]["kept"]["clearHp"] >= start * rules()["bonusLevelHpRatio"]
    levels = sorted(
        (row for _, row in table if row["modeType"] == "SINGLE" and row["modeDifficulty"] != "FAST"),
        key=lambda row: row["sortId"],
    )
    number = next(number for number, row in enumerate(levels) if row["modeId"] == run["modeId"])
    # A bonus cannot skip a level with a multi-clear requirement.
    for row in levels[number + 2:min(number + 2 + bonus, rules()["levelJumpCap"])]:
        if required_wins(row["modeId"]) > 1:
            break
        modes[row["modeId"]]["unlock"] = True


# Strategies

def _add_totals(player_data, run, data, timestamp):
    total, stats, catalog = totals(player_data), run["game"]["stats"], pieces.catalog()
    for name in ("coinCost", "refreshes", "upgrades", "sold", "merges"):
        total[name] += stats[name]
    for identifier, count in stats["gained"].items():
        piece = catalog[int(identifier)]
        if piece.is_item:
            total["items"] += count
        for bond in run["ownBonds"].get(identifier, piece.bonds):
            total["gained"][bond] = total["gained"].get(bond, 0) + count
    for bond, layers in stats["maxLayers"].items():
        total["layers"][bond] = total["layers"].get(bond, 0) + layers
        total["maxLayers"][bond] = max(total["maxLayers"].get(bond, 0), layers)
    if won(run):
        season_state(player_data)["band"][run["bandId"]]["passCnt"] += 1
        total["wonBonds"] = sorted({*total["wonBonds"], *stats["bondFights"]})
        # Two of the same operator count once.
        lineup = {board.piece_of(char).base: board.bonds_of(run, char) for char in board.fielded(run)}
        for bond in {bond for bonds in lineup.values() for bond in bonds}:
            count = sum(bond in bonds for bonds in lineup.values())
            total["lineup"][bond] = max(total["lineup"].get(bond, 0), count)


def _refresh_bands(player_data):
    """Show how far each strategy with a condition is, and unlock those that can be played."""
    bands, progress = player_data["autochessPerm"]["band"], season_state(player_data)["band"]
    targets = rules()["bandUnlocks"]
    active = season_table()["bandDataListDict"]
    for band_id, row in band_data():
        if row["conditionType"] is None or band_id in bands or band_id not in active:
            continue
        condition = CONDITIONS.get(row["conditionType"])
        if condition is None or band_id not in targets:
            log_unsupported(f"auto-chess-band:{band_id}", f"卫戍协议策略「{row['bandName']}」的解锁条件没有本地数值")
            continue
        target = targets[band_id]["target"]
        shown = {"value": min(condition.value(player_data, targets[band_id].copy()), target), "target": target}
        if progress[band_id]["progress"].copy() != shown:
            progress[band_id]["progress"] = shown
        if shown["value"] == target and effects.band_supported(band_id):
            bands[band_id] = 1


def _total(name):
    return lambda player_data, row: totals(player_data)[name]


def _check_bands(player_data, run, data, timestamp):
    conditions = {row["conditionType"] for _, row in band_data()}
    total = totals(player_data)
    if "AutoChessPassRound" in conditions:
        passed = total.setdefault("passed", {})
        mode = run["modeId"]
        passed[mode] = max(passed.get(mode, 0), run["game"]["stats"]["passed"])
    if won(run) and "AutoChessGainProfession" in conditions:
        # A DIY operator may have been replaced in the account's roster during this game.
        chars = const_json_loader[CHARACTER_TABLE]
        forms = const_json_loader[CHAR_PATCH_TABLE]["patchChars"]
        gained = run["game"]["stats"]["gained"]
        best = total.setdefault("bestGain", {})
        counts = {}
        for slot in run["squad"]:
            count = gained.get(str(pieces.identifier_of(slot["chessId"])), 0)
            if count:
                char_id = slot["tmplId"] or slot["charId"]
                profession = (forms if char_id in forms else chars)[char_id]["profession"]
                counts[profession] = counts.get(profession, 0) + count
        for profession, count in counts.items():
            best[profession] = max(best.get(profession, 0), count)
    _refresh_bands(player_data)


def _passed(player_data, row):
    return totals(player_data).get("passed", {}).get(row["mode"], 0)


def _profession(player_data, row):
    return totals(player_data).get("bestGain", {}).get(row["profession"], 0)


def _bond_total(name):
    return lambda player_data, row: totals(player_data)[name].get(row["bond"], 0)


def _clears(player_data, row):
    return clears(player_data, [row["mode"]] if "mode" in row else None)


CONDITIONS: Registry[BandCondition] = Registry("auto-chess-band-conditions", lambda: (
    BandCondition(id="AutoChessPassModeCnt", value=_clears),
    BandCondition(id="AutoChessPassRound", value=_passed),
    BandCondition(id="AutoChessGainProfession", value=_profession),
    BandCondition(id="AutoChessCoinCost", value=_total("coinCost")),
    BandCondition(id="AutoChessSellCharCnt", value=_total("sold")),
    BandCondition(id="AutoChessSelfRefreshCnt", value=_total("refreshes")),
    BandCondition(id="AutoChessEquipChess", value=_total("items")),
    BandCondition(id="AutoChessShopUpCnt", value=_total("upgrades")),
    BandCondition(id="AutoChessSettleCharChess", value=_bond_total("lineup")),
    BandCondition(id="AutoChessGainChessInBondTotal", value=_bond_total("gained")),
    BandCondition(id="AutoChessBondEffectCount", value=_bond_total("layers")),
))


ENTRIES = (
    Booking(id="coins", settled=_pay_coins),
    Booking(id="levels", settled=_open_levels),
    Booking(id="totals", settled=_add_totals),
    Booking(id="bands", refresh=_refresh_bands, settled=_check_bands),
)


def _bookings():
    from . import missions, player_summary

    return (*ENTRIES, *missions.ENTRIES, player_summary.BOOKING)


BOOKINGS: Registry[Booking] = Registry("auto-chess-bookings", _bookings)


def _lineup(player_data, run):
    squad, rows = season_state(player_data)["chessSquad"], []
    for char in board.fielded(run):
        piece = board.piece_of(char)
        base_id = pieces.catalog()[piece.base].chess_id
        # An own operator may be taken off the squad while the game waits.
        if base_id not in squad:
            continue
        slot = squad[base_id]
        rows.append({
            "chessId": piece.chess_id, "equipId": [board.piece_of(item).chess_id for item in board.worn(run, char)],
            "type": slot["type"], "charId": slot["charId"], "tmplId": slot["tmplId"], "skin": slot["skin"],
        })
    return rows


def settle(player_data, run, timestamp):
    """What settleGame answers for a finished game: its gameSettleData and the levels it opened."""
    status, game = player_data["status"], run["game"]
    card_skin = player_data["nameCardStyle"]["skin"]
    selected, templates = card_skin["selected"], card_skin["tmpl"]
    card = {
        "titleList": [], "nickname": status["nickName"], "nicknameNumber": status["nickNumber"],
        "level": status["level"], "trophyNum": 0, "secretary": status["secretary"],
        "secretarySkinId": status["secretarySkinId"],
        "secretarySkinSp": "secretarySkinSp" in status and status["secretarySkinSp"],
        "avatarType": status["avatar"]["type"], "avatarId": status["avatar"]["id"], "nameCardSkinId": selected,
        "nameCardSkinTmpl": templates[selected] if selected in templates else 0,
    }
    data = {
        "modeId": run["modeId"], "bandId": run["bandId"], "startTs": run["startTs"], "endTs": timestamp,
        "gameFinished": True, "isViolation": False,
        "bossRecord": [
            {"bossId": record["bossId"], "isHiddenBoss": record["isHidden"]}
            for record in game["bossRecords"] if record["isDead"]
        ],
        "onStageChars": _lineup(player_data, run),
        "onStageBond": [
            {"bondId": bond, "layer": game["layers"].get(bond, 0)} for bond in board.active_bonds(run)
        ],
        "teamInfo": [{
            "uid": status["uid"], "uidIndex": 1, "channel": 1, "passRound": game["stats"]["passed"],
            "gameCode": PASS if won(run) else DEAD, "card": card,
        }],
        "recordInfos": {"trophy": 0, "farmCoinDelta": 0, "farmCoin": season_state(player_data)["farmCoin"]},
    }
    modes = season_state(player_data)["mode"]
    locked = [mode_id for mode_id, row in modes if not row["unlock"]]
    for settled in BOOKINGS.hooks("settled"):
        settled(player_data, run, data, timestamp)
    opened = [mode_id for mode_id in locked if modes[mode_id]["unlock"]]
    return {"gameSettleData": data, "pushMessage": unlock_messages(opened)}
