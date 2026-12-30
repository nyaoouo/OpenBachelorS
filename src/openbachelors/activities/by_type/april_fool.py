"""The April Fool collection and U-Official's training, photos and broadcasts."""

from uuid import uuid4

from fastapi import APIRouter, Request

from ...char_build.equipment import battle_stats
from ...char_build.favor import add_opening_trust
from ...const.filepath import ACTIVITY_TABLE, ITEM_TABLE, TMPL_JSON
from ...content.requests import json_payload, refused
from ...mail.system_mail import append_opening_notice_mail
from ...push_message import message, push
from ...quest.stage import COMPLETE, FAILED, PASSED
from ...registry import Registry
from ...retro.rewards import grant_retro_reward
from ...side_story.records import RECORDS
from ...util import run_random
from ...util.battle_log_logger import log_battle_log_if_necessary
from ...util.const_json_loader import const_json_loader
from ...util.faketime import faketime
from ...util.helper import decode_battle_log, get_char_num_id
from ...util.player_data import player_data_decorator
from .. import act3fun, act4fun, act5fun, act6fun, act7fun, april_battle
from ..base import Activity, in_window, table_rows
from ..common import saved_state, support_probe


ACTIVITY_TYPE = "APRIL_FOOL"
EVENT = "act4fun"
COLLECTION = RECORDS.get(EVENT).restoration.entry_activity_id
RUN = "opening_act4fun"
ZERO = "00000000-0000-0000-0000-000000000000"
router = APIRouter(prefix="/aprilFool")
EDITIONS = Registry("april-battles", lambda: (act3fun.ENTRY, act5fun.ENTRY, act6fun.ENTRY, act7fun.ENTRY))


def _config():
    return const_json_loader[ACTIVITY_TABLE]["actFunData"]["act4FunData"]


@support_probe
def supported(activity_id):
    return activity_id == EVENT and _config()["constant"]["studyStageId"] in _stages()


def _stages():
    return tuple(key for key, _ in _config()["stageExtraDatas"])


def _official(timestamp):
    return next((
        key for key, row in table_rows()
        if row["type"] == ACTIVITY_TYPE and row["startTime"] <= timestamp <= row["rewardEndTime"]
    ), None)


def collection_open(timestamp):
    """Defer to normal stage access during an official edition."""
    if _official(timestamp):
        return None
    return in_window(table_rows()[EVENT], timestamp)


def _initial_state():
    targets = const_json_loader[act4fun.RULES]["missionTargets"]
    return {
        "stages": {key: {"state": 0, "liveTimes": 0} for key in _stages()},
        "liveEndings": {}, "cameraLv": 1, "fans": 0, "posts": 0,
        "missions": {
            key: {"value": 0, "target": targets[key], "finished": False, "hasRecv": False}
            for key, _ in _config()["missionDatas"]
        },
    }


def _close(player_data, timestamp):
    run = player_data.extra_save.save_obj.get(RUN)
    if run is not None:
        run.pop("attempt", None)
        for save in run.get("editions", {}).values():
            save.pop("attempt", None)
        pages = player_data["activity"][ACTIVITY_TYPE]
        if COLLECTION in pages and pages[COLLECTION]["isOpen"] and _official(timestamp) != COLLECTION:
            pages[COLLECTION]["isOpen"] = False


def refresh(player_data, activity_id, timestamp):
    if not collection_open(timestamp):
        _close(player_data, timestamp)
        return
    extra = player_data.extra_save.save_obj
    if RUN not in extra:
        # Old opening saves inherit the fully completed template.
        april = player_data["aprilFool"]
        if EVENT not in april or april[EVENT].copy() == const_json_loader[TMPL_JSON]["aprilFool"][EVENT].copy():
            april[EVENT] = _initial_state()
            # Overlay assignment merges dictionaries, including the template's seven endings.
            endings = april[EVENT]["liveEndings"]
            for key in endings.copy():
                del endings[key]
        extra[RUN] = {}
    run = extra[RUN]
    if "gifted" not in run:
        # The 2020 edition was a web page whose code gave its operator, once for good.
        gift = const_json_loader[act4fun.RULES]["gift2020"]
        append_opening_notice_mail(
            player_data, gift["subject"], gift["content"], timestamp, gift["attachments"].copy(), gift["sender"],
        )
        run["gifted"] = True
    for edition in EDITIONS:
        april_battle.refresh_edition(player_data, extra[RUN], edition)
    # The client uses the first open collection entry, ignoring dates.
    entry = saved_state(player_data, ACTIVITY_TYPE, COLLECTION)
    for key, page in player_data["activity"][ACTIVITY_TYPE]:
        if key != COLLECTION and "isOpen" in page and page["isOpen"]:
            page["isOpen"] = False
    if "isOpen" not in entry or not entry["isOpen"]:
        entry["isOpen"] = True


def _run(player_data):
    if not player_data.is_opening or RUN not in player_data.extra_save.save_obj:
        return None
    if not collection_open(int(faketime())):
        raise refused("活动未开放")
    return player_data.extra_save.save_obj[RUN]


@router.post("/act4fun/battleStart")
@player_data_decorator
async def aprilFool_act4fun_battleStart(player_data, request: Request):
    payload = await json_payload(request)
    run = _run(player_data)
    if run is None:
        return {"result": 0, "battleId": ZERO}
    stage = payload.get("stageId")
    training = _config()["constant"]["studyStageId"]
    stages = player_data["aprilFool"][EVENT]["stages"]
    if stage not in stages or (stage != training and stages[training]["state"] < PASSED):
        raise refused("关卡尚未解锁")
    previous = run.get("attempt")
    if previous and previous["stageId"] == stage and "response" not in previous:
        return {"result": 0, "battleId": previous["battleId"]}
    battle_id = str(uuid4())
    run["attempt"] = {"battleId": battle_id, "stageId": stage}
    return {"result": 0, "battleId": battle_id}


@router.post("/act4fun/battleFinish")
@player_data_decorator
async def aprilFool_act4fun_battleFinish(player_data, request: Request):
    payload = await json_payload(request)
    run = _run(player_data)
    if run is None:
        log_battle_log_if_necessary(player_data, payload["data"])
        materials = [
            {"instId": index, "materialId": key, "materialType": 1}
            for index, (key, _) in enumerate(_config()["spMatDict"])
        ]
        return {"materials": materials, "liveId": ZERO}
    try:
        summary = decode_battle_log(player_data, payload["data"])
    except ValueError:
        raise refused("无效的战斗结果") from None
    attempt = run.get("attempt")
    if not attempt or (summary.get("battleId") or payload.get("battleId")) != attempt["battleId"]:
        raise refused("本次取材已结束")
    if "response" in attempt:
        return attempt["response"].copy()
    stage = attempt["stageId"]
    result = summary.get("completeState")
    if result not in (FAILED, PASSED, COMPLETE):
        raise refused("无效的战斗结果")
    record = player_data["aprilFool"][EVENT]["stages"][stage]
    training = stage == _config()["constant"]["studyStageId"]
    unlocked = training and record["state"] < PASSED <= result
    record["state"] = max(record["state"], result)
    materials = []
    if not training and result >= PASSED:
        if "battleData" not in summary and "battleData" in payload:
            summary["battleData"] = payload["battleData"]
        run_random.bind_mode(player_data, EVENT, "materials")
        materials = act4fun.make_materials(stage, battle_stats(summary).get("extraBattleInfo") or {})
    attempt["response"] = {"materials": materials, "liveId": str(uuid4())}
    response = attempt["response"].copy()
    if unlocked:
        push(response, message("act4funPassTrainingStage", {}))
    return response


def _record(state, stage, ending):
    data = _config()
    counts = state["liveEndings"]
    counts[ending] = (counts[ending] if ending in counts else 0) + 1
    state["cameraLv"] = min(state["cameraLv"] + 1, len(data["tokenLevelInfos"]))
    state["stages"][stage]["liveTimes"] += 1
    times = [row["liveTimes"] for _, row in state["stages"]]
    for key, mission in state["missions"]:
        value = sum(n > 0 for n in times) if key == data["constant"]["mainPageDiamondMissionId"] else sum(times)
        mission["value"] = min(mission["target"], value)
        mission["finished"] = value >= mission["target"]


@router.post("/act4fun/liveSettle")
@player_data_decorator
async def aprilFool_act4fun_liveSettle(player_data, request: Request):
    payload = await json_payload(request)
    run = _run(player_data)
    if run is None:
        return {"ending": "goodending_1"}
    attempt = run.get("attempt")
    if not attempt or "response" not in attempt or payload.get("liveId") != attempt["response"]["liveId"]:
        raise refused("直播已失效")
    if "ending" in attempt:
        return {"ending": attempt["ending"]}
    ending = act4fun.resolve_ending(attempt["response"]["materials"], payload["process"])
    if ending is None:
        raise refused("直播未完成")
    state = player_data["aprilFool"][EVENT]
    level = state["cameraLv"]
    _record(state, attempt["stageId"], ending)
    attempt["ending"] = ending
    response = {"ending": ending}
    if state["cameraLv"] > level:
        push(response, message("act4funCameraLvUpdate", {}))
    if _config()["endingDict"][ending]["isGoodEnding"] and state["liveEndings"][ending] == 1:
        push(response, message("act4funGoodEndingForTheFirstTime", {}))
    return response


@router.post("/act4fun/recvMission")
@player_data_decorator
async def aprilFool_act4fun_recvMission(player_data, request: Request):
    if _run(player_data) is None:
        raise refused("活动未开放")
    missions = player_data["aprilFool"][EVENT]["missions"]
    key = act4fun.claimable(missions.copy())
    items = []
    if key:
        timestamp = int(faketime())
        rewards = _config()["missionDatas"][key]["rewards"]
        for _, item in rewards:
            if item["type"] == "FAVOR_ADD_ITEM":
                voucher = next(row["id"] for _, row in rewards if row["type"] == "ACTIVITY_POTENTIAL")
                operator = const_json_loader[ITEM_TABLE]["activityPotentialCharacters"][voucher]["charId"]
                add_opening_trust(player_data["troop"], str(get_char_num_id(operator)), item["count"])
                items.append(item.copy())
            else:
                grant_retro_reward(player_data, item, items, timestamp)
        missions[key]["hasRecv"] = True
    return {"items": items}


for edition in EDITIONS:
    april_battle.register(router, edition, _run, ZERO)

ENTRY = Activity(id=ACTIVITY_TYPE, supported=supported, refresh=refresh, close=_close, router=router)
