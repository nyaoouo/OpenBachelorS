"""Reset the current 保全派驻 dispatch without settling or changing a run."""
from ..const.filepath import CLIMB_TOWER_TABLE
from ..limit_reset import LimitReset
from ..util.const_json_loader import const_json_loader
from .game import TOWER_SEASON_DISPATCH, refresh_opening_tower_period
from .seasons import TOWER_SEASON_MISSIONS, tower_layer_ledger, tower_season


def _season(player_data, timestamp):
    if "tower" not in player_data or "season" not in player_data["tower"]:
        return
    tower = player_data["tower"]
    season = tower["season"]
    extra = player_data.extra_save.save_obj
    info = tower_season(player_data, timestamp)
    dispatch = info["dispatchId"]
    table = const_json_loader[CLIMB_TOWER_TABLE]
    ledger = tower_layer_ledger(player_data, table)
    ledger["dispatches"].pop(dispatch, None)
    extra.get(TOWER_SEASON_MISSIONS, {}).pop(dispatch, None)
    previous = extra.get(TOWER_SEASON_DISPATCH, season["id"])
    # On first sync, legacy claims and mixed missions would return to their original season.
    if dispatch == info["id"]:
        for _, tower_id in info["towers"]:
            ledger["unassignedClaims"].pop(tower_id, None)
    if previous == dispatch or (dispatch == info["id"] and season["id"] != info["id"]):
        for _, mission_id in table["missionGroup"][info["id"]]["missionIds"]:
            if mission_id in season["missions"]:
                mission = season["missions"][mission_id]
                mission["value"], mission["hasRecv"] = 0, False
    if previous == dispatch:
        records = tower["outer"]["towers"]
        for _, tower_id in info["towers"]:
            if tower_id in records:
                records[tower_id]["reward"] = []
    season["period"]["termTs"] = 0
    refresh_opening_tower_period(player_data, timestamp)


ENTRY = LimitReset(id="tower_season", name="保全派驻任务、首次通关奖励与模组材料", season=_season)
