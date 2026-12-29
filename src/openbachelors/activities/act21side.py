"""TYPE_ACT21SIDE 叙拉古人·复刻: a new 宴会菜单 on the shared siracusaMap."""
from functools import cache

from ..char_build.equipment import battle_stats, deployment_count
from ..const.filepath import ACTIVITY_TABLE
from ..side_story.events import (
    current_side_story_battle_end, side_story_battle_activity, side_story_local_rewards, side_story_rewards_open,
    sync_side_story_wallet,
)
from ..side_story.local_reopen import local_reopen_ids, local_reopen_record
from ..user.guide import STAGE_STATES
from ..util.const_json_loader import const_json_loader
from .base import MissionPlay, SideStoryPlay
from .common import condition_stats, update_medal_counter


ACTIVITY_TYPE = "TYPE_ACT21SIDE"
ACTIVITY_IDS = tuple(key for key in local_reopen_ids() if local_reopen_record(key).type == ACTIVITY_TYPE)
PROGRESS = "opening_act21side"
MEDALS = frozenset({"ActivityFinishCharCardTask", "ActivityUnlockSiracusaArea", "ActivityLikeOperaComment"})


def _progress(player_data, activity_id):
    return player_data.extra_save.save_obj.setdefault(PROGRESS, {}).setdefault(activity_id, {})


def refresh(player_data, activity_id, timestamp):
    from ..stages.siracusa_map import LIKE_CAP, sync_siracusa_map

    state = sync_side_story_wallet(player_data, activity_id)
    if "favorList" not in state:
        state["favorList"] = side_story_local_rewards(activity_id)["favorOperators"].copy()
    state["isOpen"] = timestamp <= current_side_story_battle_end(activity_id)
    progress = _progress(player_data, activity_id)
    if "likes" not in progress:
        sync_siracusa_map(player_data, timestamp)
        player_data["siracusaMap"]["opera"]["total"] = LIKE_CAP
        progress["likes"] = True
    map_medals(player_data, timestamp)


def map_medals(player_data, timestamp):
    from ..medals.activity import medal_activity_basic
    from ..medals.activity_battle import battle_medal_rules
    from ..stages.siracusa_map import RING_COMPLETED, RING_TAKE_REWARD, siracusa_map_tables

    activity_id = next((key for key in ACTIVITY_IDS if side_story_rewards_open(timestamp, key)), None)
    if activity_id is None:
        return
    activity = medal_activity_basic(activity_id)
    view = player_data["siracusaMap"].copy()
    # The final task counts even while its ring's reward waits.
    completed = sum(
        view["card"].get(card, {}).get("taskRing", {}).get(rings[-1], {}).get("state")
        in (RING_TAKE_REWARD, RING_COMPLETED)
        for card, rings in siracusa_map_tables()["cards"].items()
    )
    for rule in battle_medal_rules(activity, MEDALS):
        params = rule["unlockParam"].copy()
        target = int(params[-1])
        if rule["template"] == "ActivityFinishCharCardTask":
            count = completed
        elif rule["template"] == "ActivityUnlockSiracusaArea":
            count = sum(view["area"].get(area) == 1 for area in params[0].split(";"))
        else:
            count = len(view["opera"]["like"])
        update_medal_counter(player_data, activity, rule, count, target, timestamp)


@cache
def _menu(activity_id):
    by_stage = {}
    for _, rule in const_json_loader[ACTIVITY_TABLE]["missionData"]:
        if rule["missionGroup"] != activity_id:
            continue
        params = rule["param"].copy()
        if rule["template"] == "CompleteStageAct":
            rank = int(params[3]) if len(params) > 3 else STAGE_STATES["PASS"]
            for stage in params[1].split("^"):
                by_stage.setdefault(stage, []).append((rule["id"], rank, None))
        elif rule["template"] == "CompleteStageCondition":
            by_stage.setdefault(params[2], []).append((rule["id"], int(params[1]), params))
    return by_stage


def _condition(params, attempt, summary):
    kind, _, _, unit, *detail = params
    if kind == "13":
        return (
            unit in attempt.get("moduleSquad", {}).values() and attempt.get("moduleAssist") != unit
            and deployment_count(battle_stats(summary), unit) >= int(detail[0])
        )
    name, threshold = detail
    if kind == "8":
        return condition_stats(summary)[unit, name] >= int(threshold)
    if kind == "9":
        # An absent report is not evidence of zero casts.
        counters = battle_stats(summary).get("extraBattleInfo")
        return isinstance(counters, dict) and counters.get(f"SIMPLE,{unit},{name}", 0) <= int(threshold)


def _battle_counted(player_data, attempt, summary, response, first_complete):
    activity_id = side_story_battle_activity(attempt)
    if activity_id not in ACTIVITY_IDS or attempt["practice"]:
        return
    menu = _progress(player_data, activity_id).setdefault("menu", {})
    for mission, rank, condition in _menu(activity_id).get(attempt["stageId"], ()):
        if attempt["completeState"] < rank:
            continue
        if condition is None:
            menu[mission] = menu.get(mission, 0) + attempt.get("settledBattleTimes", 1)
        elif _condition(condition, attempt, summary):
            menu[mission] = 1


def _mission_progress(player_data, rule, activity_id, stages):
    if rule["template"] in ("CompleteStageAct", "CompleteStageCondition"):
        target = int(rule["param"][2]) if rule["template"] == "CompleteStageAct" else 1
        return target, _progress(player_data, activity_id).get("menu", {}).get(rule["id"], 0)


ENTRY = SideStoryPlay(
    id=ACTIVITY_TYPE, keys=ACTIVITY_IDS, refresh=refresh, battle_counted=_battle_counted,
    missions=MissionPlay(progress=_mission_progress, counts_stage_clears=True), medal_templates=MEDALS,
)
