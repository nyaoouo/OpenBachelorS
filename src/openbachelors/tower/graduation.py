"""tower 保全派驻 at graduation: every released place cleared; the attempt under way stays as it is."""
from ..const.filepath import CLIMB_TOWER_TABLE
from ..graduation import Graduation, keep_unique, raise_rows
from ..modes.refresh import has_opening_tower_pass
from ..util.const_json_loader import const_json_loader
from .missions import tower_mission_target
from .records import tower_god_card_available, tower_record
from .rewards import reached_tower_layers
from .seasons import adopt_tower_choice, refresh_opening_tower_season, tower_layer_ledger
from .sweep import refresh_opening_tower_sweep_flags


def _released(table, timestamp):
    """(tower ids, card ids) of the table without those which only a season not yet started brings."""
    started, coming = set(), set()
    for _, season in table["seasonInfos"]:
        towers = [tower_id for _, tower_id in season["towers"]]
        cards = [card_id for _, card_id in season["seasonCards"]]
        cards += [table["towers"][tower_id]["cardId"] for tower_id in towers if tower_id in table["towers"]]
        (started if season["startTs"] <= timestamp else coming).update(towers, cards)
    hidden = coming - started
    return (
        [tower_id for tower_id, _ in table["towers"] if tower_id not in hidden],
        [card_id for card_id, _ in table["mainCards"] if card_id not in hidden],
    )


def _layer_rewards(player_data, table, season, tower_id, timestamp):
    """In this dispatch, layers not reached yet count as claimed; reached ones stay claimable."""
    reached, claimed = reached_tower_layers(player_data, table, season, tower_id)
    claimed = claimed.copy()
    skipped = [
        row for _, row in table["towers"][tower_id]["taskInfo"]
        if row["levelNum"] > reached and row["levelNum"] not in claimed
    ]
    if not skipped:
        return
    keep_unique(player_data, [reward for row in skipped for _, reward in row["rewards"]], timestamp)
    claimed = sorted({*claimed, *(row["levelNum"] for row in skipped)})
    dispatches = tower_layer_ledger(player_data, table)["dispatches"]
    dispatches.setdefault(season["dispatchId"], {}).setdefault(tower_id, {})["claimed"] = claimed
    tower_record(player_data, tower_id)["reward"] = claimed


def _record(player_data, table, tower_id, in_season):
    """Clear every layer; in_season: the season played has the tower, so the ledger holds its claims."""
    info = table["towers"][tower_id]
    record = tower_record(player_data, tower_id)
    for key, layers in (("best", info["levels"]), ("hardBest", info["hardLevels"])):
        if layers and record[key] < len(layers):
            record[key] = len(layers)
    if info["hardLevels"] and not record["unlockHard"]:
        record["unlockHard"] = True
    if info["towerType"] == "TRAINING":
        training = player_data["tower"]["outer"]["training"]
        if tower_id not in training or not training[tower_id]:
            training[tower_id] = 1
    if in_season or info["taskInfo"] is None:
        return
    # Outside the season the list only shows; a season which brings the tower back writes its own.
    levels = {row["levelNum"] for _, row in info["taskInfo"]}
    claimed = record["reward"].copy()
    if not levels <= set(claimed):
        record["reward"] = sorted(levels | set(claimed))


def _missions(player_data, table, season, timestamp):
    """The season's tasks not reached yet count as claimed; reached ones stay claimable."""
    missions = player_data["tower"]["season"]["missions"]
    for _, mission_id in table["missionGroup"][season["id"]]["missionIds"]:
        rule = table["missionData"][mission_id]
        state, target = missions[mission_id], tower_mission_target(rule)
        if state["hasRecv"] or state["value"] >= target:
            continue
        keep_unique(player_data, [reward for _, reward in rule["rewards"]], timestamp)
        state["value"] = state["target"] = target
        state["hasRecv"] = True


def _graduated(player_data, timestamp):
    table = const_json_loader[CLIMB_TOWER_TABLE]
    outer = player_data["tower"]["outer"]
    if outer["hasTowerPass"] != 1:
        outer["hasTowerPass"] = 1
    adopt_tower_choice(player_data, timestamp)
    season = refresh_opening_tower_season(player_data, timestamp)
    season_towers = [tower_id for _, tower_id in season["towers"]]
    towers, cards = _released(table, timestamp)
    # Before the records: what counts as reached is read from them.
    for tower_id in season_towers:
        _layer_rewards(player_data, table, season, tower_id, timestamp)
    for tower_id in towers:
        _record(player_data, table, tower_id, tower_id in season_towers)
    _missions(player_data, table, season, timestamp)
    raise_rows(
        outer["pickedGodCard"],
        {card_id: table["mainCards"][card_id]["subCardIds"].copy() for card_id in cards},
        timestamp,
    )
    passes = {
        card_id: [
            tower_id for tower_id in season_towers
            if tower_god_card_available(table, tower_id, season["id"], card_id)
        ]
        for card_id in cards
    }
    raise_rows(
        player_data["tower"]["season"]["passWithGodCard"],
        {card_id: passed for card_id, passed in passes.items() if passed},
        timestamp,
    )
    # As a login does, so that the next one finds nothing to add.
    refresh_opening_tower_season(player_data, timestamp)
    refresh_opening_tower_sweep_flags(player_data, timestamp)


ENTRY = Graduation(
    id="tower",
    name="保全派驻",
    note="进行中的作战不变。",
    opened=has_opening_tower_pass,
    graduated=_graduated,
)
