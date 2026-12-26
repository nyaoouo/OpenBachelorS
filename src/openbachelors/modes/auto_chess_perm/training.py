"""act3autochess 入门协议: the client plays it alone; finishing it opens the solo modes."""
from ...quest.stage import PASSED, battle_error, finish_response, has_cleared_opening_stage, start_response
from ...util.helper import decode_battle_log
from ...util.run_random import uuid4
from .state import refresh_unlocks, rules, saved, season_table, unlock_messages

ATTEMPT_KEY = "guide"


def new_battle():
    """The reply that starts a battle which costs nothing."""
    return start_response({"battleId": str(uuid4()), "apFailReturn": 0})


def start_guide_battle(player_data):
    if not has_cleared_opening_stage(player_data, rules()["entryStageId"]):
        return battle_error("Garrison Protocol is locked")
    response = new_battle()
    saved(player_data)[ATTEMPT_KEY] = response["battleId"]
    return response


def finish_guide_battle(player_data, request_json):
    try:
        summary = decode_battle_log(player_data, request_json.get("data"))
    except (TypeError, ValueError):
        return battle_error("Invalid battle result")
    store = saved(player_data)
    if ATTEMPT_KEY not in store or summary.get("battleId") != store[ATTEMPT_KEY]:
        return battle_error("Battle is no longer active")
    del store[ATTEMPT_KEY]
    response = finish_response()
    if summary["completeState"] >= PASSED:
        finished = player_data["autochessPerm"]["trainingModeFin"]
        for mode_id, row in season_table()["modeDataDict"]:
            if row["modeType"] == "LOCAL" and mode_id not in finished:
                finished[mode_id] = 1
        response["pushMessage"] = unlock_messages(refresh_unlocks(player_data))
    return response
