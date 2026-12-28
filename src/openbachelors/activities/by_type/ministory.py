"""故事集: the token that its own, the main and the resource stages drop for the AP they cost."""
import random

from ...const.filepath import ACTIVITY_TABLE, STAGE_TABLE
from ...util.const_json_loader import const_json_loader
from ...quest.drops import grant_battle_item, load_stage_drop_multiplier, scaled_drop_count
from ...quest.hand_table import hand_section
from ...quest.stage import COMPLETE, PASSED
from ...side_story.events import (
    side_story_battle_activity, side_story_can_enter, side_story_local_rewards, side_story_token_id,
)
from ...side_story.reopen import ACTIVITY_TYPES, MINI_STORY_TYPE, active_reopen, side_story_basic
from ..base import SideStoryPlay


ACTIVITY_IDS = tuple(activity_id for activity_id, kind in ACTIVITY_TYPES.items() if kind == MINI_STORY_TYPE)


def refresh(player_data, activity_id: str, timestamp: int) -> None:
    state = player_data["activity"][MINI_STORY_TYPE][activity_id]
    # Accounts of server1228k hold an empty list, which hides the page of the event's operators.
    if "favorList" not in state or not len(state["favorList"]):
        state["favorList"] = side_story_local_rewards(activity_id)["favorOperators"].copy()


def _dropping_activity(attempt):
    """The mini story of the attempt's own stage, else the reopened one if the attempt started in its battle window."""
    if "openedRetro" in attempt:
        return None
    activity_id = side_story_battle_activity(attempt)
    if activity_id is None and (window := active_reopen()) is not None:
        started = attempt.get("stageConfigTs", 0)
        if side_story_basic(window.activity_id)["startTime"] <= started <= window.battle_end:
            activity_id = window.activity_id
    return activity_id if activity_id in ACTIVITY_IDS else None


def _drop_tokens(player_data, attempt, summary, response, first_complete):
    if attempt["practice"] or attempt["completeState"] < PASSED or not side_story_can_enter(player_data):
        return
    activity_id = _dropping_activity(attempt)
    if activity_id is None:
        return
    stages = const_json_loader[STAGE_TABLE]["stages"]
    zones = const_json_loader[ACTIVITY_TABLE]["activity"][MINI_STORY_TYPE][activity_id]["extraDropZoneList"].copy()
    ap_cost = 0
    # A 磨难 attempt that also paid for the plain stage drops for both.
    for stage_id in {attempt["stageId"], attempt.get("compatibilityStageId", attempt["stageId"])}:
        stage = stages[stage_id] if stage_id in stages else None
        # The announcement leaves out the H stages; raid stages list no repeated token.
        if stage is None or stage["zoneId"] not in zones or stage["difficulty"] != "NORMAL" or stage["appearanceStyle"] == "HIGH_DIFFICULTY":
            continue
        ap_cost += max(0, stage["apCost"])
    count = ap_cost * hand_section("defaultRules")["repeatTokensPerAp"]
    if attempt["completeState"] < COMPLETE:
        count //= 2
    multiplier = load_stage_drop_multiplier()
    total = sum(scaled_drop_count(count, multiplier, random) for _ in range(attempt["settledBattleTimes"]))
    token = {"type": "ACTIVITY_ITEM", "id": side_story_token_id(activity_id), "count": total}
    if total and grant_battle_item(player_data, token, activity_id=activity_id):
        response["unusualRewards"].append(token)


ENTRY = SideStoryPlay(id=MINI_STORY_TYPE, keys=ACTIVITY_IDS, refresh=refresh, battle_counted=_drop_tokens)
