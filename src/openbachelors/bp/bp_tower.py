import random
from copy import deepcopy
from uuid import uuid4

from fastapi import APIRouter
from fastapi import Request, Response
from fastapi.responses import JSONResponse

from ..const.json_const import true, false
from ..const.filepath import CHARACTER_TABLE, CHAR_PATCH_TABLE, CLIMB_TOWER_TABLE
from ..util.const_json_loader import const_json_loader
from ..util.opening_action_receipts import opening_action
from ..util.player_data import player_data_decorator, char_id_lst, player_data_template
from ..util.helper import (
    decode_battle_log,
    get_char_num_id,
    convert_char_obj_to_tower_char_obj,
)
from ..util.battle_log_logger import log_battle_log_if_necessary
from ..util.opening_char_forms import has_unlocked_form
from ..util.opening_modes import has_opening_tower_pass
from ..util.faketime import faketime
from ..util.opening_tower import (
    TOWER_BATTLE,
    TOWER_MATERIAL_TIERS,
    TOWER_RUN,
    TOWER_SEASON_DISPATCH,
    TOWER_SETTLEMENT,
    accept_opening_tower_layer,
    apply_opening_tower_loadout,
    award_opening_tower_tokens,
    clear_opening_tower_cards,
    finish_opening_tower_game,
    opening_tower_run,
    opening_tower_run_dispatch,
    start_opening_tower_layer,
    tower_error,
    tower_game,
)
from ..util.opening_tower_records import (
    opening_tower_cleared_layers,
    opening_tower_entry_error,
    opening_tower_god_card_available,
    record_opening_tower_card,
    refresh_opening_tower_records,
    tower_record,
)
from ..util.opening_tower_rewards import (
    claim_opening_tower_layers,
    claim_opening_tower_missions,
    record_opening_tower_dispatch_progress,
    record_opening_tower_recruit,
)
from ..util.opening_tower_seasons import opening_tower_season, refresh_opening_tower_season
from ..util.opening_tower_sweep import (
    refresh_opening_tower_sweep_flags,
    sweep_opening_tower,
)

router = APIRouter()

TOWER_RESERVE_CHAR_IDS = (
    "char_504_rguard",
    "char_505_rcast",
    "char_506_rmedic",
    "char_507_rsnipe",
    "char_514_rdfend",
)


@router.post("/tower/createGame")
@player_data_decorator
async def tower_createGame(player_data, request: Request):
    request_json = await request.json()

    if player_data.is_opening:
        return create_opening_tower_game(
            player_data, request_json.get("tower"), request_json.get("isHard"), int(faketime())
        )

    tower_id = request_json["tower"]
    is_hard = bool(request_json["isHard"])

    if tower_id.startswith("tower_tr_"):
        return Response(status_code=404)

    info = const_json_loader[CLIMB_TOWER_TABLE]["towers"][tower_id]
    level_ids = info["hardLevels" if is_hard else "levels"].copy()
    player_data["tower"]["current"] = tower_game(
        tower_id, level_ids, is_hard=is_hard, start=1700000000, state="INIT_GOD_CARD"
    )
    return {}


def create_opening_tower_game(player_data, tower_id, is_hard, timestamp):
    if not has_opening_tower_pass(player_data):
        return tower_error("Stationary Security Service is locked")
    if not isinstance(tower_id, str) or not isinstance(is_hard, int) or is_hard not in (0, 1):
        return tower_error("Tower is unavailable")
    is_hard = bool(is_hard)
    tower = player_data["tower"]
    status = tower["current"]["status"]
    if status["state"] != "NONE":
        if status["tower"] == tower_id and status["isHard"] == is_hard:
            refresh_opening_tower_season(player_data, timestamp)
            refresh_opening_tower_records(player_data)
            return {}
        return tower_error("Settle the active Tower game first")

    table = const_json_loader[CLIMB_TOWER_TABLE]["towers"]
    if tower_id not in table:
        return tower_error("Tower is unavailable")
    info = table[tower_id]
    training = info["towerType"] == "TRAINING"
    error = opening_tower_entry_error(player_data, info, is_hard, table)
    if error:
        return tower_error(error)
    levels = info["hardLevels" if is_hard else "levels"]
    if not levels:
        return tower_error("Tower difficulty is unavailable")

    level_ids = levels.copy()
    season = refresh_opening_tower_season(player_data, timestamp)
    if not training and tower_id not in season["towers"].copy():
        return tower_error("Tower is unavailable in this dispatch")
    tower["outer"]["hasTowerPass"] = 1
    record = tower_record(player_data, tower_id)
    if is_hard and not record["unlockHard"]:
        record["unlockHard"] = True
    clear_opening_tower_cards(tower["current"])
    tower["current"] = tower_game(
        tower_id, level_ids, is_hard=is_hard, start=timestamp,
        state="STANDBY" if training else "INIT_GOD_CARD",
    )
    extra = player_data.extra_save.save_obj
    extra.pop(TOWER_BATTLE, None)
    extra.pop(TOWER_RUN, None)
    run = opening_tower_run(player_data, season)
    if training:
        run["usedAssist"] = False
    return {}


@router.post("/tower/settleGame")
@player_data_decorator
async def tower_settleGame(player_data, request: Request):
    await request.json()
    if player_data.is_opening:
        timestamp = int(faketime())
        extra = player_data.extra_save.save_obj
        active = player_data["tower"]["current"]["status"]["state"] != "NONE"
        season = refresh_opening_tower_season(player_data, timestamp)
        refresh_opening_tower_records(player_data)
        result = finish_opening_tower_game(player_data, timestamp, season)
        if active and extra[TOWER_SETTLEMENT]["dispatchId"] is not None:
            receipt = extra[TOWER_SETTLEMENT]
            record_opening_tower_dispatch_progress(
                player_data, timestamp,
                dispatch_id=receipt["dispatchId"], tower_id=receipt["tower"],
                is_hard=receipt["isHard"], cleared_layers=receipt["clearedLayers"],
                counted_missions=[], source="settlement",
            )
        return result

    player_data["tower"]["current"] = tower_game()
    return {"ts": 1700000000}


@router.post("/tower/initGodCard")
@player_data_decorator
async def tower_initGodCard(player_data, request: Request):
    request_json = await request.json()

    if player_data.is_opening and not isinstance(request_json.get("godCardId"), str):
        return tower_error("Tower god card is unavailable")
    god_card_id = request_json["godCardId"]
    current = player_data["tower"]["current"]
    status = current["status"]
    if player_data.is_opening:
        if status["state"] == "INIT_BUFF" and current["godCard"]["id"] == god_card_id:
            return {}
        if status["state"] != "INIT_GOD_CARD":
            return tower_error("Tower is not ready to select a god card")
        table = const_json_loader[CLIMB_TOWER_TABLE]
        season_id = player_data.extra_save.save_obj.get(TOWER_RUN, {}).get("seasonId")
        if not season_id:
            season_id = player_data["tower"]["season"]["id"]
        if not opening_tower_god_card_available(table, status["tower"], season_id, god_card_id):
            return tower_error("Tower god card is unavailable")
        record_opening_tower_card(player_data, god_card_id)

    status["state"] = "INIT_BUFF"
    current["godCard"]["id"] = god_card_id
    return {}


@router.post("/tower/initGame")
@player_data_decorator
async def tower_initGame(player_data, request: Request):
    request_json = await request.json()

    if player_data.is_opening and ("tactical" not in request_json or "strategy" not in request_json):
        return tower_error("Tower tactics are unavailable")
    tactical = request_json["tactical"]
    strategy = request_json["strategy"]
    tower = player_data["tower"]
    status = tower["current"]["status"]
    if player_data.is_opening:
        if (
            status["state"] == "INIT_CARD"
            and status["tactical"].copy() == tactical
            and status["strategy"] == strategy
        ):
            return {}
        if status["state"] != "INIT_BUFF":
            return tower_error("Tower is not ready to select tactics")
        buffs = const_json_loader[CLIMB_TOWER_TABLE]["tacticalBuffs"]
        if not isinstance(tactical, dict) or strategy not in ("NONE", "OPTIMIZE"):
            return tower_error("Tower tactics are unavailable")
        if any(
            not isinstance(buff, str) or buff not in buffs or buffs[buff]["profession"] != profession.upper()
            for profession, buff in tactical.items() if buff not in ("", None)
        ):
            return tower_error("Tower tactics are unavailable")
        tower["outer"]["tactical"] = tactical
        tower["outer"]["strategy"] = strategy

    status["state"] = "INIT_CARD"
    status["tactical"] = tactical
    status["strategy"] = strategy
    return {}


@router.post("/tower/initCard")
@player_data_decorator
async def tower_initCard(player_data, request: Request):
    request_json = await request.json()

    if player_data.is_opening:
        return init_opening_tower_cards(player_data, request_json)

    char_num_id_lst = []

    for slot_obj in request_json["slots"]:
        char_num_id_lst.append(slot_obj["charInstId"])

    for assist_obj in request_json["assist"]:
        char_num_id_lst.append(get_char_num_id(assist_obj["charId"]))

    cards_obj = {}

    for i, char_num_id in enumerate(char_num_id_lst):
        tower_char_idx = i + 1
        tower_char_obj = player_data["troop"]["chars"][str(char_num_id)].copy()
        convert_char_obj_to_tower_char_obj(tower_char_obj, tower_char_idx)
        cards_obj[str(tower_char_idx)] = tower_char_obj

    player_data["tower"]["current"]["status"]["state"] = "STANDBY"
    player_data["tower"]["current"]["cards"] = cards_obj

    response = {}
    return response


def init_opening_tower_cards(player_data, request_json):
    current = player_data["tower"]["current"]
    status = current["status"]
    if status["state"] != "INIT_CARD":
        run = player_data.extra_save.save_obj.get(TOWER_RUN, {})
        if status["state"] == "STANDBY" and run.get("initialSquad") == request_json:
            return {}
        return tower_error("Tower is not ready to select a squad")

    own = player_data["troop"]["chars"]
    assists = request_json.get("assist")
    assist_roster = player_data_template["troop"]["chars"]
    detail = const_json_loader[CLIMB_TOWER_TABLE]["detailConst"]
    selected = request_json.get("slots")
    if not isinstance(selected, list) or not isinstance(assists, list):
        return tower_error("Tower squad is unavailable")
    if len(assists) > detail["assistCharLimit"]:
        return tower_error("Too many Tower assists")
    if not 0 < len(selected) + len(assists) <= detail["initCharCount"]:
        return tower_error("Tower squad size is unavailable")

    cards = {}
    char_ids = set()
    assist_char_ids = []
    selections = []
    for slot in selected:
        if not isinstance(slot, dict) or "charInstId" not in slot:
            return tower_error("Tower operator is unavailable")
        selections.append((own, str(slot["charInstId"]), slot))
    for assist in assists:
        if not isinstance(assist, dict) or assist.get("charId") not in char_id_lst.copy():
            return tower_error("Tower assist is unavailable")
        form = {"currentTmpl": assist["templateId"]} if assist.get("templateId") else {}
        selections.append((assist_roster, str(get_char_num_id(assist["charId"])), form))
    for index, (roster, inst_id, slot) in enumerate(selections, start=1):
        if inst_id not in roster:
            return tower_error("Tower operator is unavailable")
        card = roster[inst_id].copy()
        if card["charId"] in char_ids:
            return tower_error("Tower squad already contains the operator")
        char_ids.add(card["charId"])
        if roster is assist_roster:
            assist_char_ids.append(card["charId"])
        error = apply_opening_tower_loadout(card, slot)
        if error:
            return tower_error(error)
        convert_char_obj_to_tower_char_obj(card, index)
        cards[str(index)] = card

    clear_opening_tower_cards(current)
    current["cards"] = cards
    status["state"] = "STANDBY"
    run = opening_tower_run(player_data, opening_tower_season(int(faketime())))
    run["initialSquad"] = request_json
    run["usedAssist"] = bool(assists)
    run["assistCharIds"] = assist_char_ids
    return {}


@router.post("/tower/battleStart")
@player_data_decorator
async def tower_battleStart(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        season = opening_tower_season(int(faketime()))
        return start_opening_tower_layer(
            player_data, request_json.get("stageId"), season, squad=request_json.get("squad"),
        )

    coord = player_data["tower"]["current"]["status"]["coord"]

    stage_lst = player_data["tower"]["current"]["layer"].copy()
    stage_lst[coord]["try"] += 1
    player_data["tower"]["current"]["layer"] = stage_lst

    response = {
        "battleId": "00000000-0000-0000-0000-000000000000",
    }
    return response


def get_candidate_obj(player_data):
    src_char_id_set = (
        {char["charId"] for _, char in player_data["troop"]["chars"]}
        if player_data.is_opening else set(char_id_lst.copy())
    )

    owned_char_id_set = src_char_id_set.copy()
    deck_char_id_set = set()
    for tower_char_idx_str, tower_char_obj in player_data["tower"]["current"]["cards"]:
        tower_char_id = tower_char_obj["charId"]
        deck_char_id_set.add(tower_char_id)
        src_char_id_set.discard(tower_char_id)

    # Runs without assistCharIds predate the marker: every deck card counts as used.
    unused_count = len(src_char_id_set)
    if player_data.is_opening:
        assist_char_ids = player_data.extra_save.save_obj.get(TOWER_RUN, {}).get("assistCharIds")
        if assist_char_ids is not None:
            unused_count = len(owned_char_id_set - (deck_char_id_set - set(assist_char_ids)))

    reserve_ids = []
    if player_data.is_opening:
        choices = const_json_loader[CLIMB_TOWER_TABLE]["detailConst"]["charRecruitChoiceCount"]
        characters = const_json_loader[CHARACTER_TABLE]
        form_table = const_json_loader[CHAR_PATCH_TABLE]
        own = player_data["troop"]["chars"]
        candidate_char_id_lst = []
        professions = set()
        for char_id in random.sample(sorted(src_char_id_set), len(src_char_id_set)):
            if len(candidate_char_id_lst) >= choices:
                break
            profession = characters[char_id]["profession"]
            if char_id in form_table["infos"]:
                card = own[str(get_char_num_id(char_id))]
                form = card["currentTmpl"] if "currentTmpl" in card else None
                if (
                    has_unlocked_form(card, form)
                    and form in form_table["infos"][char_id]["tmplIds"].copy()
                    and form in form_table["patchChars"]
                ):
                    profession = form_table["patchChars"][form]["profession"]
            if profession in professions:
                continue
            professions.add(profession)
            candidate_char_id_lst.append(char_id)

        if unused_count < 4:
            available = [char_id for char_id in TOWER_RESERVE_CHAR_IDS if char_id in characters]
            for char_id in random.sample(available, len(available)):
                if len(candidate_char_id_lst) + len(reserve_ids) >= choices:
                    break
                profession = characters[char_id]["profession"]
                if profession in professions:
                    continue
                professions.add(profession)
                reserve_ids.append(char_id)
    else:
        src_char_id_lst = list(src_char_id_set)
        candidate_char_id_lst = random.sample(src_char_id_lst, min(5, len(src_char_id_lst)))

    candidate_obj = []
    for char_id in candidate_char_id_lst:
        char_num_id = get_char_num_id(char_id)
        tower_char_obj = player_data["troop"]["chars"][str(char_num_id)].copy()
        convert_char_obj_to_tower_char_obj(tower_char_obj, 0)
        candidate_obj.append(
            {"groupId": char_id, "type": "CHAR", "cards": [tower_char_obj]}
        )
    for char_id in reserve_ids:
        candidate_obj.append({
            "groupId": f"{char_id}_{uuid4().hex}",
            "type": "NPC",
            "cards": [_tower_reserve_card(char_id)],
        })
    return candidate_obj


def _tower_reserve_card(char_id):
    # Reserve growth is documented; unobserved DTO defaults are local placeholders.
    return {
        "instId": "0",
        "charId": char_id,
        "relation": "",
        "type": "NPC",
        "favorPoint": 0,
        "potentialRank": 0,
        "mainSkillLvl": 0,
        "skin": f"{char_id}#1",
        "level": 55,
        "exp": 0,
        "evolvePhase": 1,
        "defaultSkillIndex": -1,
        "gainTime": 0,
        "skills": [],
        "voiceLan": "NONE",
        "currentEquip": None,
        "equip": {},
        "starMark": 0,
    }


@router.post("/tower/battleFinish")
@player_data_decorator
async def tower_battleFinish(player_data, request: Request):
    request_json = await request.json()
    if player_data.is_opening:
        return opening_action(
            player_data, request, "tower_finish", request_json,
            lambda: finish_opening_tower_layer(player_data, request_json.get("data")),
            project_replay=lambda reply: project_opening_tower_finish_replay(player_data, reply),
        )

    coord = player_data["tower"]["current"]["status"]["coord"]
    log_battle_log_if_necessary(player_data, request_json["data"])
    reward = {"high": {"from": 24, "to": 24}, "low": {"from": 60, "to": 60}}
    if coord == 2:
        player_data["tower"]["current"]["status"]["state"] = "SUB_GOD_CARD_RECRUIT"
        player_data["tower"]["current"]["status"]["coord"] = coord + 1
    elif coord == 5:
        player_data["tower"]["current"]["status"]["state"] = "END"
    else:
        player_data["tower"]["current"]["status"]["state"] = "RECRUIT"
        player_data["tower"]["current"]["status"]["coord"] = coord + 1
        candidate_obj = get_candidate_obj(player_data)
        player_data["tower"]["current"]["halftime"] = {
            "count": 1,
            "candidate": candidate_obj,
            "canGiveUp": true,
        }

    stage_lst = player_data["tower"]["current"]["layer"].copy()
    stage_lst[coord]["pass"] = true
    player_data["tower"]["current"]["layer"] = stage_lst

    response = {
        "isNewRecord": false,
        "reward": reward,
        "show": "1",
        "trap": [],
    }
    return response


def finish_opening_tower_layer(player_data, data):
    if not isinstance(data, str):
        return tower_error("Invalid tower battle result")
    try:
        summary = decode_battle_log(player_data, data)
    except ValueError:
        return tower_error("Invalid tower battle result")

    accepted = accept_opening_tower_layer(player_data, summary)
    if accepted is None:
        return tower_error("Tower battle is not active")
    if not accepted:
        return tower_error("Tower layer was not completed")

    timestamp = int(faketime())
    season = refresh_opening_tower_season(player_data, timestamp)
    run = opening_tower_run(player_data, season)
    table = const_json_loader[CLIMB_TOWER_TABLE]
    current = player_data["tower"]["current"]
    status = current["status"]
    coord = status["coord"]
    tower_id = status["tower"]
    definition = table["towers"][tower_id]
    training = definition["towerType"] == "TRAINING"
    hard = status["isHard"]
    stage_ids = definition["hardLevels" if hard else "levels"]
    layers = current["layer"].copy()
    previously_cleared = opening_tower_cleared_layers(layers, stage_ids)
    layers[coord]["pass"] = True
    current["layer"] = layers

    next_coord = coord + 1
    if next_coord == len(layers):
        status["state"] = "END"
    else:
        status["coord"] = next_coord
        details = table["detailConst"]
        if next_coord + 1 == details["subcardStageSort"] and current["godCard"]["id"]:
            status["state"] = "SUB_GOD_CARD_RECRUIT"
        else:
            set_opening_tower_halftime(player_data, details["charRecruitTimes"])

    is_new_record = refresh_opening_tower_records(player_data)
    if not training:
        refresh_opening_tower_sweep_flags(player_data, timestamp)
        record_opening_tower_dispatch_progress(
            player_data, timestamp,
            dispatch_id=opening_tower_run_dispatch(run), tower_id=tower_id, is_hard=hard,
            cleared_layers=opening_tower_cleared_layers(layers, stage_ids),
            counted_missions=run.setdefault("countedMissions", []), source="battle",
            previously_cleared=previously_cleared, god_card_id=current["godCard"]["id"],
            squad_char_ids=[card["charId"] for _, card in current["cards"]],
        )
    reward = award_opening_tower_tokens(player_data, None if training else coord, timestamp)
    return {"isNewRecord": is_new_record, "reward": reward, "show": "1", "trap": []}


def set_opening_tower_halftime(player_data, rounds):
    current = player_data["tower"]["current"]
    candidates = get_candidate_obj(player_data) if rounds > 0 else []
    current["status"]["state"] = "RECRUIT" if candidates else "STANDBY"
    current["halftime"] = {
        "count": rounds - 1 if candidates else 0,
        "candidate": candidates,
        "canGiveUp": bool(candidates),
    }


def replay_opening_tower_subcard(player_data, request_json):
    if request_json.keys() != {"subGodCardId"} or TOWER_BATTLE in player_data.extra_save.save_obj:
        return {}
    table = const_json_loader[CLIMB_TOWER_TABLE]
    if not all(key in table for key in ("detailConst", "towers", "mainCards")):
        return {}
    tower = player_data["tower"].copy()
    saved = tower["current"]
    status, layers = saved["status"], saved.get("layer")
    coord, tower_id, hard = status.get("coord"), status.get("tower"), status.get("isHard")
    stage_sort = table["detailConst"].copy().get("subcardStageSort")
    if (
        type(coord) is not int or type(stage_sort) is not int or not isinstance(layers, list)
        or not 0 <= coord < len(layers) or coord + 1 != stage_sort
        or not isinstance(tower_id, str) or tower_id not in table["towers"] or type(hard) is not bool
    ):
        return {}
    layer = layers[coord]
    stages = table["towers"][tower_id].copy().get("hardLevels" if hard else "levels")
    if (
        not isinstance(stages, list) or coord >= len(stages) or not isinstance(layer, dict)
        or layer.get("id") != stages[coord] or layer.get("pass") is not False
        or type(layer.get("try")) is not int or layer["try"] != 0
    ):
        return {}

    main_card_id = saved["godCard"].get("id")
    subcard_id = request_json["subGodCardId"]
    main_cards = table["mainCards"]
    if not isinstance(main_card_id, str) or main_card_id not in main_cards:
        return {}
    subcards = main_cards[main_card_id].copy().get("subCardIds")
    outer = tower.get("outer")
    picked = outer.get("pickedGodCard") if isinstance(outer, dict) else None
    previous = picked.get(main_card_id) if isinstance(picked, dict) else None
    if (
        not isinstance(subcards, list) or subcard_id not in subcards
        or not isinstance(previous, list) or subcard_id not in previous
    ):
        return {}
    return JSONResponse({"playerDataDelta": {"modified": {"tower": {
        "current": {"status": {"state": status["state"]}, "godCard": {"subGodCardId": subcard_id}},
        "outer": {"pickedGodCard": {main_card_id: previous}},
    }}, "deleted": {}}})


@router.post("/tower/chooseSubGodCard")
@player_data_decorator
async def tower_chooseSubGodCard(player_data, request: Request):
    request_json = await request.json()

    if player_data.is_opening and not isinstance(request_json.get("subGodCardId"), str):
        return tower_error("Tower sub-card is unavailable")
    sub_god_card_id = request_json["subGodCardId"]
    current = player_data["tower"]["current"]
    status = current["status"]
    god_card = current["godCard"]
    if player_data.is_opening:
        if (
            status["state"] == "STANDBY" and sub_god_card_id
            and god_card["subGodCardId"] == sub_god_card_id
        ):
            return replay_opening_tower_subcard(player_data, request_json)
        if status["state"] != "SUB_GOD_CARD_RECRUIT":
            return tower_error("Tower is not ready to select a sub-card")
        main_cards = const_json_loader[CLIMB_TOWER_TABLE]["mainCards"]
        main_card_id = god_card["id"]
        if (
            main_card_id not in main_cards
            or sub_god_card_id not in main_cards[main_card_id]["subCardIds"].copy()
        ):
            return tower_error("Tower sub-card is unavailable")
        record_opening_tower_card(player_data, main_card_id, sub_god_card_id)

    status["state"] = "STANDBY"
    god_card["subGodCardId"] = sub_god_card_id
    return {}


def project_opening_tower_mission_replay(player_data, reply):
    modified = reply.get("playerDataDelta", {}).get("modified", {})
    season = modified.get("tower", {}).get("season", {})
    missions = season.get("missions")
    if not isinstance(missions, dict) or not missions:
        return reply

    current_missions = player_data["tower"]["season"].copy().get("missions")
    if not isinstance(current_missions, dict):
        return reply
    expired = missions.keys() - current_missions.keys()
    if not expired:
        return reply

    # Even an empty old task entry would recreate a mission deleted by the rollover.
    reply = deepcopy(reply)
    season = reply["playerDataDelta"]["modified"]["tower"]["season"]
    for key in expired:
        del season["missions"][key]
    if not season["missions"]:
        del season["missions"]
    return reply


def project_opening_tower_finish_replay(player_data, reply):
    extra = player_data.extra_save.save_obj
    run = extra.get(TOWER_RUN)
    active_dispatch = extra.get(TOWER_SEASON_DISPATCH)
    run_dispatch = opening_tower_run_dispatch(run) if isinstance(run, dict) else None
    if (
        not run_dispatch or not isinstance(active_dispatch, str) or not active_dispatch
        or run_dispatch == active_dispatch or "tower" not in player_data or player_data["tower"] is None
    ):
        return reply

    def mapping(parent, key):
        value = parent.get(key)
        return value if isinstance(value, dict) else {}

    modified = mapping(mapping(reply, "playerDataDelta"), "modified")
    layer = mapping(mapping(modified, "tower"), "current").get("layer")
    saved_tower = player_data["tower"].copy()
    current = mapping(saved_tower, "current")
    season = mapping(saved_tower, "season")
    tower_id = mapping(current, "status").get("tower")
    if (
        not season or not isinstance(tower_id, str) or not tower_id
        or not isinstance(layer, list) or not layer or layer != current.get("layer")
    ):
        return reply

    projected = project_opening_tower_mission_replay(player_data, reply)
    if projected is reply:
        return reply
    tower_delta = projected["playerDataDelta"]["modified"]["tower"]
    saved_balance = mapping(mapping(season, "period"), "items")
    balance_delta = mapping(mapping(mapping(tower_delta, "season"), "period"), "items")
    detail = const_json_loader[CLIMB_TOWER_TABLE]["detailConst"]
    for _, tier in TOWER_MATERIAL_TIERS:
        item_id = detail[tier + "ItemId"]
        if type(balance_delta.get(item_id)) is int and type(saved_balance.get(item_id)) is int:
            balance_delta[item_id] = saved_balance[item_id]

    saved_record = mapping(mapping(mapping(saved_tower, "outer"), "towers"), tower_id)
    record_delta = mapping(mapping(mapping(tower_delta, "outer"), "towers"), tower_id)
    for key in ("canSweep", "canSweepHard"):
        if type(record_delta.get(key)) is bool and type(saved_record.get(key)) is bool:
            record_delta[key] = saved_record[key]
    return projected


@router.post("/tower/recruit")
@player_data_decorator
async def tower_recruit(player_data, request: Request):
    request_json = await request.json()

    if player_data.is_opening:
        give_up = isinstance(request_json, dict) and request_json.get("giveUp")
        return opening_action(
            player_data, request, "tower_give_up" if give_up else "tower_recruit", request_json,
            lambda: recruit_opening_tower_operator(player_data, request_json),
            project_replay=None if give_up else lambda reply: project_opening_tower_mission_replay(player_data, reply),
        )

    if not request_json["giveUp"]:
        char_id = request_json["charId"]
        char_num_id = get_char_num_id(char_id)

        max_tower_char_idx = 1
        for tower_char_idx_str, tower_char_obj in player_data["tower"]["current"][
            "cards"
        ]:
            tower_char_idx = int(tower_char_idx_str)
            max_tower_char_idx = max(tower_char_idx, max_tower_char_idx)
        max_tower_char_idx += 1

        tower_char_obj = player_data["troop"]["chars"][str(char_num_id)].copy()
        convert_char_obj_to_tower_char_obj(tower_char_obj, max_tower_char_idx)

        player_data["tower"]["current"]["cards"][str(max_tower_char_idx)] = (
            tower_char_obj
        )

    if player_data["tower"]["current"]["halftime"]["count"]:
        candidate_obj = get_candidate_obj(player_data)
        player_data["tower"]["current"]["halftime"] = {
            "count": 0,
            "candidate": candidate_obj,
            "canGiveUp": true,
        }
    else:
        player_data["tower"]["current"]["status"]["state"] = "STANDBY"
        player_data["tower"]["current"]["halftime"] = {
            "count": 0,
            "candidate": [],
            "canGiveUp": false,
        }

    response = {}
    return response


def recruit_opening_tower_operator(player_data, request_json):
    current = player_data["tower"]["current"]
    if current["status"]["state"] != "RECRUIT":
        return tower_error("Tower is not ready to recruit")

    halftime = current["halftime"]
    give_up = request_json.get("giveUp") if isinstance(request_json, dict) else None
    if not isinstance(give_up, int) or give_up not in (0, 1) or (give_up and not halftime["canGiveUp"]):
        return tower_error("Tower recruit choice is unavailable")
    if not give_up:
        char_id = request_json.get("charId")
        group_id = request_json.get("groupId", char_id)
        for candidate in halftime["candidate"].copy():
            card = candidate["cards"][0]
            if candidate["groupId"] == group_id and card["charId"] == char_id:
                cards = current["cards"]
                index = str(1 + max((int(key) for key, _ in cards), default=0))
                card["instId"] = index
                cards[index] = card
                break
        else:
            return tower_error("Tower recruit candidate is unavailable")
        record_opening_tower_recruit(player_data, int(faketime()), char_id)

    set_opening_tower_halftime(player_data, halftime["count"])
    return {}


def _opening_tower_award(player_data, request, operation, payload, claim, *, project_replay=None):
    # A claimed reward can contain no items, so record the claim itself.
    claimed = False

    def mark_claimed():
        nonlocal claimed
        claimed = True

    return opening_action(
        player_data, request, operation, payload, lambda: {"items": claim(mark_claimed)},
        record_if=lambda: claimed, project_replay=project_replay,
    )


def project_opening_tower_layer_reward_replay(player_data, reply):
    projected = project_opening_tower_mission_replay(player_data, reply)
    modified = projected.get("playerDataDelta", {}).get("modified", {})
    inventory_delta = modified.get("inventory")
    if not isinstance(inventory_delta, dict) or not inventory_delta or "inventory" not in player_data:
        return projected

    detail = const_json_loader[CLIMB_TOWER_TABLE]["detailConst"]
    materials = {detail[tier + "ItemId"] for _, tier in TOWER_MATERIAL_TIERS}
    inventory = player_data["inventory"]
    balances = {}
    for item in reply.get("items", ()):
        item_id = item["id"]
        if (
            item["type"] != "MATERIAL" or item["count"] <= 0
            or item_id not in materials or item_id not in inventory
        ):
            continue
        previous, current = inventory_delta.get(item_id), inventory[item_id]
        if type(previous) is int and type(current) is int and previous != current:
            balances[item_id] = current

    if balances:
        # The receipt holds absolute counts. A later grant can already be visible on the client.
        if projected is reply:
            projected = deepcopy(reply)
        projected["playerDataDelta"]["modified"]["inventory"].update(balances)
    return projected


@router.post("/tower/layerReward")
@player_data_decorator
async def tower_layerReward(player_data, request: Request):
    if not player_data.is_opening:
        return Response(status_code=404)
    if not has_opening_tower_pass(player_data):
        return tower_error("Stationary Security Service is locked")
    data = await request.json()
    layers = data.get("layers")
    if not isinstance(layers, list) or any(type(layer) is not int for layer in layers):
        return {"items": []}
    return _opening_tower_award(
        player_data, request, "tower_layer_reward", data,
        lambda on_claim: claim_opening_tower_layers(
            player_data, int(faketime()), data.get("tower"), layers, on_claim=on_claim,
        ),
        project_replay=lambda reply: project_opening_tower_layer_reward_replay(player_data, reply),
    )


def project_opening_tower_season_award_replay(player_data, reply):
    projected = project_opening_tower_mission_replay(player_data, reply)
    modified = projected.get("playerDataDelta", {}).get("modified", {})
    inventory_delta = modified.get("inventory")
    item_id = "2004"
    if (
        not isinstance(inventory_delta, dict) or type(inventory_delta.get(item_id)) is not int
        or "inventory" not in player_data
        or not any(
            item["id"] == item_id and item["type"] == "CARD_EXP" and item["count"] > 0
            for item in reply.get("items", ())
        )
    ):
        return projected

    inventory = player_data["inventory"]
    if inventory is None or item_id not in inventory:
        return projected
    current = inventory[item_id]
    if type(current) is not int or current == inventory_delta[item_id]:
        return projected

    # The receipt's absolute balance may precede a later operator upgrade.
    if projected is reply:
        projected = deepcopy(reply)
    projected["playerDataDelta"]["modified"]["inventory"][item_id] = current
    return projected


@router.post("/tower/seasonMissonsAward")
@player_data_decorator
async def tower_seasonMissonsAward(player_data, request: Request):
    if not player_data.is_opening:
        return Response(status_code=404)
    if not has_opening_tower_pass(player_data):
        return tower_error("Stationary Security Service is locked")
    data = await request.json()
    mission_ids = data.get("missionIds")
    if not isinstance(mission_ids, list):
        return {"items": []}
    return _opening_tower_award(
        player_data, request, "tower_season_missions_award", data,
        lambda on_claim: claim_opening_tower_missions(
            player_data, int(faketime()), mission_ids, on_claim=on_claim,
        ),
        project_replay=lambda reply: project_opening_tower_season_award_replay(player_data, reply),
    )


@router.post("/tower/sweepGame")
@player_data_decorator
async def tower_sweepGame(player_data, request: Request):
    if not player_data.is_opening:
        return Response(status_code=404)
    if not has_opening_tower_pass(player_data):
        return tower_error("Stationary Security Service is locked")
    payload = await request.json()
    return opening_action(
        player_data, request, "tower_sweep", payload,
        lambda: sweep_opening_tower(player_data, payload, int(faketime())),
    )
