import os
import json

from fastapi import APIRouter
from fastapi import Request
from fastapi import Response
import aiofiles
import orjson

from .. import content, features
from ..activities import refresh_activities
from ..const.json_const import true, false, null
from ..const.filepath import CONFIG_JSON, VERSION_JSON, TMP_DIRPATH
from ..modes.sandbox_perm import TOPICS
from ..util.const_json_loader import const_json_loader
from ..util.battle_replay_manager import available_battle_replays
from ..util.player_data import (
    PlayerData,
    is_opening_mode,
    player_data_decorator,
    serialize_legacy_player_request,
    serialize_opening_player_request,
)
from ..util import item_audit
from ..util.mail_helper import refresh_mail_flag
from ..push_message import delivery, hints, notice
from ..util.helper import get_username_by_token
from ..util.faketime import faketime
from ..medals.activity import refresh_opening_activity_medal_progress
from ..user.ap import refresh_expired_ap_supplies
from ..medals.building import refresh_opening_building_medals
from ..campaign_v2.battle import reconcile_opening_campaign_medals
from ..campaign_v2.rotation import adopt_campaign_choice
from ..modes.auto_chess_perm.state import select_edition
from ..char_build.char_template import repair_unlocked_patch_forms
from ..building.clue import refresh_opening_clue_flag
from ..user.cosmetic_progress import refresh_opening_retro_backgrounds
from ..char_build.equipment import initialize_opening_equipment, refresh_opening_module_missions
from ..building.facilities import refresh_opening_training_event
from ..building.rooms import unlock_background_music
from ..storyreview.review import refresh_opening_story_review
from ..user.full_open import refresh_full_open, repair_full_open
from ..user.guide import refresh_opening_guide_progress
from ..char_build.handbook import refresh_opening_handbook_medals
from ..char_build.letter import exchange_tokens
from ..medals.award import refresh_opening_medal_progress, set_opening_medal_progress
from ..mission.missions import OPENING_COUNTERS, mission_day, refresh_opening_missions
from ..user.profile_cosmetics import grant_opening_cosmetic
from ..quest.stage import (
    refresh_player_opening_ap,
    repair_story_stage_extras,
    sync_opening_linked_stage_clears,
    sync_opening_max_ap,
    unlock_opening_stages,
)
from ..shop.cash import refresh_opening_cash_progress
from ..recal_rune.battle import refresh_opening_recal_rune
from ..crisis_v2.login import log_in_crisis
from ..tower.seasons import adopt_tower_choice
from ..modes.sandbox_perm.medals import refresh_opening_reclamation_medals
from ..modes.sandbox_perm.archive import project_reclamation_archive
from ..retro.unlock import open_played_retros, refresh_opening_retro_coins
from ..modes.rlv2.medals import refresh_roguelike_medals
from ..modes.rlv2.recruit import refresh_recruit_quotes
from ..user.checkin import refresh_opening_daily_checkin
from ..social.friends import get_opening_public_uid, refresh_opening_social_status
from ..shop.voucher import refresh_contract_wallet
from ..util.log_helper import IS_DEBUG
from ..gacha.advanced_gacha import initialize_open_linkage_pity
from ..gacha.local import sync_profession_pity
from ..modes.rlv2.saved_run import resume_saved_run
from ..special_operator.nodes import adopt_owned
from ..shop.skin import repair_skin_purchase_bonus
from ..side_story.events import leave_out_unplayable

router = APIRouter()

# The 2026 Thank-You Celebration uses a half-open window in China time.
CELEBRATION_BACKGROUND_START = 1_793_505_600
CELEBRATION_BACKGROUND_END = 1_795_896_000
# Bits of the modules a status sync asks for.
SYNC_MEDAL = 1024


def refresh_saved_mode_medals(player_data, timestamp, *, include_progress=False):
    refresh_opening_building_medals(player_data, timestamp, include_progress=include_progress)
    reconcile_opening_campaign_medals(player_data, timestamp)
    refresh_opening_reclamation_medals(
        player_data, timestamp, progress_writer=set_opening_medal_progress if include_progress else None,
    )
    refresh_roguelike_medals(player_data, timestamp)
    for hook in features.FEATURES.hooks("retro_synced"):
        hook(player_data, include_progress, timestamp)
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
    response = {"result": 0, "ts": t}
    refresh_expired_ap_supplies(player_data, t, response)
    if player_data.is_opening:
        adopt_campaign_choice(player_data)
        select_edition(player_data)
        refresh_opening_training_event(player_data, t)
        refresh_opening_social_status(player_data)
        refresh_opening_clue_flag(player_data, t)
        refresh_player_opening_ap(player_data, t)
        sync_opening_max_ap(player_data["status"], t)
        refresh_opening_guide_progress(player_data)
        refresh_opening_daily_checkin(player_data, t)
        exchange_tokens(player_data, t)
        refresh_activities(player_data, t)
        if CELEBRATION_BACKGROUND_START <= t < CELEBRATION_BACKGROUND_END:
            grant_opening_cosmetic(player_data, "HOME_BACKGROUND", "bg_anniversary_1", t)
        open_played_retros(player_data, t)
        refresh_opening_retro_coins(player_data, t)
        refresh_opening_retro_backgrounds(player_data, t)
        unlock_background_music(player_data)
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
        adopt_owned(player_data)
        refresh_opening_handbook_medals(player_data, t)
        repair_story_stage_extras(player_data, t)
        repair_full_open(player_data, t)
        repair_skin_purchase_bonus(player_data, t)
        for hook in content.REGISTRY.hooks("synced"):
            hook(player_data, t)
        repair_unlocked_patch_forms(player_data, t)
        refresh_opening_missions(player_data)
        refresh_saved_mode_medals(player_data, t)
        initialize_open_linkage_pity(player_data)
        sync_profession_pity(player_data)
        refresh_recruit_quotes(player_data)
        resume_saved_run(player_data)
        for hook in TOPICS.hooks("synced"):
            hook(player_data, t)
        player_data.extra_save.save_obj.pop("opening_action_receipts", None)
    adopt_tower_choice(player_data, t)
    log_in_crisis(player_data, t)
    player_data["status"]["lastOnlineTs"] = t
    player_data["status"]["lastRefreshTs"] = t

    battle_replay_lst = await available_battle_replays(player_data)
    stages = player_data["dungeon"]["stages"]
    for stage_id in battle_replay_lst:
        # An older save put back by hand may lack a stage whose replay is still there.
        if stage_id in stages:
            stages[stage_id]["hasBattleReplay"] = 1

    hints.forget(player_data)
    notice.login(player_data)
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
        leave_out_unplayable(player_data, player_data_json_obj, t)
        content.project_side_story(player_data, player_data_json_obj, None)
        for topic in TOPICS:
            topic.project(player_data, player_data_json_obj, None)
        project_reclamation_archive(player_data_json_obj, player_data, full=True)

    response["user"] = player_data_json_obj
    response["playerDataDelta"] = {"modified": {}, "deleted": {}}
    return Response(content=orjson.dumps(response), media_type="application/json")


@router.post("/account/syncStatus")
@serialize_legacy_player_request
@player_data_decorator
async def account_syncStatus(player_data, request: Request):
    request_json = await request.json()
    timestamp, result = int(faketime()), {}
    status = player_data["status"]
    modules = request_json.get("modules", 0) if isinstance(request_json, dict) else 0
    delivery.sync_announcement(player_data, modules, result)
    response = {"ts": timestamp, "result": result}
    refresh_expired_ap_supplies(player_data, timestamp, response)
    if player_data.is_opening:
        refresh_player_opening_ap(player_data, timestamp)
        sync_opening_max_ap(status, timestamp)
        refresh_opening_daily_checkin(player_data, timestamp)
        exchange_tokens(player_data, timestamp)
        refresh_activities(player_data, timestamp)
        refresh_full_open(player_data, timestamp)
        refresh_opening_social_status(player_data)
        refresh_opening_clue_flag(player_data, timestamp)
        refresh_mail_flag(player_data)
        sync_medals = type(modules) is int and modules >= 0 and bool(modules & SYNC_MEDAL)
        crossed_day = mission_day(status["lastRefreshTs"]) < mission_day(timestamp)
        if crossed_day or sync_medals:
            refresh_opening_missions(player_data)
        if sync_medals:
            totals = player_data.extra_save.save_obj.get(OPENING_COUNTERS, {}).get("total", {})
            refresh_opening_medal_progress(player_data, timestamp, totals)
            refresh_saved_mode_medals(player_data, timestamp, include_progress=True)
    # The client checks lastRefreshTs again after applying the status delta.
    status["lastRefreshTs"] = timestamp
    return response


@router.post("/account/syncPushMessage")
@player_data_decorator
async def account_syncPushMessage(player_data, request: Request):
    await request.json()
    if player_data.is_opening:
        # Idle clients get the current flag even if another session already synced it.
        refresh_mail_flag(player_data)
    return {}
