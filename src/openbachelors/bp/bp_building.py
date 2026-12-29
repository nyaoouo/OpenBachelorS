from fastapi import APIRouter
from fastapi import Depends
from fastapi import HTTPException
from fastapi import Request
from fastapi.responses import FileResponse

from ..const.json_const import true, false, null
from ..const.filepath import CONFIG_JSON, VERSION_JSON
from ..content.requests import require_opening_mode
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..building.assistant_report import assistant_reports, observe_assistants
from ..building.clock import sync_opening_base_clock
from ..building.diy import change_opening_room_decor, sync_opening_base_decor
from ..building.visit import (
    confirm_opening_message_board,
    get_opening_message_board,
    party_visitor_count,
    recent_opening_visitors,
    sync_opening_credit_day,
)
from ..building.diy_presets import find_diy_thumbnail, store_diy_thumbnail
from ..building.dormitory import settle_new_seats, sync_dormitories
from ..building.intimacy import (
    claim_opening_trust,
    sync_opening_trust,
    validate_opening_assistant,
    validate_opening_private_owner,
)
from ..building.hire import sync_opening_hire
from ..mission.missions import record_opening_mission_progress, refresh_opening_missions
from ..push_message import message, push
from ..building.rooms import (
    accelerate_opening_manufacture,
    build_opening_room,
    building_error,
    buy_opening_labor,
    change_opening_manufacture,
    clean_opening_room,
    edit_dorm_locks,
    get_room_preset_queues,
    normalize_building_preset_queue,
    building_available,
    plan_dorm_rest,
    plan_workforce_rotation,
    settle_opening_manufacture,
    sync_opening_building,
    sync_opening_factories,
    sync_opening_power,
    validate_building_preset_use,
    validate_building_room_staff,
)
from ..util.player_data import player_data_decorator
from ..building.facilities import (
    finish_opening_room_upgrade,
    finish_opening_specialization,
    prepare_opening_training,
    start_opening_room_upgrade,
    start_opening_specialization,
    sync_training_speed,
    synthesize_opening_workshop,
    training_seats_locked,
)
from ..building.clue import get_opening_clue_box
from ..building.meeting import (
    claim_opening_clues_from_inbox,
    claim_opening_daily_clue,
    claim_opening_info_share,
    discard_opening_own_clue,
    equip_opening_clues,
    remove_opening_board_clue,
    send_opening_clue,
    send_opening_clues_auto,
    start_opening_info_share,
    sync_opening_meeting,
)
from ..building.recycle import boost_recycle_room, settle_recycle_rooms, sync_recycle_rooms
from ..building.degrade_room import degrade_opening_room
from ..building.trading import (
    accelerate_trading_order,
    change_trading_strategy,
    deliver_trading_orders,
    finish_trading_order,
    sync_trading_rooms,
)
from ..building.workforce import MAX_MORALE, in_dormitory, sync_workforce
from ..social.friends import (
    social_context,
    sort_friends,
    refresh_opening_social_status,
    send_opening_friend_visit_emoji,
    view_opening_friend_message_board,
    visit_opening_friend_base,
)
from ..building.workshop import decompose_opening_furniture, sync_opening_workshop

router = APIRouter()


opening_router = APIRouter(dependencies=[Depends(require_opening_mode)])


def refresh_skill_rooms(player_data, timestamp):
    if not player_data.is_opening or not building_available(player_data):
        return
    # Factories first: trading skills read the stations' stored running and formula.
    sync_opening_factories(player_data, timestamp)
    sync_opening_hire(player_data, timestamp)
    sync_opening_meeting(player_data, timestamp)
    sync_trading_rooms(player_data, timestamp)
    sync_recycle_rooms(player_data, timestamp)
    sync_training_speed(player_data, timestamp)
    sync_dormitories(player_data, timestamp)
    sync_opening_power(player_data, timestamp)
    sync_opening_workshop(player_data, timestamp)


def run_workforce_building_action(player_data, action, *args, **kwargs):
    timestamp = int(faketime())
    sync_opening_credit_day(player_data, timestamp)
    sync_opening_base_clock(player_data, timestamp)
    response = action(player_data, *args, timestamp, **kwargs)
    refresh_skill_rooms(player_data, timestamp)
    sync_workforce(player_data, timestamp)
    return response


@router.post("/building/sync")
@player_data_decorator
async def building_sync(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        timestamp = int(faketime())
        response = sync_opening_building(player_data, timestamp)
        if not response.get("result"):
            if sync_opening_base_decor(player_data):
                sync_workforce(player_data, timestamp)
            sync_opening_trust(player_data, timestamp)
            refresh_opening_social_status(player_data)
        return response
    return {}


@opening_router.post("/building/cleanRoomSlot")
@player_data_decorator
async def building_cleanRoomSlot(player_data, request: Request):
    request_json = await request.json()
    return run_workforce_building_action(player_data, clean_opening_room, request_json["roomSlotId"])


@opening_router.post("/building/buildRoom")
@player_data_decorator
async def building_buildRoom(player_data, request: Request):
    request_json = await request.json()
    return run_workforce_building_action(
        player_data, build_opening_room, request_json["roomSlotId"], request_json["roomId"]
    )


@opening_router.post("/building/changeManufactureSolution")
@opening_router.post("/building/changeManufact")
@player_data_decorator
async def building_changeManufactureSolution(player_data, request: Request):
    request_json = await request.json()
    return run_workforce_building_action(
        player_data,
        change_opening_manufacture,
        request_json["roomSlotId"],
        request_json["targetFormulaId"],
        request_json.get("solutionCount", 0),
    )


@opening_router.post("/building/settleManufacture")
@opening_router.post("/building/settleManufact")
@player_data_decorator
async def building_settleManufacture(player_data, request: Request):
    request_json = await request.json()
    return run_workforce_building_action(
        player_data, settle_opening_manufacture, request_json.get("roomSlotIdList"),
        supplement=request_json.get("supplement", 0),
    )


@opening_router.post("/building/settleRecycleRoom")
@player_data_decorator
async def building_settleRecycleRoom(player_data, request: Request):
    payload = await request.json()
    return run_workforce_building_action(
        player_data, settle_recycle_rooms, payload["roomSlotIdList"]
    )


@opening_router.post("/building/boostRecycleRoom")
@player_data_decorator
async def building_boostRecycleRoom(player_data, request: Request):
    payload = await request.json()
    return run_workforce_building_action(
        player_data, boost_recycle_room, payload["roomSlotId"], payload["costItemList"]
    )


@opening_router.post("/building/accelerateSolution")
@player_data_decorator
async def building_accelerateSolution(player_data, request: Request):
    payload = await request.json()
    return run_workforce_building_action(
        player_data, accelerate_opening_manufacture, payload["slotId"], payload["cost"]
    )


@opening_router.post("/building/buyLabor")
@player_data_decorator
async def building_buyLabor(player_data, request: Request):
    payload = await request.json()
    return run_workforce_building_action(player_data, buy_opening_labor, payload["costAp"])


@opening_router.post("/building/changeStrategy")
@player_data_decorator
async def building_changeStrategy(player_data, request: Request):
    payload = await request.json()
    return run_workforce_building_action(
        player_data, change_trading_strategy, payload["slotId"], payload["strategy"]
    )


@opening_router.post("/building/deliveryOrder")
@player_data_decorator
async def building_deliveryOrder(player_data, request: Request):
    payload = await request.json()
    return run_workforce_building_action(
        player_data, finish_trading_order, payload["slotId"], payload["orderId"], deliver=True
    )


@opening_router.post("/building/deleteOrder")
@player_data_decorator
async def building_deleteOrder(player_data, request: Request):
    payload = await request.json()
    return run_workforce_building_action(
        player_data, finish_trading_order, payload["slotId"], payload["orderId"], deliver=False
    )


@opening_router.post("/building/deliveryBatchOrder")
@player_data_decorator
async def building_deliveryBatchOrder(player_data, request: Request):
    payload = await request.json()
    return run_workforce_building_action(player_data, deliver_trading_orders, payload["slotList"])


@opening_router.post("/building/accelerateOrder")
@player_data_decorator
async def building_accelerateOrder(player_data, request: Request):
    payload = await request.json()
    return run_workforce_building_action(
        player_data, accelerate_trading_order, payload["slotId"], payload["orderId"], payload["cost"]
    )


@opening_router.post("/building/getFriendSortListInfo")
@player_data_decorator
async def building_getFriendSortListInfo(player_data, request: Request):
    return sort_friends(player_data, 1)


@opening_router.post("/building/visitBuilding")
@player_data_decorator
async def building_visitBuilding(player_data, request: Request):
    payload = await request.json()
    return visit_opening_friend_base(player_data, payload["friendId"])


@router.post("/building/getRecentVisitors")
@player_data_decorator
async def building_getRecentVisitors(player_data, request: Request):
    if player_data.is_opening:
        state, uid = social_context(player_data)
        return {"visitors": recent_opening_visitors(state, uid, int(faketime()))}
    return {"visitors": []}


@opening_router.post("/building/upgradeRoom")
@player_data_decorator
async def building_upgradeRoom(player_data, request: Request):
    payload = await request.json()
    return run_workforce_building_action(
        player_data, start_opening_room_upgrade, payload["roomSlotId"], payload["targetLevel"]
    )


@opening_router.post("/building/completeUpgradeRoom")
@player_data_decorator
async def building_completeUpgradeRoom(player_data, request: Request):
    payload = await request.json()
    return run_workforce_building_action(
        player_data, finish_opening_room_upgrade, payload["roomSlotId"], payload["targetLevel"]
    )


@opening_router.post("/building/degradeRoom")
@player_data_decorator
async def building_degradeRoom(player_data, request: Request):
    payload = await request.json()
    return run_workforce_building_action(
        player_data, degrade_opening_room, payload["roomSlotId"], payload["targetLevel"]
    )


@opening_router.post("/building/workshopSynthesis")
@player_data_decorator
async def building_workshopSynthesis(player_data, request: Request):
    payload = await request.json()
    sync_opening_base_clock(player_data, int(faketime()))
    slot_id = payload.get("roomSlotId")
    rooms = player_data["building"]["rooms"]
    if slot_id is None and "WORKSHOP" in rooms:
        slot_id = next((key for key, _ in rooms["WORKSHOP"]), None)
    return synthesize_opening_workshop(
        player_data, slot_id, payload["formulaId"], payload["times"]
    )


@opening_router.post("/building/workshopDecomposition")
@player_data_decorator
async def building_workshopDecomposition(player_data, request: Request):
    payload = await request.json()
    return decompose_opening_furniture(player_data, payload["furniId"], payload["times"])


@opening_router.post("/building/upgradeSpecialization")
@player_data_decorator
async def building_upgradeSpecialization(player_data, request: Request):
    payload = await request.json()
    return run_workforce_building_action(player_data, start_opening_specialization, payload["skillIndex"])


@opening_router.post("/building/completeUpgradeSpecialization")
@player_data_decorator
async def building_completeUpgradeSpecialization(player_data, request: Request):
    return run_workforce_building_action(player_data, finish_opening_specialization)


@opening_router.post("/building/getDailyClue")
@player_data_decorator
async def building_getDailyClue(player_data, request: Request):
    return run_workforce_building_action(player_data, claim_opening_daily_clue)


@opening_router.post("/building/putClueToTheBoard")
@player_data_decorator
async def building_putClueToTheBoard(player_data, request: Request):
    payload = await request.json()
    return run_workforce_building_action(player_data, equip_opening_clues, payload["clueId"])


@opening_router.post("/building/putClueToTheBoardAuto")
@player_data_decorator
async def building_putClueToTheBoardAuto(player_data, request: Request):
    return run_workforce_building_action(player_data, equip_opening_clues, None)


@opening_router.post("/building/takeClueFromBoard")
@player_data_decorator
async def building_takeClueFromBoard(player_data, request: Request):
    payload = await request.json()
    return run_workforce_building_action(player_data, remove_opening_board_clue, payload["type"])


@opening_router.post("/building/deleteOwnClue")
@player_data_decorator
async def building_deleteOwnClue(player_data, request: Request):
    payload = await request.json()
    return run_workforce_building_action(player_data, discard_opening_own_clue, payload["clueId"])


@opening_router.post("/building/startInfoShare")
@player_data_decorator
async def building_startInfoShare(player_data, request: Request):
    return run_workforce_building_action(player_data, start_opening_info_share)


@opening_router.post("/building/getInfoShareReward")
@player_data_decorator
async def building_getInfoShareReward(player_data, request: Request):
    return run_workforce_building_action(player_data, claim_opening_info_share)


@router.post("/building/getInfoShareVisitorsNum")
@player_data_decorator
async def building_getInfoShareVisitorsNum(player_data, request: Request):
    if player_data.is_opening:
        state, uid = social_context(player_data)
        return party_visitor_count(player_data, state, uid, int(faketime()))
    return {"num": 0}


@router.post("/building/getClueFriendList")
@player_data_decorator
async def building_getClueFriendList(player_data, request: Request):
    if player_data.is_opening:
        return sort_friends(player_data, 1)
    return {"result": []}


@router.post("/building/getClueBox")
@player_data_decorator
async def building_getClueBox(player_data, request: Request):
    if player_data.is_opening:
        return get_opening_clue_box(player_data, int(faketime()))
    return {"box": []}


@opening_router.post("/building/sendClue")
@player_data_decorator
async def building_sendClue(player_data, request: Request):
    payload = await request.json()
    return run_workforce_building_action(
        player_data, send_opening_clue, payload["friendId"], payload["clueId"]
    )


@opening_router.post("/building/sendClueAuto")
@player_data_decorator
async def building_sendClueAuto(player_data, request: Request):
    return run_workforce_building_action(player_data, send_opening_clues_auto)


@opening_router.post("/building/receiveClueToStock")
@player_data_decorator
async def building_receiveClueToStock(player_data, request: Request):
    payload = await request.json()
    return run_workforce_building_action(player_data, claim_opening_clues_from_inbox, payload["clues"])


@opening_router.post("/building/deleteReceiveClue")
@player_data_decorator
async def building_deleteReceiveClue(player_data, request: Request):
    payload = await request.json()
    return run_workforce_building_action(
        player_data, claim_opening_clues_from_inbox, [payload["clueId"]], receive=False
    )


@router.post("/building/getAssistReport")
@player_data_decorator
async def building_getAssistReport(player_data, request: Request):
    if not player_data.is_opening or not building_available(player_data):
        return {"reports": []}
    timestamp = int(faketime())
    sync_opening_base_clock(player_data, timestamp)
    return {"reports": assistant_reports(player_data, timestamp)}


@router.post("/building/changeDiySolution")
@player_data_decorator
async def building_changeDiySolution(player_data, request: Request):
    request_json = await request.json()

    room_id = request_json["roomSlotId"]
    diy_solution = request_json["solution"]
    if player_data.is_opening:
        response = run_workforce_building_action(player_data, change_opening_room_decor, room_id, diy_solution)
        if not response.get("result"):
            refresh_opening_missions(player_data)
        return response

    room_type = player_data["building"]["roomSlots"][room_id]["roomId"]

    player_data["building"]["rooms"][room_type][room_id]["diySolution"] = diy_solution

    response = {}
    return response


@router.post("/building/setBuildingAssist")
@player_data_decorator
async def building_setBuildingAssist(player_data, request: Request):
    request_json = await request.json()

    char_num_id = request_json["charInstId"]
    assist_idx = request_json["type"]
    if player_data.is_opening:
        error = validate_opening_assistant(player_data, assist_idx, char_num_id)
        if error:
            return error
        timestamp = int(faketime())
        sync_opening_trust(player_data, timestamp)

    assist_lst = player_data["building"]["assist"].copy()
    if char_num_id != -1:
        for i in range(len(assist_lst)):
            if assist_lst[i] == char_num_id:
                assist_lst[i] = -1
    assist_lst[assist_idx] = char_num_id
    player_data["building"]["assist"] = assist_lst
    if player_data.is_opening:
        observe_assistants(player_data, timestamp)

    response = {}
    return response


@router.post("/building/assignChar")
@player_data_decorator
async def building_assignChar(player_data, request: Request):
    request_json = await request.json()
    room_id = request_json["roomSlotId"]
    char_num_id_lst = request_json["charInstIdList"]
    if player_data.is_opening:
        error = validate_building_room_staff(player_data, room_id, char_num_id_lst)
        if error:
            return building_error(error)
    return assign_building_room_staff(player_data, room_id, char_num_id_lst)


def assign_building_room_staff(player_data, room_id, char_num_id_lst):
    response, recovering = _seat_room_staff(player_data, room_id, char_num_id_lst)
    _record_recovering(player_data, recovering)
    return response


def _record_recovering(player_data, count):
    # 〔本地近似〕 the official moment is unknown: an operator counts on taking the seat with morale to recover.
    if count:
        record_opening_mission_progress(player_data, "RecoverCharBaseAp", count)


def _seat_room_staff(player_data, room_id, char_num_id_lst, *, timestamp=None):
    """The response, and how many operators from outside the dormitories now rest in this one."""
    recovering = 0
    resting = ()
    if player_data.is_opening:
        if training_seats_locked(player_data, room_id, char_num_id_lst):
            return building_error("Complete the current training first"), 0
        if timestamp is None:
            timestamp = int(faketime())
            sync_opening_base_clock(player_data, timestamp)
        sync_opening_trust(player_data, timestamp)
        building = player_data["building"]
        if building["roomSlots"][room_id]["roomId"] == "DORMITORY":
            # Who already rests in a dormitory keeps that seating, also on another bed or in another dormitory.
            resting = tuple(
                str(inst_id) for inst_id in char_num_id_lst
                if inst_id != -1 and not in_dormitory(building, building["chars"][str(inst_id)])
            )

    old_char_num_id_lst = player_data["building"]["roomSlots"][room_id][
        "charInstIds"
    ].copy()

    for char_num_id in old_char_num_id_lst:
        if char_num_id == -1:
            continue
        player_data["building"]["chars"][str(char_num_id)]["roomSlotId"] = ""
        player_data["building"]["chars"][str(char_num_id)]["index"] = -1

    for char_idx, char_num_id in enumerate(char_num_id_lst):
        if char_num_id == -1:
            continue
        src_room_id = player_data["building"]["chars"][str(char_num_id)]["roomSlotId"]
        if src_room_id:
            src_char_idx = player_data["building"]["chars"][str(char_num_id)]["index"]

            src_char_num_id_lst = player_data["building"]["roomSlots"][src_room_id][
                "charInstIds"
            ].copy()
            src_char_num_id_lst[src_char_idx] = -1
            player_data["building"]["roomSlots"][src_room_id]["charInstIds"] = (
                src_char_num_id_lst
            )
            if (
                player_data.is_opening
                and player_data["building"]["roomSlots"][src_room_id]["roomId"] == "TRAINING"
            ):
                prepare_opening_training(player_data, src_room_id, src_char_num_id_lst)
        player_data["building"]["chars"][str(char_num_id)]["roomSlotId"] = room_id
        player_data["building"]["chars"][str(char_num_id)]["index"] = char_idx

    player_data["building"]["roomSlots"][room_id]["charInstIds"] = char_num_id_lst
    if player_data.is_opening:
        if player_data["building"]["roomSlots"][room_id]["roomId"] == "TRAINING":
            prepare_opening_training(player_data, room_id, char_num_id_lst)
        newcomers = tuple(
            str(inst_id) for inst_id in char_num_id_lst if inst_id != -1 and inst_id not in old_char_num_id_lst
        )
        settle_new_seats(player_data, room_id, newcomers, timestamp)
        refresh_skill_rooms(player_data, timestamp)
        sync_workforce(player_data, timestamp)
        recovering = sum(player_data["building"]["chars"][inst_id]["ap"] < MAX_MORALE for inst_id in resting)

    return {}, recovering


@router.post("/building/addPresetQueue")
@player_data_decorator
async def building_addPresetQueue(player_data, request: Request):
    payload = await request.json()
    slot_id = payload["slotId"]
    room, queues, limit = get_room_preset_queues(player_data, slot_id)
    if room is None:
        return building_error(
            "Room does not support preset queues", "building_preset_room_unavailable"
        )
    if len(queues) >= limit:
        return building_error("Preset queue limit reached", "building_preset_limit")
    slot = player_data["building"]["roomSlots"][slot_id]
    staffing = normalize_building_preset_queue(slot, slot["charInstIds"].copy())
    if staffing is None:
        return building_error("Too many positions for this room", "building_preset_staff_invalid")
    workers = set(staffing) - {-1}
    saved_workers = {char_id for queue in queues for char_id in queue}
    blank = [-1] * len(staffing)
    queues.append(staffing if workers and workers.isdisjoint(saved_workers) else blank)
    room["presetQueue"] = queues
    return {}


@router.post("/building/editPresetQueue")
@player_data_decorator
async def building_editPresetQueue(player_data, request: Request):
    payload = await request.json()
    slot_id, index, queue = payload["slotId"], payload["index"], payload["queue"]
    room, queues, _ = get_room_preset_queues(player_data, slot_id)
    if room is None or not 0 <= index < len(queues):
        return building_error("Preset queue is unavailable", "building_preset_unavailable")
    slot = player_data["building"]["roomSlots"][slot_id]
    queue = normalize_building_preset_queue(slot, queue)
    if queue is None:
        return building_error("Too many positions for this room", "building_preset_staff_invalid")
    error = validate_building_room_staff(player_data, slot_id, queue)
    if error:
        return building_error(error, "building_preset_staff_invalid")
    queues[index] = queue
    room["presetQueue"] = queues
    return {}


@router.post("/building/deletePresetQueue")
@player_data_decorator
async def building_deletePresetQueue(player_data, request: Request):
    payload = await request.json()
    index = payload["index"]
    room, queues, _ = get_room_preset_queues(player_data, payload["slotId"])
    if room is None or not 0 <= index < len(queues):
        return building_error("Preset queue is unavailable", "building_preset_unavailable")
    del queues[index]
    room["presetQueue"] = queues
    return {}


@router.post("/building/useOnePresetQueue")
@player_data_decorator
async def building_useOnePresetQueue(player_data, request: Request):
    payload = await request.json()
    slot_id, index = payload["slotId"], payload["index"]
    room, queues, _ = get_room_preset_queues(player_data, slot_id)
    if room is None or not 0 <= index < len(queues):
        return building_error("Preset queue is unavailable", "building_preset_unavailable")
    slot = player_data["building"]["roomSlots"][slot_id]
    queue = normalize_building_preset_queue(slot, queues[index])
    if queue is None:
        return building_error("Too many positions for this room", "building_preset_staff_invalid")
    if all(char_id == -1 for char_id in queue):
        return building_error("Preset queue is empty", "building_preset_empty")
    error = validate_building_room_staff(player_data, slot_id, queue)
    if error:
        return building_error(error, "building_preset_staff_invalid")
    error = validate_building_preset_use(player_data, slot_id, queue)
    if error:
        return building_error(error, "building_preset_staff_unavailable")
    return assign_building_room_staff(player_data, slot_id, queue)


def apply_workforce_assignments(player_data, planner):
    if not building_available(player_data):
        return building_error("The base is locked", "building_locked")
    timestamp = int(faketime())
    sync_opening_base_clock(player_data, timestamp)
    recovering, response = 0, {}
    assignments = planner(player_data)
    for slot_id, staffing in assignments.items():
        response, rested = _seat_room_staff(player_data, slot_id, staffing, timestamp=timestamp)
        recovering += rested
        if response.get("result"):
            break
    _record_recovering(player_data, recovering)
    if assignments and not response.get("result"):
        if planner is plan_dorm_rest:
            push(response, message("buildingBatchRestChar", {"num": recovering}))
        else:
            push(response, message("buildingBatchChangeWorkChar", {"num": len(assignments)}))
    return response


@opening_router.post("/building/batchChangeWorkChar")
@player_data_decorator
async def building_batchChangeWorkChar(player_data, request: Request):
    return apply_workforce_assignments(player_data, plan_workforce_rotation)


@opening_router.post("/building/batchRestChar")
@player_data_decorator
async def building_batchRestChar(player_data, request: Request):
    return apply_workforce_assignments(player_data, plan_dorm_rest)


@opening_router.post("/building/editLockQueue")
@player_data_decorator
async def building_editLockQueue(player_data, request: Request):
    if not building_available(player_data):
        return building_error("The base is locked", "building_locked")
    payload = await request.json()
    return edit_dorm_locks(player_data, payload["lockPos"])


@router.post("/building/getMessageBoardContent")
@player_data_decorator
async def building_getMessageBoardContent(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        state, uid = social_context(player_data)
        return get_opening_message_board(player_data, state, uid, int(faketime()))

    response = {
        "thisWeekVisitors": [],
        "lastWeekVisitors": [],
        "todayVisit": 0,
        "weeklyVisit": 0,
        "lastWeekVisit": 0,
        "lastWeekSpReward": 0,
        "lastShowTs": 1700000000,
    }
    return response


@opening_router.post("/building/confirmMessageBoardReward")
@player_data_decorator
async def building_confirmMessageBoardReward(player_data, request: Request):
    state, uid = social_context(player_data)
    return confirm_opening_message_board(player_data, state, uid, int(faketime()))


@opening_router.post("/building/getOthersMessageBoardContent")
@player_data_decorator
async def building_getOthersMessageBoardContent(player_data, request: Request):
    payload = await request.json()
    return view_opening_friend_message_board(player_data, payload["uid"])


@opening_router.post("/building/sendEmoji")
@player_data_decorator
async def building_sendEmoji(player_data, request: Request):
    payload = await request.json()
    return send_opening_friend_visit_emoji(player_data, payload["friendId"], payload["emoji"])


@router.post("/building/changeBGM")
@player_data_decorator
async def building_changeBGM(player_data, request: Request):
    request_json = await request.json()

    music_id = request_json["musicId"]

    player_data["building"]["music"]["selected"] = music_id

    response = {}
    return response


@router.post("/building/setPrivateDormOwner")
@player_data_decorator
async def building_setPrivateDormOwner(player_data, request: Request):
    request_json = await request.json()

    room_id = request_json["slotId"]
    char_num_id = request_json["charInsId"]
    if player_data.is_opening:
        error = validate_opening_private_owner(player_data, room_id, char_num_id)
        if error:
            return error
        sync_opening_trust(player_data, int(faketime()))

    player_data["building"]["rooms"]["PRIVATE"][room_id]["owners"] = [char_num_id]

    response = {}
    return response


@opening_router.post("/building/gainIntimacy")
@player_data_decorator
async def building_gainIntimacy(player_data, request: Request):
    payload = await request.json()
    return claim_opening_trust(player_data, int(faketime()), payload["charInstId"], "normal")


@opening_router.post("/building/gainAssistIntimacy")
@player_data_decorator
async def building_gainAssistIntimacy(player_data, request: Request):
    payload = await request.json()
    return claim_opening_trust(player_data, int(faketime()), payload["charInstId"], "assist")


@opening_router.post("/building/confirmPrivateDormIntimacy")
@player_data_decorator
async def building_confirmPrivateDormIntimacy(player_data, request: Request):
    payload = await request.json()
    return claim_opening_trust(player_data, int(faketime()), payload["charInstId"], "private")


@opening_router.post("/building/gainAllIntimacy")
@player_data_decorator
async def building_gainAllIntimacy(player_data, request: Request):
    return claim_opening_trust(player_data, int(faketime()))


@router.post("/building/saveDiyPresetSolution")
@player_data_decorator
async def building_saveDiyPresetSolution(player_data, request: Request):
    request_json = await request.json()

    solution_id = request_json["solutionId"]
    try:
        thumbnail_name = store_diy_thumbnail(request_json.get("thumbnail"))
    except ValueError:
        return building_error("Invalid preset thumbnail", "building_diy_thumbnail_invalid")
    thumbnail = (
        str(request.url_for("building_preset_thumbnail", name=thumbnail_name))
        if thumbnail_name is not None else ""
    )

    player_data["building"]["diyPresetSolutions"][str(solution_id)] = {
        "name": request_json["name"],
        "solution": request_json["solution"],
        "roomType": request_json["roomType"],
        "thumbnail": thumbnail,
    }

    response = {}
    return response


@router.post("/building/getThumbnailUrl")
@player_data_decorator
async def building_getThumbnailUrl(player_data, request: Request):
    request_json = await request.json()

    presets = player_data["building"]["diyPresetSolutions"]
    urls = []
    for preset_id in request_json.get("solutionId") or ():
        key = str(preset_id)
        value = presets[key]["thumbnail"] if key in presets and "thumbnail" in presets[key] else None
        thumbnail = find_diy_thumbnail(value)
        url = str(request.url_for("building_preset_thumbnail", name=thumbnail.name)) if thumbnail else ""
        urls.append(url)
    return {"url": urls}


@router.get("/building/presetThumbnail/{name}", name="building_preset_thumbnail")
async def building_preset_thumbnail(name: str):
    thumbnail = find_diy_thumbnail(name)
    if thumbnail is None:
        raise HTTPException(status_code=404)
    return FileResponse(thumbnail, media_type="image/jpeg")


@router.post("/building/changePresetName")
@player_data_decorator
async def building_changePresetName(player_data, request: Request):
    request_json = await request.json()

    solution_id = request_json["solutionId"]

    presets = player_data["building"]["diyPresetSolutions"]
    if str(solution_id) in presets:
        presets[str(solution_id)]["name"] = request_json["name"]

    response = {}
    return response


router.include_router(opening_router)
