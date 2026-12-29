"""dungeon.hideStages 隐藏关: the missions that unlock a hidden stage."""
import re

from fastapi import APIRouter, Depends, HTTPException, Request

from ..const.filepath import ACTIVITY_TABLE, ENEMY_HANDBOOK_TABLE, RETRO_TABLE, STAGE_TABLE
from ..content.base import Content
from ..content.requests import require_opening_mode
from ..util.player_data import player_data_decorator
from ..util.const_json_loader import const_json_loader
from ..char_build.equipment import battle_stats
from ..push_message import message, push
from ..quest.stage import COMPLETE, FAILED, has_cleared_opening_stage, unlock_opening_stages
from ..resource.stock_base import log_off, log_unsupported


CONTENT_KEY = "opening_content"
FEATURE_KEY = "hidden_stages"
# DV-7 power armours per its level data: 4 R-11 and 2 R-31.
ALL_ARMOURS = {"act19side_07": {"enemy_1256_lyacpa": 4, "enemy_1255_lybgpa": 2}}

_STAR_PART = r"(\d+)星通关([^，]+)"
_AT_LEAST = re.compile(_STAR_PART + r"，且(?:至少击败(\d+)个|击败至少(\d+|一)个)(.+)")
_NOT_DEFEATED = re.compile(_STAR_PART + r"，且不击败(.+)")
_ALL_ARMOURS = re.compile(_STAR_PART + r"，且击败场上所有动力装甲")
_STAR_ONLY = re.compile(_STAR_PART + r"(?:，.*)?")


def _hidden_rows() -> list[dict]:
    return const_json_loader[ACTIVITY_TABLE]["hiddenStageData"].copy()


def _fresh_mission() -> dict:
    return {"target": 1, "value": 0}


def _is_int(value) -> bool:
    return type(value) is int


def _valid_missions(entry: dict, row: dict) -> bool:
    # The client shows one clue per entry, in table order, and the rest as locked.
    missions = entry.get("missions")
    return (
        isinstance(missions, list)
        and len(missions) <= len(row["missions"])
        and all(isinstance(m, dict) and _is_int(m.get("value")) and _is_int(m.get("target")) for m in missions)
    )


def _all_done(entry: dict, row: dict) -> bool:
    return (
        _valid_missions(entry, row)
        and len(entry["missions"]) == len(row["missions"])
        and all(m["value"] >= m["target"] for m in entry["missions"])
    )


def _enemy_ids(name: str) -> list[str]:
    return [enemy_id for enemy_id, enemy in const_json_loader[ENEMY_HANDBOOK_TABLE]["enemyData"] if enemy["name"] == name]


def _parse_mission(item: str, mission: dict):
    """Return {need, forbid} from the mission text, kill part if derived; None if the star part fails."""
    stage_id, text = mission["missionStageId"], mission["desc"]
    stages = const_json_loader[STAGE_TABLE]["stages"]
    star_part = _STAR_ONLY.fullmatch(text)
    if not star_part or star_part[1] != "3" or stage_id not in stages or stages[stage_id]["code"] != star_part[2]:
        log_unsupported(item, f"任务文字不是本关的三星通关条件，该任务不会达成：{text}")
        return None
    rule = {"need": {}, "forbid": ()}
    if match := _AT_LEAST.fullmatch(text):
        count, ids = match[3] or match[4], _enemy_ids(match[5])
        if len(ids) == 1:
            rule["need"] = {ids[0]: 1 if count == "一" else int(count)}
            return rule
    elif match := _NOT_DEFEATED.fullmatch(text):
        ids = _enemy_ids(match[3])
        if len(ids) == 1:
            rule["forbid"] = tuple(ids)
            return rule
    elif _ALL_ARMOURS.fullmatch(text) and stage_id in ALL_ARMOURS:
        rule["need"] = dict(ALL_ARMOURS[stage_id])
        return rule
    log_unsupported(item, f"击败条件无法识别，只检查星级部分：{text}")
    return rule


def _battle_kills(summary: dict):
    """HP_ZERO totals per enemy id; None when the finish carries no well-formed enemy row."""
    rows = battle_stats(summary).get("enemyStats")
    if not isinstance(rows, list):
        return None
    kills = {}
    well_formed = False
    for row in rows:
        key = row.get("Key") if isinstance(row, dict) else None
        if not isinstance(key, dict) or not isinstance(key.get("enemyId"), str):
            continue
        well_formed = True
        counter, value = key.get("counterType"), row.get("Value")
        if (counter == "HP_ZERO" or (_is_int(counter) and counter == 0)) and _is_int(value) and value > 0:
            kills[key["enemyId"]] = kills.get(key["enemyId"], 0) + value
    return kills if well_formed else None


def _met(rule: dict, kills) -> bool:
    if kills is None:
        return not rule["need"] and not rule["forbid"]
    return all(kills.get(enemy_id, 0) >= count for enemy_id, count in rule["need"].items()) and not any(
        kills.get(enemy_id, 0) for enemy_id in rule["forbid"]
    )


def fresh_hidden_stages_template(template: dict, timestamp: int) -> None:
    dungeon = template.get("dungeon")
    if not isinstance(dungeon, dict) or "hideStages" not in dungeon:
        log_off("hidden_stages:template", "dungeon.hideStages is absent from the template")
        return
    dungeon["hideStages"] = {row["stageId"]: {"missions": [], "unlock": 0} for row in _hidden_rows()}


def _sync_clues(player_data, row: dict) -> bool:
    """Keeps a mission entry per clue whose unlockStageId is cleared; progress already made is never dropped."""
    hide, hidden_id = player_data["dungeon"]["hideStages"], row["stageId"]
    entry = hide[hidden_id].copy() if hidden_id in hide else {"unlock": 0}
    if entry.get("unlock") != 0:
        return False
    old = entry["missions"] if _valid_missions(entry, row) else []
    shown = 0
    for index, mission in enumerate(row["missions"]):
        progressed = index < len(old) and old[index]["value"] > 0
        if progressed or has_cleared_opening_stage(player_data, mission["unlockStageId"]):
            shown = index + 1
    missions = [dict(old[index]) if index < len(old) else _fresh_mission() for index in range(shown)]
    if hidden_id not in hide:
        if not missions:
            return False
        hide[hidden_id] = {"unlock": 0}
    elif entry.get("missions") == missions:
        return False
    hide[hidden_id]["missions"] = missions
    return True


def _push_hidden_mission(response, hidden_id, index, state):
    push(response, message("hideStageMission", {"stageId": hidden_id, "missionIdx": index, "state": state}))


def record_hidden_stages_battle(player_data, attempt: dict, summary: dict, response: dict, timestamp: int) -> None:
    # A practice finish records no stage clear, so it carries no mission progress either.
    if attempt["practice"] or attempt["completeState"] == FAILED:
        return
    if "hideStages" not in player_data["dungeon"]:
        return
    for row in _hidden_rows():
        hidden_id = row["stageId"]
        if _sync_clues(player_data, row) and attempt["firstClear"]:
            for index, mission in enumerate(row["missions"]):
                if mission["unlockStageId"] == attempt["stageId"]:
                    _push_hidden_mission(response, hidden_id, index, 0)
        if attempt["completeState"] != COMPLETE:
            continue
        for index, mission in enumerate(row["missions"]):
            if mission["missionStageId"] != attempt["stageId"]:
                continue
            hide = player_data["dungeon"]["hideStages"]
            entry = hide[hidden_id].copy() if hidden_id in hide else {}
            if not _valid_missions(entry, row) or index >= len(entry["missions"]):
                continue
            missions = [dict(item) for item in entry["missions"]]
            if missions[index]["value"] >= missions[index]["target"]:
                continue
            rule = _parse_mission(f"hidden_stages:{hidden_id}/{index}", mission)
            if rule is not None and _met(rule, _battle_kills(summary)):
                missions[index]["value"] = missions[index]["target"]
                hide[hidden_id]["missions"] = missions
                _push_hidden_mission(response, hidden_id, index, 1)


def _played(stages, stage_id: str) -> bool:
    if stage_id not in stages:
        return False
    record = stages[stage_id].copy()
    return any(record.get(field) != 0 for field in ("state", "startTimes", "completeTimes"))


def repair_hidden_stages_template_state(player_data, timestamp: int) -> bool:
    if "hideStages" not in player_data["dungeon"]:
        return False
    state = player_data.extra_save.save_obj.setdefault(CONTENT_KEY, {}).setdefault(FEATURE_KEY, {})
    if "template_checked" in state:
        return False
    hide, stages = player_data["dungeon"]["hideStages"], player_data["dungeon"]["stages"]
    for row in _hidden_rows():
        hidden_id = row["stageId"]
        if hidden_id not in hide:
            continue
        entry = hide[hidden_id].copy()
        if (
            _is_int(entry.get("unlock"))
            and entry["unlock"] >= 1
            and _all_done(entry, row)
            and not _played(stages, hidden_id)
        ):
            hide[hidden_id]["missions"] = []
            hide[hidden_id]["unlock"] = 0
            if hidden_id in stages:
                del stages[hidden_id]
    state["template_checked"] = timestamp
    return True


def sync_hidden_stages(player_data, timestamp: int) -> bool:
    changed = repair_hidden_stages_template_state(player_data, timestamp)
    if "hideStages" in player_data["dungeon"]:
        for row in _hidden_rows():
            changed |= _sync_clues(player_data, row)
    return changed


def hidden_stages_stage_allowed(player_data, stage_id: str) -> bool | None:
    if all(row["stageId"] != stage_id for row in _hidden_rows()):
        return None
    if "hideStages" not in player_data["dungeon"]:
        return False
    hide = player_data["dungeon"]["hideStages"]
    if stage_id not in hide:
        return False
    entry = hide[stage_id].copy()
    unlock = entry.get("unlock")
    return _is_int(unlock) and unlock > 0


def unlock_hidden_stage(player_data, stage_id) -> bool:
    """Unlock a hidden stage whose missions are all done and add its stage record; False leaves the state untouched."""
    row = next((row for row in _hidden_rows() if row["stageId"] == stage_id), None)
    if row is None or "hideStages" not in player_data["dungeon"]:
        return False
    hide = player_data["dungeon"]["hideStages"]
    if stage_id not in hide:
        return False
    entry = hide[stage_id].copy()
    if not (_is_int(entry.get("unlock")) and entry["unlock"] == 0 and _all_done(entry, row)):
        return False
    hide[stage_id]["unlock"] = 1
    unlock_opening_stages(player_data)
    return True


def graduate_hidden_stages(player_data, retro_id: str, timestamp: int) -> None:
    """Unlocks the hidden stages of a story whose stage records the graduation completed."""
    retro = const_json_loader[RETRO_TABLE]
    for row in _hidden_rows():
        stage_id = row["stageId"]
        if (
            stage_id not in retro["stageList"]
            or retro["zoneToRetro"][retro["stageList"][stage_id]["zoneId"]] != retro_id
            or not has_cleared_opening_stage(player_data, stage_id, COMPLETE)
        ):
            continue
        hide = player_data["dungeon"]["hideStages"]
        entry = hide[stage_id].copy() if stage_id in hide else {"unlock": 0}
        if entry.get("unlock") == 0:
            hide[stage_id] = {"missions": [{"target": 1, "value": 1} for _ in row["missions"]], "unlock": 1}
        repair_hidden_stages_template_state(player_data, timestamp)


router = APIRouter(dependencies=[Depends(require_opening_mode)])


@router.post("/quest/unlockHideStage")
@player_data_decorator
async def quest_unlockHideStage(player_data, request: Request):
    try:
        payload = await request.json()
    except ValueError:
        payload = None
    stage_id = payload.get("stageId") if isinstance(payload, dict) else None
    if not unlock_hidden_stage(player_data, stage_id):
        raise HTTPException(status_code=400, detail="Hidden stage cannot be unlocked")
    return {}


ENTRY = Content(
    id="hidden_stages",
    fresh_template=fresh_hidden_stages_template,
    synced=sync_hidden_stages,
    stage_unlockable=hidden_stages_stage_allowed,
    battle_settled=record_hidden_stages_battle,
    retro_graduated=graduate_hidden_stages,
    router=router,
)
