"""act3autochess 卫戍协议:规程: the missions 关键目标, what their points pay, and the medals after a settlement."""

from collections.abc import Callable
from dataclasses import dataclass

from ...activities.base import Activity
from ...const.filepath import ACTIVITY_TABLE
from ...mission.missions import grant_mission_reward, mission_progress, refresh_opening_mission_medals
from ...registry import Entry, Registry
from ...resource.stock_base import log_unsupported
from ...util.const_json_loader import const_json_loader
from . import board
from .settle import Booking, clears, won
from .shops import pay_coins, season_wallet
from .state import SEASON, activity_rewards, bind, edition_id, rules, season_state, season_table, served


OPEN, CLAIMED = 2, 3


@dataclass(frozen=True, kw_only=True)
class MissionTemplate(Entry):
    """A mission template of the season; its `param` is [type, activity, modes, ...]."""

    # The mission is made or a game is settled: (param) -> the number to reach
    target: Callable
    # A game of one of its modes is settled: (player_data, run, param) -> the number reached; the best one is kept
    value: Callable


def _bond_layers(player_data, run, param):
    layers = run["game"]["layers"]
    return max((layers.get(bond, 0) for bond in board.active_bonds(run) if bond in param[3].split(";")), default=0)


TEMPLATES: Registry[MissionTemplate] = Registry("auto-chess-missions", lambda: (
    MissionTemplate(
        id="ActAutoChessSeasonPassRound", target=lambda param: 1,
        value=lambda player_data, run, param: int(run["game"]["stats"]["passed"] >= int(param[3])),
    ),
    MissionTemplate(
        id="ActAutoChessSeasonPassGame", target=lambda param: int(param[3]),
        value=lambda player_data, run, param: clears(player_data, param[2].split(";")),
    ),
    MissionTemplate(
        id="ActAutoChessSeasonBondEffectCnt", target=lambda param: int(param[4]),
        value=lambda player_data, run, param: _bond_layers(player_data, run, param) if won(run) else 0,
    ),
    MissionTemplate(
        id="ActAutoChessSeasonBondEffectCntWithoutPassGame", target=lambda param: int(param[4]), value=_bond_layers,
    ),
))


def _rules():
    """{mission id: row} of the season's missions with a template of ours."""
    found = {}
    track = activity_rewards()
    group = track["activityId"] if track else SEASON
    rows = track["missionData"] if track else const_json_loader[ACTIVITY_TABLE]["missionData"]
    for _, row in rows:
        if row["missionGroup"] != group:
            continue
        if TEMPLATES.get(row["template"]) is None:
            log_unsupported(f"auto-chess-mission:{row['template']}", "卫戍协议的这种关键目标尚未实现，不会出现进度")
        else:
            found[row["id"]] = row
    return found


def _rows(player_data):
    missions = player_data["mission"]["missions"]
    if "ACTIVITY" not in missions:
        missions["ACTIVITY"] = {}
    return missions["ACTIVITY"]


def claimed_missions(player_data):
    rows = _rows(player_data)
    return sum(mission_id in rows and rows[mission_id]["state"] == CLAIMED for mission_id in _rules())


def _create(player_data):
    rows = _rows(player_data)
    for mission_id, rule in _rules().items():
        if mission_id not in rows:
            target = TEMPLATES.get(rule["template"]).target(rule["param"].copy())
            rows[mission_id] = mission_progress(OPEN, target, 0)


def _count(player_data, run, data, timestamp):
    rows = _rows(player_data)
    track = activity_rewards()
    aliases = rules()["modeMap"] if track else None
    for mission_id, rule in _rules().items():
        param, template = rule["param"].copy(), TEMPLATES.get(rule["template"])
        if aliases:
            param[2] = ";".join(aliases[key] for key in param[2].split(";") if key in aliases)
        if rows[mission_id]["state"] == OPEN and run["modeId"] in param[2].split(";"):
            reached = max(template.value(player_data, run, param), rows[mission_id]["progress"].copy()[0]["value"])
            rows[mission_id] = mission_progress(OPEN, template.target(param), reached)
    if track:
        _pay_points(player_data, season_state(player_data)["missionPoint"], [])


def claim(player_data, _activity_id, mission_ids, timestamp):
    """Turn finished missions into points and return what those points pay by themselves."""
    bind(player_data)
    track = activity_rewards()
    rows, table, items = _rows(player_data), _rules(), []
    if not any(key in table and key in rows for key in mission_ids):
        return []
    points = season_state(player_data)["missionPoint"]
    for mission_id in mission_ids:
        if mission_id not in table or rows[mission_id]["state"] != OPEN:
            continue
        progress = rows[mission_id]["progress"].copy()[0]
        if progress["value"] < progress["target"]:
            continue
        rows[mission_id]["state"] = CLAIMED
        for _, reward in table[mission_id]["rewards"]:
            if reward["type"] == "AUTOCHESS_MISSION_POINT":
                points["point"] += reward["count"]
            elif track and reward["type"] == "ACTIVITY_ITEM" and reward["id"] == track["tokenId"]:
                pay_coins(player_data, reward["count"], from_game=False)
                items.append(reward.copy())
            else:
                grant_mission_reward(player_data, reward, items)
    _pay_points(player_data, points, items)
    refresh_opening_mission_medals(player_data, timestamp)
    return items


def _pay_points(player_data, points, items):
    token, cost = season_table()["constData"]["milestoneId"], 0
    received = points["recv"].copy()
    # The client lights a badge of the rows ahead for each point, so an edition has its total in the wallet only.
    total = season_wallet(player_data)["coin"] if activity_rewards() else points["point"]
    for row in sorted((row for _, row in season_table()["periodicalRewards"]), key=lambda row: row["sortIndex"]):
        cost += row["periodicalPointCost"]
        if cost > total or row["id"] in received:
            continue
        received.append(row["id"])
        for _, reward in row["rewards"]:
            if reward["id"] == token:
                pay_coins(player_data, reward["count"], from_game=False)
                items.append(reward.copy())
            else:
                grant_mission_reward(player_data, reward, items)
    points["recv"] = received


def _project_points(player_data, response_data, deleted):
    """The save keeps the total. The client wants what the received rows left, for the rows ahead."""
    seasons = response_data.get("autochessPerm", {}).get("seasons", {})
    shown = seasons.get(SEASON, {}).get("missionPoint", {})
    # A claim that pays nothing sends the received rows alone.
    if "point" not in shown or edition_id(player_data) or not served():
        return
    rows = season_table()["periodicalRewards"]
    spent = sum(row["periodicalPointCost"] for _, row in rows if row["id"] in shown["recv"])
    shown["point"] = max(shown["point"] - spent, 0)


def _judge_medals(player_data, run, data, timestamp):
    refresh_opening_mission_medals(player_data, timestamp)


def _supported(activity_id):
    return activity_id == SEASON and served()


ENTRIES = (
    Booking(id="missions", refresh=_create, settled=_count),
    Booking(id="medals", settled=_judge_medals),
)
ACTIVITY = Activity(
    id="AUTOCHESS", supported=_supported, claim_missions=claim, project=_project_points,
    mission_alias=lambda player_data, requested_id: edition_id(player_data) == requested_id,
)
