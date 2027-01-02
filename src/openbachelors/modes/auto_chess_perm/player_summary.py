"""act3autochess 卫戍协议:规程: the web page 成就统计 and the records it shows."""
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse, JSONResponse

from ...const.filepath import CHARACTER_TABLE
from ...util.const_json_loader import const_json_loader
from ...util.player_data import PlayerData
from ...util.web_player import WebPlayerError, resolve_web_player
from ...webview.base import WebPage
from ...webview.official import NO_STORE
from . import pieces
from .settle import Booking, clears, totals, won
from .state import (
    SEASON, activity_rewards, band_data, bind, common_table, saved, season_state, season_table, served,
)


# What the page shows of the best single games: {its key: key of run["game"]["stats"]}
BEST = {"coinCost": "coinCost", "sync": "merges", "defeat": "kills", "dmg": "bossDamage"}
TOP = 3
# The head picture of the older editions; the page has its own for the current season.
BANNER_PATH = "/autoChess/alliance.webp"
BANNER = Path(__file__).parents[2] / "web" / "auto_chess" / "alliance.webp"


# Records

def records(player_data):
    """What is counted since the page exists; `mode` and `band` of the season also know the wins before."""
    return saved(player_data).setdefault("records", {
        "games": 0, "won": 0, "streak": 0, "maxStreak": 0, "best": {},
        # By strategy, and the games in which a bond was active in a fight.
        "bands": {}, "activeBonds": {},
        # The game with the most layers of active bonds {"bonds": {bond: layers}, "squad": as the page draws it}.
        "layers": {"bonds": {}, "squad": []},
    })


def _best_layers(kept):
    """The game with the most layers, empty once the season no longer knows one of its bonds."""
    layers, known = kept["layers"], season_table()["bondInfoDict"]
    return layers if all(bond in known for bond in layers["bonds"]) else {"bonds": {}, "squad": []}


def _operator(row):
    """An operator of the settlement as the page draws it."""
    chess = season_table()["charChessDataDict"][row["chessId"]]["status"]
    traps, characters = season_table()["trapChessDataDict"], const_json_loader[CHARACTER_TABLE]
    return {
        "charId": row["tmplId"] or row["charId"], "evolvePhase": int(chess["evolvePhase"].rpartition("_")[2]),
        "charLevel": chess["charLevel"],
        "chessLevel": pieces.catalog()[pieces.identifier_of(row["chessId"])].tier,
        "equips": [characters[traps[item]["charId"]]["skills"][0]["skillId"] for item in row["equipId"]],
    }


def _record(player_data, run, data, timestamp):
    kept, stats, victory = records(player_data), run["game"]["stats"], won(run)
    band = kept["bands"].setdefault(run["bandId"], {"games": 0, "won": 0})
    for counts in (kept, band):
        counts["games"] += 1
        counts["won"] += victory
    kept["streak"] = kept["streak"] + 1 if victory else 0
    kept["maxStreak"] = max(kept["maxStreak"], kept["streak"])
    for key, name in BEST.items():
        # Older games started without some of these.
        kept["best"][key] = max(kept["best"].get(key, 0), stats.get(name, 0))
    for bond in stats["bondFights"]:
        kept["activeBonds"][bond] = kept["activeBonds"].get(bond, 0) + 1
    layers = {row["bondId"]: row["layer"] for row in data["onStageBond"] if row["layer"]}
    if sum(layers.values()) > sum(_best_layers(kept)["bonds"].values()):
        kept["layers"] = {"bonds": layers, "squad": [_operator(row) for row in data["onStageChars"]]}


BOOKING = Booking(id="records", settled=_record)


# The page

def _ranked(counts, known):
    """[{id, value}] of the ids the season knows, the highest first."""
    rows = [{"id": key, "value": value} for key, value in counts.items() if key in known and value]
    return sorted(rows, key=lambda row: -row["value"])


def _single(player_data, kept):
    modes, table = season_state(player_data)["mode"], season_table()["modeDataDict"]
    wins = [
        (row["sortId"], row["name"], modes[key]["completeCnt"], row["modeDifficulty"]) for key, row in table
        if row["modeType"] == "SINGLE" and key in modes and modes[key]["completeCnt"]
    ]
    total = clears(player_data)
    _, name, count, _ = max((row for row in wins if row[3] != "FAST"), default=(0, None, 0, None))
    # Of the games before the records only the wins are known.
    return {"battle": kept["games"] + total - kept["won"], "win": total, "hardModeName": name, "hardWin": count}


def _bands(player_data, kept):
    names, table = band_data(), season_table()["bandDataListDict"]
    # Of the games before the records only the wins are known, so such a strategy has no rate.
    used, rates, passed = {}, {}, []
    for band_id, row in season_state(player_data)["band"]:
        if band_id not in table:
            continue
        counts = kept["bands"].get(band_id, {"games": 0, "won": 0})
        used[band_id] = counts["games"] + row["passCnt"] - counts["won"]
        if counts["games"] and row["passCnt"] == counts["won"]:
            rates[band_id] = round(counts["won"] * 100 / counts["games"])
        if row["passCnt"] >= table[band_id]["victorCount"]:
            passed.append({
                "id": band_id, "name": names[band_id]["bandName"],
                "masterVictor": row["passCnt"] >= table[band_id]["masterVictorCount"],
            })
    top = _ranked(used, table)[:TOP]
    for row in top:
        row.update(name=names[row["id"]]["bandName"], winningRate=rates.get(row["id"]))
    return {"top": top, "pass": passed}


def _bonds(player_data, kept):
    table, common = season_table()["bondInfoDict"], common_table()["bondInfoDict"]
    active, total, best = _ranked(kept["activeBonds"], table), totals(player_data), _best_layers(kept)
    # Won games before the records also tell which bonds were active.
    layers = {
        bond: count for bond, count in total["maxLayers"].items()
        if bond in kept["activeBonds"] or bond in total["wonBonds"]
    }

    def most_active(kind):
        return [row for row in active if common[row["id"]]["bondType"] == kind][:TOP]

    return {
        "top": [{**row, "name": table[row["id"]]["name"]} for row in _ranked(layers, table)[:TOP]],
        "topSeasonBond": most_active("SEASON"), "topRegularBond": most_active("REGULAR"),
        "maxTotalLayer": {"bonds": _ranked(best["bonds"], table), "squad": best["squad"]},
    }


def _season_year():
    return next(row["seasonYear"] for _, row in common_table()["versionInfoDict"] if row["activityId"] == SEASON)


def summary(player_data):
    """playerSummary of the page; what multiplayer brings (teammates, likes, trophies, titles) stays empty."""
    status, kept = player_data["status"], records(player_data)
    single = _single(player_data, kept)
    best = dict(kept["best"])
    if single["win"]:
        best["dmg"] = 100
    banner = {"seasonYearImages": {_season_year(): BANNER_PATH}} if activity_rewards() else {}
    return {
        **banner,
        "player": {
            "uid": status["uid"], "nickname": status["nickName"], "nickNumber": status["nickNumber"],
            "level": status["level"], "avatar": status["avatar"]["id"],
            "nameCard": player_data["nameCardStyle"]["skin"]["selected"],
        },
        "careerTrophy": {}, "trophy": season_state(player_data)["trophyNum"], "beLike": 0,
        "mode": {"single": single, "multi": {}},
        "max": {**best, "singleWin": kept["maxStreak"]},
        "bond": _bonds(player_data, kept), "band": _bands(player_data, kept),
        "season": {"bonds": {key: {"name": row["name"]} for key, row in season_table()["bondInfoDict"]}},
    }


router = APIRouter(include_in_schema=False)


def _reply(data):
    return JSONResponse({"code": 0, "data": data}, headers=NO_STORE)


@router.get("/autoChess/api/user-notice")
async def player_summary_user_notice():
    return _reply({"redDot": False})


@router.get("/api/autoChess/seasons")
async def player_summary_seasons():
    return _reply([{"activityId": SEASON, "seasonYear": _season_year()}] if served() else [])


@router.get(BANNER_PATH)
async def player_summary_banner():
    return FileResponse(BANNER, media_type="image/webp", headers=NO_STORE)


@router.get("/api/autoChess/{activity_id}/playerSummary")
async def player_summary(activity_id: str, code: str = ""):
    try:
        resolve_web_player(code)
    except WebPlayerError as error:
        return JSONResponse({"code": error.status, "msg": error.message, "data": None}, headers=NO_STORE)
    player_data = await PlayerData.create(player_id=code)
    bind(player_data)
    return _reply(summary(player_data))


ENTRY = WebPage(id="/autoChess/index", title="成就统计", router=router)
