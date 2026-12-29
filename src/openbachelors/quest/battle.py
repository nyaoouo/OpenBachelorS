"""Start and finish of a battle in the opening mode."""
from .. import content, features
from ..util.faketime import faketime
from ..util.helper import decode_battle_log
from ..medals.activity_battle import record_opening_activity_battle_medals
from ..building.intimacy import emit_assist_full_favor
from ..building.visit import record_opening_assist_clear
from ..mission.missions import (
    record_opening_battle_missions,
    refresh_opening_missions,
)
from ..side_story.events import record_side_story_campaign
from ..char_build.equipment import (
    award_opening_battle_trust,
    record_opening_module_battle,
    remember_opening_battle_squad,
)
from .enemy_handbook import record_opening_enemy_encounters
from .stage import (
    BATTLE_ATTEMPT_KEY,
    FAILED,
    battle_error,
    settle_opening_battle,
    start_opening_battle,
)


def battle_start(player_data, request_json):
    extra = player_data.extra_save.save_obj
    previous = extra.get(BATTLE_ATTEMPT_KEY)
    response = start_opening_battle(player_data, request_json)
    attempt = extra.get(BATTLE_ATTEMPT_KEY)
    if response["result"] == 0 and attempt is not previous:
        remember_opening_battle_squad(
            player_data, attempt, request_json.get("squad"), request_json.get("squadId"),
            request_json.get("assistFriend"),
        )
        content.side_story_battle_started(player_data, attempt, request_json)
        for hook in features.FEATURES.hooks("battle_started"):
            hook(player_data, attempt, request_json)
    return response


def battle_finish(player_data, request_json):
    data = request_json.get("data")
    if not isinstance(data, str):
        return battle_error("Missing battle result")
    try:
        summary = decode_battle_log(player_data, data)
    except ValueError:
        return battle_error("Invalid battle result")
    started = player_data.extra_save.save_obj.get(BATTLE_ATTEMPT_KEY, {})
    stage_id = started.get("stageId")
    stages = player_data["dungeon"]["stages"]
    first_complete = isinstance(stage_id, str) and stage_id in stages and stages[stage_id]["state"] < 3
    if isinstance(summary, dict):
        if "battleData" not in summary and "battleData" in request_json:
            summary["battleData"] = request_json["battleData"]
        for hook in content.REGISTRY.hooks("battle_judged"):
            if (state := hook(player_data, started, summary)) is not None:
                summary["completeState"] = state
    response = settle_opening_battle(player_data, summary)
    if response["result"] == 0:
        attempt = player_data.extra_save.save_obj[BATTLE_ATTEMPT_KEY]
        if not attempt["practice"]:
            record_opening_enemy_encounters(player_data, attempt["stageId"], summary)
        trust_changed = award_opening_battle_trust(player_data, attempt, summary)
        if trust_changed:
            emit_assist_full_favor(player_data, response)
        record_opening_module_battle(player_data, attempt, summary)
        for hook in content.REGISTRY.hooks("battle_counted"):
            hook(player_data, attempt, summary, response, first_complete)
        record_side_story_campaign(player_data, attempt, summary.get("killCnt"))
        record_opening_battle_missions(player_data, attempt)
        record_opening_assist_clear(player_data, attempt, attempt["completeState"])
        if trust_changed and attempt["completeState"] == FAILED:
            refresh_opening_missions(player_data)
        record_opening_activity_battle_medals(player_data, attempt, summary)
        timestamp = int(faketime())
        for hook in content.REGISTRY.hooks("battle_settled"):
            hook(player_data, attempt, summary, response, timestamp)
        for hook in features.FEATURES.hooks("battle_settled"):
            hook(player_data, attempt, summary, response, timestamp)
    return response
