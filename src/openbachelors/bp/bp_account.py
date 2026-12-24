import os
import json

from fastapi import APIRouter
from fastapi import Request
from fastapi import Response
import aiofiles
import orjson

from .. import features
from ..activities import refresh_activities
from ..const.json_const import true, false, null
from ..const.filepath import CONFIG_JSON, VERSION_JSON, TMP_DIRPATH
from ..util.const_json_loader import const_json_loader
from ..util.player_data import (
    PlayerData,
    is_opening_mode,
    player_data_decorator,
    serialize_legacy_player_request,
    serialize_opening_player_request,
)
from ..util import item_audit
from ..util.mail_helper import refresh_mail_flag
from ..util.helper import get_username_by_token
from ..util.faketime import faketime
from ..util.opening_activity_medals import refresh_opening_activity_medal_progress
from ..util.opening_ap import refresh_expired_ap_supplies
from ..util.opening_building_medals import refresh_opening_building_medals
from ..util.opening_campaign import reconcile_opening_campaign_medals
from ..util.opening_char_forms import repair_unlocked_patch_forms
from ..util.opening_clue_transfer import refresh_opening_clue_flag
from ..util.opening_content_progress import sync_opening_content
from ..util.opening_cosmetic_progress import refresh_opening_retro_backgrounds
from ..util.opening_equipment import initialize_opening_equipment, refresh_opening_module_missions
from ..util.opening_facilities import refresh_opening_training_event
from ..util.opening_story_review import refresh_opening_story_review
from ..util.opening_full_open import refresh_full_open, repair_full_open
from ..util.opening_guide import refresh_opening_guide_progress
from ..util.opening_handbook import refresh_opening_handbook_medals
from ..util.opening_medals import refresh_opening_medal_progress, set_opening_medal_progress
from ..util.opening_mission import OPENING_COUNTERS, opening_mission_day, refresh_opening_missions
from ..util.opening_profile_cosmetics import grant_opening_cosmetic
from ..util.opening_quest import (
    refresh_player_opening_ap,
    repair_story_stage_extras,
    sync_opening_linked_stage_clears,
    sync_opening_max_ap,
    unlock_opening_stages,
)
from ..util.opening_recharge import refresh_opening_cash_progress
from ..util.opening_recal_rune import refresh_opening_recal_rune
from ..util.opening_reclamation_medals import refresh_opening_reclamation_medals
from ..util.opening_reclamation_archive import project_reclamation_archive
from ..util.opening_reclamation_v2 import project_v2_for_client
from ..util.opening_reclamation_v3 import restore_old_expedition
from ..util.opening_reclamation_v3_dispatch import project_v3_rest_for_client
from ..util.opening_retro import refresh_opening_retro_coins
from ..util.opening_roguelike_medals import refresh_opening_roguelike_medals
from ..util.opening_roguelike_recruit import refresh_opening_recruit_quotes
from ..util.opening_signin import refresh_opening_daily_checkin
from ..util.opening_social import get_opening_public_uid, refresh_opening_social_status
from ..util.opening_special_story import repair_special_story
from ..util.opening_voucher_shop import refresh_contract_wallet
from ..util.log_helper import IS_DEBUG
from .bp_gacha import initialize_open_linkage_pity, sync_profession_pity
from .bp_rlv2 import (
    mark_saved_refreshable_shop,
    reopen_interrupted_blackflow_battle,
    restore_opening_sarkaz_fragment,
    restore_opening_yan_pending,
)
from .bp_shop import repair_skin_purchase_bonus

router = APIRouter()

# The 2026 Thank-You Celebration uses a half-open window in China time.
CELEBRATION_BACKGROUND_START = 1_793_505_600
CELEBRATION_BACKGROUND_END = 1_795_896_000
SYNC_MEDAL = 1024


def refresh_saved_mode_medals(player_data, timestamp, *, include_progress=False):
    refresh_opening_building_medals(player_data, timestamp, include_progress=include_progress)
    reconcile_opening_campaign_medals(player_data, timestamp)
    refresh_opening_reclamation_medals(
        player_data, timestamp, progress_writer=set_opening_medal_progress if include_progress else None,
    )
    refresh_opening_roguelike_medals(player_data, timestamp)
    for feature in features.FEATURES:
        if feature.retro_synced is not None:
            feature.retro_synced(player_data, timestamp, include_progress)
    if include_progress:
        refresh_opening_activity_medal_progress(player_data, timestamp)


@router.post("/account/login")
async def account_login(request: Request):
    request_json = await request.json()
    token = request_json["token"]
    uid = get_opening_public_uid(get_username_by_token(token)) if is_opening_mode() else "123456789"

    response = {
        "result": 0,
        "uid": uid,
        "secret": token,
        "serviceLicenseVersion": 0,
        "majorVersion": "354",
    }

    return response


@router.post("/account/syncData")
@serialize_legacy_player_request
@serialize_opening_player_request
async def account_syncData(request: Request):
    player_data = await PlayerData.create(request=request)
    audit = item_audit.begin(request, player_data)

    t = int(faketime())
    refresh_expired_ap_supplies(player_data, t)
    if player_data.is_opening:
        refresh_opening_training_event(player_data, t)
        refresh_opening_social_status(player_data)
        refresh_opening_clue_flag(player_data, t)
        refresh_player_opening_ap(player_data, t)
        sync_opening_max_ap(player_data["status"], t)
        refresh_opening_guide_progress(player_data)
        refresh_opening_daily_checkin(player_data, t)
        refresh_activities(player_data, t)
        if CELEBRATION_BACKGROUND_START <= t < CELEBRATION_BACKGROUND_END:
            grant_opening_cosmetic(player_data, "HOME_BACKGROUND", "bg_anniversary_1", t)
        refresh_opening_retro_coins(player_data, t)
        refresh_opening_retro_backgrounds(player_data, t)
        refresh_opening_recal_rune(player_data, t)
        refresh_opening_cash_progress(player_data)
        refresh_contract_wallet(player_data, t)
        unlock_opening_stages(player_data)
        sync_opening_linked_stage_clears(player_data, t)
        refresh_opening_story_review(player_data, t)
        module_missions = player_data["equipment"]["missions"]
        for _, char in player_data["troop"]["chars"]:
            initialize_opening_equipment(char, missions=module_missions)
        refresh_opening_module_missions(player_data)
        refresh_opening_handbook_medals(player_data, t)
        repair_story_stage_extras(player_data, t)
        repair_full_open(player_data, t)
        repair_skin_purchase_bonus(player_data, t)
        sync_opening_content(player_data, t)
        repair_unlocked_patch_forms(player_data, t)
        repair_special_story(player_data, t)
        refresh_opening_missions(player_data)
        refresh_saved_mode_medals(player_data, t)
        initialize_open_linkage_pity(player_data)
        sync_profession_pity(player_data)
        refresh_opening_recruit_quotes(player_data)
        mark_saved_refreshable_shop(player_data)
        reopen_interrupted_blackflow_battle(player_data)
        restore_opening_sarkaz_fragment(player_data)
        restore_opening_yan_pending(player_data)
        restore_old_expedition(player_data)
        player_data.extra_save.save_obj.pop("opening_action_receipts", None)
    player_data["status"]["lastRefreshTs"] = t

    battle_replay_lst = await player_data.battle_replay_manager.get_battle_replay_lst()
    for stage_id in battle_replay_lst:
        player_data["dungeon"]["stages"][stage_id]["hasBattleReplay"] = 1

    refresh_mail_flag(player_data)

    delta_response = player_data.build_delta_response()
    await player_data.save()
    await item_audit.finish(audit, player_data)

    player_data_json_obj = player_data.copy()

    if IS_DEBUG:
        os.makedirs(TMP_DIRPATH, exist_ok=True)
        async with aiofiles.open(
            os.path.join(TMP_DIRPATH, "player_data.json"), "w", encoding="utf-8"
        ) as f:
            await f.write(
                json.dumps(player_data_json_obj, ensure_ascii=False, indent=4)
            )

    if player_data.is_opening:
        project_v2_for_client(player_data_json_obj)
        project_reclamation_archive(player_data_json_obj, player_data, full=True)
        project_v3_rest_for_client(player_data_json_obj, profile=player_data)

    response = {
        "result": 0,
        "ts": t,
        "user": player_data_json_obj,
        "playerDataDelta": {"modified": {}, "deleted": {}},
    }
    return Response(content=orjson.dumps(response), media_type="application/json")


@router.post("/account/syncStatus")
@serialize_legacy_player_request
@player_data_decorator
async def account_syncStatus(player_data, request: Request):
    request_json = await request.json()
    timestamp = int(faketime())
    status = player_data["status"]
    refresh_expired_ap_supplies(player_data, timestamp)
    if player_data.is_opening:
        refresh_player_opening_ap(player_data, timestamp)
        sync_opening_max_ap(status, timestamp)
        refresh_opening_daily_checkin(player_data, timestamp)
        refresh_activities(player_data, timestamp)
        refresh_full_open(player_data, timestamp)
        refresh_opening_social_status(player_data)
        refresh_opening_clue_flag(player_data, timestamp)
        refresh_mail_flag(player_data)
        modules = request_json.get("modules", 0) if isinstance(request_json, dict) else 0
        sync_medals = type(modules) is int and modules >= 0 and bool(modules & SYNC_MEDAL)
        crossed_day = opening_mission_day(status["lastRefreshTs"]) < opening_mission_day(timestamp)
        if crossed_day or sync_medals:
            refresh_opening_missions(player_data)
        if sync_medals:
            totals = player_data.extra_save.save_obj.get(OPENING_COUNTERS, {}).get("total", {})
            refresh_opening_medal_progress(player_data, timestamp, totals)
            refresh_saved_mode_medals(player_data, timestamp, include_progress=True)
    # The client checks lastRefreshTs again after applying the status delta.
    status["lastRefreshTs"] = timestamp
    return {"ts": timestamp, "result": {}}


@router.post("/account/syncPushMessage")
@player_data_decorator
async def account_syncPushMessage(player_data, request: Request):
    await request.json()
    if player_data.is_opening:
        # Idle clients get the current flag even if another session already synced it.
        refresh_mail_flag(player_data)
    return {}
