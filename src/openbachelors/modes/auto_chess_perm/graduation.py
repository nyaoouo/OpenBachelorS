"""act3autochess 卫戍协议:规程 at graduation: training, solo modes, strategies and 关键目标."""
from ...graduation import Graduation, keep_unique
from ...mission.missions import mission_progress
from ...quest.stage import has_cleared_opening_stage
from .effects import band_supported
from .missions import CLAIMED, OPEN, TEMPLATES, _rows, _rules
from .squad import refresh_season
from .state import bind, edition_id, refresh_unlocks, rules, season_state, season_table, served


POINT = "AUTOCHESS_MISSION_POINT"


def _opened(player_data):
    bind(player_data)
    return not edition_id(player_data) and served() and has_cleared_opening_stage(player_data, rules()["entryStageId"])


def _finish_modes(player_data):
    finished = player_data["autochessPerm"]["trainingModeFin"]
    modes = season_state(player_data)["mode"]
    for mode_id, row in season_table()["modeDataDict"]:
        if row["modeType"] == "LOCAL" and mode_id not in finished:
            finished[mode_id] = 1
        elif row["modeType"] == "SINGLE":
            mode = modes[mode_id]
            if not mode["unlock"]:
                mode["unlock"] = True
            if not mode["completeCnt"]:
                mode["completeCnt"] = 1
    refresh_unlocks(player_data)


def _unlock_bands(player_data):
    bands, shown = player_data["autochessPerm"]["band"], season_state(player_data)["band"]
    targets = rules()["bandUnlocks"]
    for band_id, _ in season_table()["bandDataListDict"]:
        if band_id in bands or not band_supported(band_id):
            continue
        bands[band_id] = 1
        if band_id in targets:
            shown[band_id]["progress"] = {"value": targets[band_id]["target"], "target": targets[band_id]["target"]}


def _finish_missions(player_data, timestamp):
    """Count unfinished 关键目标 as claimed and mark what their points alone reach; no coins are paid."""
    rows, points = _rows(player_data), season_state(player_data)["missionPoint"]
    # Points the player holds or can still claim; rewards up to them stay with the claim.
    reached, waiting = points["point"], 0
    for mission_id, rule in _rules().items():
        row = rows[mission_id] if mission_id in rows else None
        if row is not None and row["state"] == CLAIMED:
            continue
        worth = sum(reward["count"] for _, reward in rule["rewards"] if reward["type"] == POINT)
        if row is not None and row["state"] == OPEN:
            progress = row["progress"].copy()[0]
            if progress["value"] >= progress["target"]:
                waiting += worth
                continue
        keep_unique(player_data, [reward.copy() for _, reward in rule["rewards"]], timestamp)
        target = TEMPLATES.get(rule["template"]).target(rule["param"].copy())
        rows[mission_id] = mission_progress(CLAIMED, target, target)
        points["point"] += worth
    reached += waiting

    cost, received = 0, points["recv"].copy()
    for row in sorted((row for _, row in season_table()["periodicalRewards"]), key=lambda row: row["sortIndex"]):
        cost += row["periodicalPointCost"]
        if reached < cost <= points["point"] + waiting and row["id"] not in received:
            keep_unique(player_data, [reward.copy() for _, reward in row["rewards"]], timestamp)
            received.append(row["id"])
    if received != points["recv"].copy():
        points["recv"] = received


def _graduate(player_data, timestamp):
    # Also fills the squad from the roster as it is now, which the next login would do otherwise.
    refresh_season(player_data)
    _finish_modes(player_data)
    _unlock_bands(player_data)
    _finish_missions(player_data, timestamp)


ENTRY = Graduation(
    id="auto_chess_perm",
    name="卫戍协议",
    opened=_opened,
    graduated=_graduate,
)
