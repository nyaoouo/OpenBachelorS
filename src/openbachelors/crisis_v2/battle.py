from uuid import uuid4

from . import classic
from .season import (
    CRISIS_LAST_SETTLEMENT,
    completed_keypoints,
    completed_nodes,
    completed_rotations,
    initialize_opening_crisis_season,
    crisis_catalog,
    crisis_map_progress,
    crisis_scores,
    refresh_opening_crisis,
    unlock_rotation_runes,
    valid_opening_crisis_score,
)
from .missions import record_opening_crisis_missions
from .score import score_opening_crisis_selection
from .snapshot import (
    CRISIS_BEST_SNAPSHOTS,
    crisis_squad_snapshot,
    record_opening_crisis_comments,
)
from ..building.visit import record_opening_assist_clear
from ..quest.stage import COMPLETE, FAILED, PASSED
from ..medals.crisis_v2 import judge_crisis_medals, record_assist_win
from ..mission.missions import record_opening_mission_progress
from ..push_message import message, push


CRISIS_BATTLE = "opening_crisis_battle"


def crisis_battle_error(error):
    return {"result": 1, "error": error}


def start_opening_crisis_battle(player_data, request, timestamp):
    if not isinstance(request, dict):
        return crisis_battle_error("invalid_crisis_request")
    catalog = refresh_opening_crisis(player_data)
    if catalog is None:
        return crisis_battle_error("crisis_not_open")

    map_id = request.get("mapId")
    selected = request.get("runeSlots")
    if not isinstance(map_id, str) or map_id not in catalog["mapStageDataMap"]:
        return crisis_battle_error("unknown_crisis_map")
    if not isinstance(selected, list) or not all(isinstance(node, str) for node in selected):
        return crisis_battle_error("invalid_crisis_runes")

    detail = catalog["mapDetailDataMap"][map_id]
    progress = crisis_map_progress(player_data, catalog, map_id)
    try:
        scored = score_opening_crisis_selection(
            catalog,
            map_id,
            selected,
            unlocked_keypoints=completed_keypoints(progress, detail),
            completed_rotation_maps=completed_rotations(player_data, crisis_catalog(catalog["seasonId"])),
        )
    except ValueError as error:
        return crisis_battle_error(str(error))

    stage_id = catalog["mapStageDataMap"][map_id]["stageId"]
    selection = {
        "seasonId": catalog["seasonId"],
        "mapId": map_id,
        "stageId": stage_id,
        "runeSlots": selected,
        "squad": request.get("squad"),
        "assistFriend": request.get("assistFriend"),
    }
    extra = player_data.extra_save.save_obj
    prior = extra.get(CRISIS_BATTLE)
    is_classic = classic.is_classic(map_id)
    if _valid_attempt(prior) and all(prior.get(key) == value for key, value in selection.items()):
        if not is_classic or prior.get("classicMap", map_id) == extra[classic.CLASSIC_MAP]:
            return {"result": 0, "battleId": prior["battleId"]}
    if is_classic:
        selection["classicMap"] = extra[classic.CLASSIC_MAP]

    battle_id = str(uuid4())
    extra[CRISIS_BATTLE] = {
        **selection, **scored, "battleId": battle_id, "startedTs": timestamp,
        "squadSnapshot": crisis_squad_snapshot(
            player_data, selection["squad"], selection["assistFriend"]
        ),
    }
    return {"result": 0, "battleId": battle_id}


def _valid_attempt(attempt):
    return (
        isinstance(attempt, dict)
        and all(
            isinstance(attempt.get(key), str) and attempt[key]
            for key in ("battleId", "seasonId", "mapId", "stageId")
        )
        and all(
            isinstance(attempt.get(key), list) and all(isinstance(value, str) for value in attempt[key])
            for key in ("runeIds", "runeSlots", "completedPackIds")
        )
        and valid_opening_crisis_score(attempt.get("score"))
    )


def _matches_battle(attempt, summary):
    return (
        isinstance(attempt, dict)
        and bool(attempt.get("battleId"))
        and "mapId" in attempt and "stageId" in attempt
        and summary.get("battleId") == attempt["battleId"]
        and summary.get("mapId", attempt["mapId"]) == attempt["mapId"]
        and summary.get("stageId", attempt["stageId"]) == attempt["stageId"]
    )


def _record_victory(player_data, catalog, progress, attempt, summary, response, prior_score):
    selection = attempt["score"]
    new_best = prior_score is None or sum(selection) > sum(prior_score)
    is_classic = classic.is_classic(attempt["mapId"])
    if is_classic:
        maxima = selection if new_best else prior_score
    else:
        maxima = [max(old, new) for old, new in zip(response["scoreRecord"], selection)]
    maxima_changed = maxima != response["scoreRecord"]
    if maxima != progress["scoreTotal"].copy():
        progress["scoreTotal"] = maxima
    response["scoreRecord"] = maxima
    response["scoreCurrent"] = selection

    completed = completed_nodes(progress)
    spot = catalog["mapDetailDataMap"][attempt["mapId"]]
    for node_id in attempt["runeSlots"]:
        if node_id not in completed:
            key = "exRunes" if node_id in spot["dailyRuneUnlcokDataMap"] else "rune"
            progress[key][node_id] = 3
    response["runeCount"][1] = len(completed.union(attempt["runeSlots"]))
    record_opening_crisis_comments(spot, progress, response, attempt, summary)

    if not progress["state"]:
        progress["state"] = 1
    if is_classic:
        response["isNewRecord"] = new_best
        return
    permanent = "scoreSingle" in progress
    crisis = player_data["crisisV2"]
    if permanent and (maxima_changed or new_best):
        # The client validates its cached snapshot against this marker, independently of battle time.
        crisis["newRecordTs"] = max(response["ts"], crisis["newRecordTs"] + 1)
    if not new_best:
        if permanent and progress["scoreSingle"].copy() != prior_score:
            progress["scoreSingle"] = prior_score
        return

    response["isNewRecord"] = True
    if permanent:
        progress["scoreSingle"] = selection
    elif response["ts"] > crisis["newRecordTs"]:
        crisis["newRecordTs"] = response["ts"]
    squad = attempt.get("squad")
    assist = attempt.get("assistFriend")
    squad_snapshot = attempt.get("squadSnapshot")
    if squad_snapshot is None:
        squad_snapshot = crisis_squad_snapshot(player_data, squad, assist, historical=True)
    snapshot = {
        "battleId": attempt["battleId"],
        "stageId": attempt["stageId"],
        "scoreCurrent": selection,
        "scoreRecord": maxima,
        "runeIdList": attempt["runeIds"],
        "squad": squad,
        "assistFriend": assist,
        "ts": response["ts"],
        "oldCommentIdList": response["commentOld"],
        "newCommentIdList": response["commentNew"],
        **squad_snapshot,
    }
    if type(summary.get("leftHp")) is int:
        snapshot["leftHp"] = summary["leftHp"]
    best_by_season = player_data.extra_save.save_obj.setdefault(CRISIS_BEST_SNAPSHOTS, {})
    best_by_season.setdefault(attempt["seasonId"], {})[attempt["mapId"]] = snapshot


def settle_opening_crisis_battle(player_data, summary, timestamp):
    outcome = summary.get("completeState") if isinstance(summary, dict) else None
    if type(outcome) is not int or outcome not in (FAILED, PASSED, COMPLETE):
        return crisis_battle_error("invalid_crisis_result")

    extra = player_data.extra_save.save_obj
    receipt = extra.get(CRISIS_LAST_SETTLEMENT)
    if (
        _matches_battle(receipt, summary)
        and outcome == receipt.get("completeState")
        and isinstance(receipt.get("response"), dict)
    ):
        return receipt["response"].copy()
    attempt = extra.get(CRISIS_BATTLE)
    if not _valid_attempt(attempt) or not _matches_battle(attempt, summary):
        return crisis_battle_error("crisis_battle_not_active")

    catalog = crisis_catalog(attempt["seasonId"])
    map_id = attempt["mapId"]
    is_classic = classic.is_classic(map_id)
    # Battles from before the season split used the level id as their only key.
    key = attempt.get("classicMap", map_id)
    if is_classic and catalog is not None:
        catalog = classic.with_classic_map(catalog, key)
    if (
        catalog is None
        or map_id not in catalog["mapStageDataMap"]
        or catalog["mapStageDataMap"][map_id]["stageId"] != attempt["stageId"]
    ):
        return crisis_battle_error("crisis_battle_catalog_unavailable")

    # Resume directly in the season saved at start, even if getInfo now selects another.
    if is_classic:
        progress = classic.map_progress(player_data, key)
        maxima = progress["scoreTotal"]
        prior_score = maxima if progress["state"] else None
    else:
        initialize_opening_crisis_season(player_data, catalog)
        progress = crisis_map_progress(player_data, catalog, map_id)
        prior = extra.get(CRISIS_BEST_SNAPSHOTS, {}).get(attempt["seasonId"], {}).get(map_id, {})
        prior_score, maxima = crisis_scores(progress, prior)
        if not prior and not progress["state"] and not any(prior_score):
            prior_score = None
    count = len(completed_nodes(progress))
    response = {
        "result": 0,
        "mapId": map_id,
        "runeIds": attempt["runeIds"],
        "isNewRecord": False,
        "scoreRecord": maxima,
        "scoreCurrent": [0] * 6,
        "runeCount": [count, count],
        "commentNew": [],
        "commentOld": progress["comment"].copy() if "comment" in progress else [],
        "ts": timestamp,
    }
    if outcome != FAILED:
        _record_victory(player_data, catalog, progress, attempt, summary, response, prior_score)
        record_opening_crisis_missions(catalog, progress, attempt)
        if is_classic:
            classic.project_progress(player_data, key)
        if attempt.get("assistFriend"):
            if not is_classic:
                record_assist_win(player_data, attempt["seasonId"])
            record_opening_assist_clear(player_data, {"usedAssist": True}, outcome)
            record_opening_mission_progress(player_data, "StageWithAssistChar")

    extra[CRISIS_LAST_SETTLEMENT] = {
        "battleId": attempt["battleId"],
        "seasonId": attempt["seasonId"],
        "mapId": map_id,
        "stageId": attempt["stageId"],
        "completeState": outcome,
        "response": response.copy(),
    }
    del extra[CRISIS_BATTLE]
    if not is_classic:
        # A new request replaying the receipt must not present the unlock again.
        if outcome != FAILED and map_id in completed_rotations(player_data, catalog):
            main_id, slots = unlock_rotation_runes(player_data, catalog, map_id)
            if slots and player_data["crisisV2"]["current"] == attempt["seasonId"]:
                push(response, message("crisisV2UnlockExRune", {
                    "seasonId": attempt["seasonId"], "pMapId": main_id, "tMapId": map_id, "slotIds": slots,
                }))
        judge_crisis_medals(player_data, timestamp)
    return response
