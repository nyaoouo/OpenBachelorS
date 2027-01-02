import asyncio
import json
import logging
import re
from datetime import datetime, timezone
from ipaddress import ip_address
from pathlib import Path
from typing import Literal
from urllib.parse import quote
from uuid import uuid4
from zipfile import BadZipFile, ZipFile

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse, RedirectResponse, Response, StreamingResponse
from pydantic import (
    BaseModel, ConfigDict, Field, FiniteFloat, StrictBool, StrictInt, StrictStr, ValidationError, create_model,
)

from .. import activities, features
from ..modes.run_economy_choice import choose_tiers, tier_settings
from ..modes.season_admin import prepare_choices, season_settings
from ..const.filepath import CHARACTER_TABLE
from ..admin import (
    backup as admin_backup, gacha, graduation, limit_reset, mail as admin_mail, players as admin_players,
    sandbox_training, shop_bundles,
)
from ..admin import battle_report_labels, custom_operators as admin_custom_operators, operator_edit, search
from ..admin import battle_reports
from ..resource import gacha_bundle, gacha_history, gacha_linkage_asset, gacha_shop_bundle
from ..gacha import schedule as gacha_schedule
from ..stages import explore_rules
from ..admin import lan_admin
from ..push_message import hints
from ..util import obc_assist
from ..resource import runtime_assets, stock_base
from ..quest import weekly_supply
from ..util.faketime import faketime
from ..resource.state import active_resources, resource_runtime, resource_view
from ..resource.inputs import acquisition_lock, run_file_operation
from ..resource.jobs import ResourceJobConflict, ResourceJobFailure, ResourceJobRequest, ResourceSettingRequest
from ..resource.publications import ResourcePublicationError, ResourceRevisionConflict
from ..resource.runtime import require_resource_runtime, resource_overlay_items
from ..resource.storage import CLEANABLE, StorageBusy
from ..util.const_json_loader import const_json_loader
from ..gacha.professions import LOCAL_POOLS, pool_excluded_ids
from ..gacha.schedule import SHOP_CLIENT_TABLE
from ..util.helper import get_asset_filename, get_httpx_client, is_valid_asset_filename
from ..util.web_player import web_token_for_player
from ..building.efficiency import (
    BASE_EFFICIENCY_PATH, MAX_BASE_MULTIPLIER, ONE_SECOND_TRAINING_PATH, load_base_efficiency, load_one_second_training,
)
from ..quest.drop_refresh import (
    DropRefreshError, can_refresh_drops, drop_refresh_status, refresh_drop_snapshot,
)
from ..quest.drops import STAGE_DROPS_PATH, load_stage_drop_multiplier
from ..mission.missions import mission_template_items, side_story_mission_items
from ..gacha.normal_gacha import (
    MAX_RECRUIT_MULTIPLIER, RECRUIT_SETTINGS_PATH, RECRUIT_SPEED_PATH, load_guaranteed_senior_tags, recruit_multiplier,
)
from ..gacha.progression import PROGRESSION_SETTINGS_PATH, load_progression_off_rate
from ..shop.diagnostics import shop_overlay_items
from ..shop.ordering import SHOP_ORDER_SETTINGS_PATH, load_newest_first
from ..side_story.events import side_story_missing_stages, unsupported_event_items
from ..side_story.reopen import (
    ACTIVITY_ID, DEFAULT_BATTLE_END, apply_reopen_setting, build_reopen_window, reopen_settings,
)
from ..social import uids
from ..char_build.favor import TRUST_SETTINGS_PATH, load_opening_trust_multiplier
from ..util.player_data import is_opening_mode
from ..admin.request_origin import reject_cross_site
from .bp_assetbundle import DownloadAssetResult, HOT_UPDATE_LIST_JSON, download_asset
from .bp_config import prepare_android_assets


ADMIN_APP_ROOT = Path(__file__).resolve().parents[1] / "web" / "admin-web" / "app"
ADMIN_PAGE_POLICY = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https://web.hycdn.cn; "
    "font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; "
    "frame-ancestors 'self'"
)
ADMIN_PAGE_HEADERS = {
    "X-Frame-Options": "SAMEORIGIN",
    "Content-Security-Policy": ADMIN_PAGE_POLICY,
    "Cache-Control": "no-cache",
    "Referrer-Policy": "same-origin",
}
STATIC_TYPES = {
    ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml",
    ".png": "image/png", ".woff2": "font/woff2", ".json": "application/json", ".ico": "image/x-icon",
}
logger = logging.getLogger(__name__)
pool_schedule_lock = asyncio.Lock()
weekly_supply_lock = asyncio.Lock()
side_story_reopen_lock = asyncio.Lock()
assist_lock = asyncio.Lock()


def allow_local_admin(request: Request):
    try:
        local_peer = request.client is not None and ip_address(request.client.host).is_loopback
    except ValueError:
        local_peer = False
    local = local_peer and request.url.hostname in {"localhost", "127.0.0.1", "::1"}
    if not local and lan_admin.lan_session(request.scope) is None:
        raise HTTPException(status_code=404)
    if not is_opening_mode():
        raise HTTPException(status_code=404, detail="网页后台需要开荒存档模式。")
    reject_cross_site(request)


router = APIRouter(
    prefix="/admin", dependencies=[Depends(allow_local_admin)], include_in_schema=False
)


class Attachment(BaseModel):
    kind: admin_mail.AttachmentKind
    id: str
    count: StrictInt = 1


class MailDraft(BaseModel):
    subject: str
    content: str = ""
    attachments: list[Attachment] = Field(default_factory=list)
    expireDays: StrictInt = admin_mail.MAIL_LIFETIME_DAYS


class StorageCleaning(BaseModel):
    categories: list[Literal[CLEANABLE]] = Field(min_length=1)


class GraduationDraft(BaseModel):
    features: list[str] | None = None


class LimitResetDraft(BaseModel):
    period: Literal["day", "week", "month", "season"]


class IdentityDraft(BaseModel):
    name: str
    number: str


class UidDraft(BaseModel):
    uid: str


class ReassignDraft(BaseModel):
    login: str


class PoolEntry(BaseModel):
    id: str
    weight: StrictInt


class PoolDraft(BaseModel):
    rows: list[PoolEntry]


class SeasonChoiceDraft(BaseModel):
    crisis_v2: str | None = None
    crisis: str | None = None
    tower: str | None = None
    campaign_v2: str | None = None
    campaign_all: str | None = None
    auto_chess_perm: str | None = None


class RunEconomyDraft(BaseModel):
    rlv2: str | None = None
    sandbox_perm: str | None = None


class PoolScheduleDraft(BaseModel):
    mode: Literal["default", "open", "closed"]


class BulkPoolScheduleDraft(BaseModel):
    mode: Literal["default", "open"]
    category: gacha_schedule.PoolCategory | None = None


class StageDropDraft(BaseModel):
    # Keep stock per-run reward counts within the client's integer range.
    multiplier: FiniteFloat = Field(ge=0, le=100_000, strict=True)


class TrustDraft(BaseModel):
    multiplier: FiniteFloat = Field(ge=0, le=100_000, strict=True)


class ExploreRulesDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    set: StrictStr


class BaseEfficiencyDraft(BaseModel):
    multiplier: FiniteFloat = Field(ge=1, le=MAX_BASE_MULTIPLIER, strict=True)


class OneSecondTrainingDraft(BaseModel):
    enabled: StrictBool


class RecruitSettingsDraft(BaseModel):
    enabled: StrictBool


class ProgressionSettingsDraft(BaseModel):
    enabled: StrictBool


class RecruitSpeedDraft(BaseModel):
    multiplier: FiniteFloat = Field(ge=1, le=MAX_RECRUIT_MULTIPLIER, strict=True)


class ShopOrderDraft(BaseModel):
    newestFirst: StrictBool


class HintDraft(BaseModel):
    enabled: StrictBool


class WeeklySupplyDraft(BaseModel):
    enabled: StrictBool


class CustomOperatorDraft(BaseModel):
    enabled: StrictBool


class SideStoryReopenDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    activityId: StrictStr | None = Field(default=None, min_length=1)
    battleEndTime: StrictInt | None = None


AssistDraft = create_model(
    "AssistDraft",
    __config__=ConfigDict(extra="forbid"),
    win_delay_s=(
        FiniteFloat,
        Field(obc_assist.DEFAULT_WIN_DELAY, ge=0, le=obc_assist.MAX_WIN_DELAY, strict=True),
    ),
    **{key: (StrictBool, False) for key in obc_assist.ASSIST_KEYS},
)


class SaveBackupResponse(StreamingResponse):
    def __init__(self, backup, filename):
        self.backup = backup
        super().__init__(
            self.stream_backup(), media_type="application/zip",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Cache-Control": "no-store",
            },
        )

    async def stream_backup(self):
        while chunk := self.backup.read(65536):
            yield chunk

    async def __call__(self, scope, receive, send):
        try:
            await super().__call__(scope, receive, send)
        finally:
            self.backup.close()


@router.get("")
async def admin_page():
    page = ADMIN_APP_ROOT / "index.html"
    if not page.is_file():
        raise HTTPException(status_code=404)
    return FileResponse(page, media_type="text/html; charset=utf-8", headers=ADMIN_PAGE_HEADERS)


@router.get("/static/{path:path}")
async def admin_static(path: str):
    root = (ADMIN_APP_ROOT / "static").resolve()
    target = None
    if (
        not {"", ".", ".."}.intersection(path.split("/"))
        and not {"\\", "\0", ":"}.intersection(path)
    ):
        candidate = (root / path).resolve()
        if root in candidate.parents and candidate.is_file():
            target = candidate
    if target is None:
        raise HTTPException(status_code=404)
    content_type = STATIC_TYPES.get(target.suffix, "application/octet-stream")
    return FileResponse(
        target, media_type=content_type,
        headers={"Content-Type": content_type, "Cache-Control": "no-cache", "X-Content-Type-Options": "nosniff"},
    )


@router.get("/api/session")
async def admin_session(request: Request):
    runtime = getattr(request.app.state, "opening_resources", None)
    resources = "legacy" if runtime is None else "jobs" if runtime.ready else "unavailable"
    session = lan_admin.lan_session(request.scope)
    if session is None:
        return {"kind": "local", "resources": resources}
    return {"kind": "lan", "expiresAt": session["expiresAt"], "resources": resources}


@router.get("/api/players")
async def players():
    return {
        "players": [
            {**player, "cppUrl": None if web_token_for_player(player["id"]) is None
             else f"/cpp/arknights/{player['id']}?u8_token={player['id']}"}
            for player in await admin_players.list_players()
        ]
    }


@router.get("/api/stage-drops")
async def stage_drop_settings():
    return {"multiplier": float(load_stage_drop_multiplier()), "default": 1.0, "calibration": drop_refresh_status()}


@router.put("/api/stage-drops")
async def update_stage_drop_settings(draft: StageDropDraft):
    settings = draft.model_dump()
    try:
        await asyncio.to_thread(
            gacha_schedule.write_atomic, STAGE_DROPS_PATH, json.dumps(settings).encode()
        )
    except OSError as error:
        logger.warning("Could not save stage drop settings: %s", error)
        raise HTTPException(status_code=500, detail="保存关卡掉落倍率失败。") from error
    return settings


@router.post("/api/stage-drops/refresh")
async def refresh_stage_drops():
    if not can_refresh_drops():
        raise HTTPException(status_code=404)
    try:
        await refresh_drop_snapshot(get_httpx_client(), Path.cwd())
    except DropRefreshError as error:
        logger.warning("Could not refresh Penguin Statistics CN drops: %s", error)
        raise HTTPException(status_code=502, detail="更新企鹅物流掉落缓存失败。") from error
    return drop_refresh_status()


@router.get("/api/trust")
async def trust_settings():
    return {"multiplier": float(load_opening_trust_multiplier()), "default": 1.0}


@router.put("/api/trust")
async def update_trust_settings(draft: TrustDraft):
    settings = draft.model_dump()
    try:
        await asyncio.to_thread(
            gacha_schedule.write_atomic, TRUST_SETTINGS_PATH, json.dumps(settings).encode()
        )
    except OSError as error:
        logger.warning("Could not save trust settings: %s", error)
        raise HTTPException(status_code=500, detail="保存信赖获取倍率失败。") from error
    return settings


@router.get("/api/explore-rules")
async def explore_rules_settings():
    return {
        "active": explore_rules.active_explore_rule_set_id(),
        "default": explore_rules.default_explore_rule_set_id(),
        "sets": explore_rules.explore_rule_set_choices(),
    }


@router.put("/api/explore-rules")
async def update_explore_rules_settings(draft: ExploreRulesDraft):
    choice = next((row for row in explore_rules.explore_rule_set_choices() if row["id"] == draft.set), None)
    if choice is None:
        raise HTTPException(status_code=422, detail="没有这套规则。")
    if not choice["available"]:
        raise HTTPException(status_code=422, detail="这套规则当前不可用：" + choice["reason"])
    try:
        await asyncio.to_thread(
            gacha_schedule.write_atomic,
            explore_rules.EXPLORE_RULES_SETTINGS_PATH,
            json.dumps({"set": draft.set}).encode(),
        )
    except OSError as error:
        logger.warning("Could not save explore rule-set settings: %s", error)
        raise HTTPException(status_code=500, detail="保存隐秘战线规则失败。") from error
    return await explore_rules_settings()


@router.get("/api/base-efficiency")
async def base_efficiency_settings():
    return {"multiplier": load_base_efficiency().configured_multiplier, "default": 1}


@router.put("/api/base-efficiency")
async def update_base_efficiency_settings(draft: BaseEfficiencyDraft):
    try:
        async with acquisition_lock(BASE_EFFICIENCY_PATH.with_suffix(".lock")):
            current = load_base_efficiency()
            updated = current.with_multiplier(int(faketime()), draft.multiplier)
            if updated != current:
                await run_file_operation(
                    gacha_schedule.write_atomic, BASE_EFFICIENCY_PATH,
                    json.dumps({"changes": updated.changes}).encode(),
                )
    except OSError as error:
        logger.warning("Could not save base efficiency settings: %s", error)
        raise HTTPException(status_code=500, detail="保存基建时间倍率失败。") from error
    return {"multiplier": updated.configured_multiplier}


@router.get("/api/one-second-training")
async def one_second_training_settings():
    return {"enabled": load_one_second_training(), "default": False}


@router.put("/api/one-second-training")
async def update_one_second_training_settings(draft: OneSecondTrainingDraft):
    settings = draft.model_dump()
    try:
        await asyncio.to_thread(
            gacha_schedule.write_atomic, ONE_SECOND_TRAINING_PATH, json.dumps(settings).encode()
        )
    except OSError as error:
        logger.warning("Could not save one-second training setting: %s", error)
        raise HTTPException(status_code=500, detail="保存训练时间设置失败。") from error
    return settings


@router.get("/api/recruit-settings")
async def recruit_settings():
    return {"enabled": load_guaranteed_senior_tags(), "default": False}


@router.get("/api/recruit-speed")
async def recruit_speed():
    return {"multiplier": recruit_multiplier(), "default": 1}


@router.put("/api/recruit-speed")
async def update_recruit_speed(draft: RecruitSpeedDraft):
    settings = draft.model_dump()
    try:
        await run_file_operation(gacha_schedule.write_atomic, RECRUIT_SPEED_PATH, json.dumps(settings).encode())
    except OSError as error:
        logger.warning("Could not save recruitment speed: %s", error)
        raise HTTPException(status_code=500, detail="保存公招时长倍率失败。") from error
    return settings


@router.put("/api/recruit-settings")
async def update_recruit_settings(draft: RecruitSettingsDraft):
    settings = draft.model_dump()
    try:
        await asyncio.to_thread(
            gacha_schedule.write_atomic, RECRUIT_SETTINGS_PATH, json.dumps(settings).encode()
        )
    except OSError as error:
        logger.warning("Could not save recruitment settings: %s", error)
        raise HTTPException(status_code=500, detail="保存公开招募设置失败。") from error
    return settings


@router.get("/api/progression-settings")
async def progression_settings():
    return {"enabled": load_progression_off_rate(), "default": False}


@router.put("/api/progression-settings")
async def update_progression_settings(draft: ProgressionSettingsDraft):
    settings = draft.model_dump()
    try:
        await run_file_operation(gacha_schedule.write_atomic, PROGRESSION_SETTINGS_PATH, json.dumps(settings).encode())
    except OSError as error:
        logger.warning("Could not save the progression pool settings: %s", error)
        raise HTTPException(status_code=500, detail="保存循迹寻访设置失败。") from error
    return settings


@router.get("/api/shop-order")
async def shop_order_settings():
    return {"newestFirst": load_newest_first(), "default": True}


@router.put("/api/shop-order")
async def update_shop_order_settings(draft: ShopOrderDraft):
    try:
        await asyncio.to_thread(
            gacha_schedule.write_atomic, SHOP_ORDER_SETTINGS_PATH, json.dumps(draft.model_dump()).encode()
        )
    except OSError as error:
        logger.warning("Could not save shop order settings: %s", error)
        raise HTTPException(status_code=500, detail="保存商城排序设置失败。") from error
    return {"newestFirst": draft.newestFirst, "default": True}


@router.get("/api/hints")
async def hint_settings():
    return {"enabled": hints.load_hints_enabled(), "default": True}


@router.put("/api/hints")
async def update_hint_settings(draft: HintDraft):
    settings = draft.model_dump()
    try:
        await asyncio.to_thread(
            gacha_schedule.write_atomic, hints.HINT_SETTINGS_PATH, json.dumps(settings).encode()
        )
    except OSError as error:
        logger.warning("Could not save hint settings: %s", error)
        raise HTTPException(status_code=500, detail="保存游戏内提示设置失败。") from error
    return settings


@router.get("/api/weekly-supply")
async def weekly_supply_settings():
    return _with_resource_revision({
        "enabled": weekly_supply.configured(),
        "active": weekly_supply.enabled(),
        "unavailableReason": weekly_supply.unavailable_reason(),
    })


def _with_resource_revision(data):
    if active := active_resources():
        data["revision"] = active.revision
    return data


async def _save_resource_setting(scope, input, read):
    runtime = resource_runtime()
    active = await runtime.legacy_save(scope, input, active_resources().revision)
    with resource_view(runtime, active):
        return await read()


async def _resource_settings_response(runtime, change=None):
    try:
        return await runtime.resource_settings(change)
    except ResourceRevisionConflict as error:
        raise HTTPException(409, str(error)) from error
    except ResourceJobFailure as error:
        raise HTTPException(error.status_code, str(error)) from error
    except (ResourcePublicationError, OSError) as error:
        logger.warning("Could not access saved resource settings: %s", error)
        raise HTTPException(503, "无法读取或保存待重建的资源设定。") from error


@router.get("/api/resource-settings")
async def read_saved_resource_settings(response: Response, runtime=Depends(require_resource_runtime)):
    response.headers["Cache-Control"] = "no-store"
    return await _resource_settings_response(runtime)


@router.put("/api/resource-settings")
async def save_resource_settings(change: ResourceSettingRequest, response: Response, runtime=Depends(require_resource_runtime)):
    response.headers["Cache-Control"] = "no-store"
    return await _resource_settings_response(runtime, change)


@router.get("/api/custom-operators")
async def custom_operators():
    const_json_loader.local_operator.rescan()
    runtime, active = resource_runtime(), active_resources()
    if runtime is None or active is None:
        # Without the resource manager none can be in play.
        choices = dict.fromkeys(const_json_loader.local_operator.configured, False)
        return {"operators": admin_custom_operators.list_operators({}, choices)}
    saved = await _resource_settings_response(runtime)
    return {"operators": admin_custom_operators.list_operators(
        active.settings, saved["customOperators"], drafted="custom-operators" in saved["pending"],
    )}


@router.get("/api/custom-operators/{operator_id}/avatar")
async def custom_operator_avatar(operator_id: str):
    operator = const_json_loader.local_operator.configured.get(operator_id)
    if operator is None:
        raise HTTPException(status_code=404)
    headers = {"Cache-Control": "no-cache"}
    for filename in ("avatar.png", "portrait.png"):
        picture = operator.folder / filename
        if picture.is_file():
            return FileResponse(picture, media_type="image/png", headers=headers)
    skin = quote(operator.stand_in[operator_id + "#1"], safe="")
    return RedirectResponse(f"https://web.hycdn.cn/arknights/game/assets/char_skin/avatar/{skin}.png", headers=headers)


@router.put("/api/custom-operators/{operator_id}")
async def update_custom_operator(operator_id: str, draft: CustomOperatorDraft, runtime=Depends(require_resource_runtime)):
    const_json_loader.local_operator.rescan()
    change = ResourceSettingRequest(
        scope="custom-operators", input={"operatorId": operator_id, "enabled": draft.enabled},
    )
    saved = await _resource_settings_response(runtime, change)
    if "custom-operators" in saved["pending"]:
        request = ResourceJobRequest(
            scope="rebuild", input={"draftRevision": saved["draftRevision"]}, baseRevision=saved["revision"],
            requestId=uuid4().hex,
        )
        try:
            await runtime.jobs.submit(request)
        except (ResourceJobConflict, ResourceJobFailure) as error:
            logger.info("The operator switch stays saved for a later rebuild: %s", error)
    return await custom_operators()


@router.get("/api/official-files")
async def read_official_files(response: Response, runtime=Depends(require_resource_runtime)):
    response.headers["Cache-Control"] = "no-store"
    return await runtime.official_files_state()


@router.get("/api/storage")
async def read_storage(response: Response, runtime=Depends(require_resource_runtime)):
    response.headers["Cache-Control"] = "no-store"
    return await runtime.storage.view()


@router.post("/api/storage/clean")
async def clean_storage(draft: StorageCleaning, response: Response, runtime=Depends(require_resource_runtime)):
    response.headers["Cache-Control"] = "no-store"
    try:
        freed = await runtime.storage.clean(draft.categories)
    except StorageBusy as error:
        raise HTTPException(409, str(error)) from error
    return {**await runtime.storage.view(), "freedBytes": freed}


@router.put("/api/weekly-supply")
async def update_weekly_supply_settings(draft: WeeklySupplyDraft):
    if active_resources() is not None:
        return await _save_resource_setting("weekly-supply", draft.model_dump(), weekly_supply_settings)
    async with side_story_reopen_lock, weekly_supply_lock:
        try:
            await asyncio.to_thread(weekly_supply.save_settings, draft.enabled)
        except (BadZipFile, ValueError) as error:
            raise HTTPException(status_code=409, detail=str(error)) from error
        except OSError as error:
            logger.warning("Could not save the weekly supply setting: %s", error)
            raise HTTPException(status_code=500, detail="保存资源关设置失败。") from error
        return await weekly_supply_settings()


@router.get("/api/assist")
async def assist_settings():
    return obc_assist.admin_view()


@router.get("/api/side-story-reopen")
async def side_story_reopen_settings():
    settings = await asyncio.to_thread(reopen_settings)
    search.add_activity_fields(settings["activities"])
    return _with_resource_revision(settings)


@router.put("/api/side-story-reopen")
async def update_side_story_reopen(draft: SideStoryReopenDraft):
    from ..side_story.assets import reopen_publication_ready

    if not draft.model_fields_set:
        raise HTTPException(status_code=422, detail="请选择当前活动。")
    if active_resources() is not None:
        return await _save_resource_setting("side-story-reopen", draft.model_dump(exclude_unset=True), side_story_reopen_settings)
    async with side_story_reopen_lock:
        activity_id = draft.activityId
        if "activityId" not in draft.model_fields_set and draft.battleEndTime is not None:
            activity_id = ACTIVITY_ID
        try:
            if activity_id is None:
                if draft.battleEndTime is not None:
                    raise ValueError("官方默认活动使用官服结束时间。")
                window = None
            else:
                end = DEFAULT_BATTLE_END if draft.battleEndTime is None else draft.battleEndTime
                window = build_reopen_window(end, activity_id)
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        version = await prepare_android_assets(reopen=window)
        res_version = version["resVersion"]
        if window is not None and not await asyncio.to_thread(reopen_publication_ready, res_version, window):
            raise HTTPException(status_code=503, detail="活动资源尚未发布，当前活动设置仍有效。")
        try:
            apply_reopen_setting(window, res_version)
        except OSError as error:
            logger.warning("Could not save the side-story reopening setting: %s", error)
            raise HTTPException(status_code=500, detail="保存当前活动失败。") from error
        return await side_story_reopen_settings()


@router.get("/api/season-choice")
async def season_choice_settings():
    return await asyncio.to_thread(season_settings)


@router.put("/api/season-choice")
async def update_season_choice(draft: SeasonChoiceDraft):
    changes = draft.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=422, detail="请选择赛季。")
    try:
        await prepare_choices(changes)
        settings = await asyncio.to_thread(season_settings, changes)
    except ResourceRevisionConflict as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except ResourcePublicationError as error:
        raise HTTPException(status_code=500, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except OSError as error:
        logger.warning("Could not save the season choice: %s", error)
        raise HTTPException(status_code=500, detail="保存赛季失败。") from error
    # The next version check would start this build too, but the game would begin with the old resources.
    if (runtime := resource_runtime()) is not None:
        runtime.start_timed_refresh(active_resources())
    return settings


@router.get("/api/run-economy")
async def run_economy_settings():
    return await asyncio.to_thread(tier_settings)


@router.put("/api/run-economy")
async def update_run_economy(draft: RunEconomyDraft):
    changes = draft.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=422, detail="请选择档位。")
    try:
        await asyncio.to_thread(choose_tiers, changes)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except OSError as error:
        logger.warning("Could not save the run economy choice: %s", error)
        raise HTTPException(status_code=500, detail="保存数值档位失败。") from error
    return await run_economy_settings()


@router.put("/api/assist")
async def update_assist_settings(request: Request):
    # Parsed here because FastAPI cannot serialise the error for a NaN or infinite delay.
    try:
        draft = AssistDraft.model_validate_json(await request.body())
    except ValidationError as error:
        raise HTTPException(
            status_code=422,
            detail=error.errors(include_url=False, include_context=False, include_input=False),
        ) from error
    updates = draft.model_dump(exclude_unset=True)
    async with assist_lock:
        if updates:
            state = obc_assist.merged_state(updates)
            try:
                await asyncio.to_thread(
                    gacha_schedule.write_atomic, obc_assist.ASSIST_PATH,
                    obc_assist.encode_state(state),
                )
            except OSError as error:
                logger.warning("Could not save the battle assist settings: %s", error)
                raise HTTPException(status_code=500, detail="保存战斗辅助设置失败。") from error
            obc_assist.accept_state(state)
        return obc_assist.admin_view()


@router.get("/api/backup")
async def download_backup():
    try:
        backup = await admin_backup.create_save_backup()
    except OSError as error:
        logger.warning("Could not create save backup: %s", error)
        raise HTTPException(status_code=500, detail="生成存档备份失败。") from error
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return SaveBackupResponse(backup, f"OpenBachelorS-{stamp}.zip")


@router.get("/api/graduation-features")
async def graduation_features():
    return graduation.graduation_features()


@router.post("/api/players/{player_id}/graduate")
async def graduate_player(player_id: str, draft: GraduationDraft | None = None):
    try:
        return await graduation.graduate_player(player_id, None if draft is None else draft.features)
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="找不到此玩家的开荒存档。") from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except OSError as error:
        logger.warning("Could not replace opening profile for graduation: %s", error)
        raise HTTPException(status_code=500, detail="毕业失败，存档没有改动。") from error


@router.get("/api/limit-resets")
async def limit_resets():
    return limit_reset.limit_reset_features()


@router.post("/api/reset-limits")
async def reset_all_limits(draft: LimitResetDraft):
    return await limit_reset.reset_all_limits(draft.period)


@router.post("/api/players/{player_id}/reset-limits")
async def reset_player_limits(player_id: str, draft: LimitResetDraft):
    try:
        return await limit_reset.reset_player_limits(player_id, draft.period)
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="找不到此玩家的开荒存档。") from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except OSError as error:
        logger.warning("Could not replace opening profile for the limit reset: %s", error)
        raise HTTPException(status_code=500, detail="重设失败，存档没有改动。") from error


@router.post("/api/players/{player_id}/skip-tutorial")
async def skip_player_tutorial(player_id: str):
    try:
        return await admin_players.skip_player_tutorial(player_id)
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="找不到此玩家的开荒存档。") from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except OSError as error:
        logger.warning("Could not skip opening tutorial: %s", error)
        raise HTTPException(status_code=500, detail="跳过新手教程失败。") from error


@router.post("/api/players/{player_id}/sandbox-training")
async def start_sandbox_training(player_id: str):
    try:
        return await sandbox_training.start_sandbox_training(player_id)
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="找不到此玩家的开荒存档。") from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except OSError as error:
        logger.warning("Could not open the training of the sandbox: %s", error)
        raise HTTPException(status_code=500, detail="进入教程局失败。") from error


@router.post("/api/players/{player_id}/reassign")
async def reassign_player(player_id: str, draft: ReassignDraft):
    try:
        return await admin_players.reassign_player(player_id, draft.login)
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="找不到此玩家的开荒存档。") from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except OSError as error:
        logger.exception("Could not reassign opening save %s", player_id)
        raise HTTPException(status_code=500, detail="更换登录账号失败。") from error


@router.get("/api/players/{player_id}/identity")
async def player_identity(player_id: str):
    try:
        return {"player": await admin_players.get_player_identity(player_id), "uid": uids.player_uid(player_id)}
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="找不到此玩家的开荒存档。") from error


@router.put("/api/players/{player_id}/identity")
async def update_player_identity(player_id: str, draft: IdentityDraft):
    try:
        return {"player": await admin_players.update_player_identity(player_id, draft.name, draft.number)}
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="找不到此玩家的开荒存档。") from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.put("/api/players/{player_id}/uid")
async def change_player_uid(player_id: str, draft: UidDraft):
    try:
        return {"uid": await uids.change_player_uid(player_id, draft.uid)}
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="找不到此玩家的开荒存档。") from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/api/players/{player_id}/operators")
async def player_roster(player_id: str):
    try:
        return {"operators": await admin_players.get_player_roster(player_id)}
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="找不到此玩家的开荒存档。") from error


@router.delete("/api/players/{player_id}/operators/{inst_id}")
async def remove_player_operator(player_id: str, inst_id: str):
    try:
        return await admin_players.remove_player_operator(player_id, inst_id)
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="找不到此玩家的开荒存档。") from error
    except admin_players.OperatorNotOwned as error:
        raise HTTPException(status_code=404, detail="找不到该干员。") from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except OSError as error:
        logger.exception("Could not remove operator %s from an opening profile", inst_id)
        raise HTTPException(status_code=500, detail="移除干员失败。") from error


class OperatorSkillEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    form: StrictStr
    index: StrictInt
    specializeLevel: StrictInt


class OperatorModuleEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    form: StrictStr
    id: StrictStr
    level: StrictInt


class OperatorEditDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    phase: StrictInt | None = None
    level: StrictInt | None = None
    potential: StrictInt | None = None
    trust: StrictInt | None = None
    skillLevel: StrictInt | None = None
    skills: list[OperatorSkillEdit] | None = Field(default_factory=list, max_length=32)
    modules: list[OperatorModuleEdit] | None = Field(default_factory=list, max_length=32)


@router.get("/api/players/{player_id}/operators/{inst_id}")
async def player_operator(player_id: str, inst_id: str):
    try:
        return await operator_edit.get_operator_detail(player_id, inst_id)
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="找不到此玩家的开荒存档。") from error
    except admin_players.OperatorNotOwned as error:
        raise HTTPException(status_code=404, detail="找不到该干员。") from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.put("/api/players/{player_id}/operators/{inst_id}")
async def edit_player_operator(player_id: str, inst_id: str, draft: OperatorEditDraft):
    try:
        return await operator_edit.edit_player_operator(player_id, inst_id, draft.model_dump(exclude_none=True))
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="找不到此玩家的开荒存档。") from error
    except admin_players.OperatorNotOwned as error:
        raise HTTPException(status_code=404, detail="找不到该干员。") from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except OSError as error:
        logger.exception("Could not edit operator %s of an opening profile", inst_id)
        raise HTTPException(status_code=500, detail="编辑干员失败。") from error


@router.get("/api/players/{player_id}/export")
async def export_player(player_id: str):
    try:
        snapshot = await admin_players.get_player_snapshot(player_id)
        content = (json.dumps(snapshot, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="找不到此玩家的开荒存档。") from error
    except (OSError, KeyError, TypeError, ValueError) as error:
        logger.warning("Could not export opening profile: %s", error)
        raise HTTPException(status_code=500, detail="导出玩家数据失败。") from error

    filename = quote(f"OpenBachelorS-player-{player_id}.json", safe="")
    return Response(content, media_type="application/json", headers={
        "Content-Disposition": f"attachment; filename*=UTF-8''{filename}",
        "Cache-Control": "no-store",
    })


@router.get("/api/players/{player_id}/shop-bundle-limits")
async def player_bundle_limits(player_id: str):
    try:
        return {"bundles": await shop_bundles.get_bundle_limits(player_id)}
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="找不到此玩家的开荒存档。") from error


@router.delete("/api/players/{player_id}/shop-bundle-limits/{good_id}")
async def reset_player_bundle_limit(player_id: str, good_id: str):
    try:
        return {"bundle": await shop_bundles.reset_bundle_limit(player_id, good_id)}
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="找不到此玩家的开荒存档。") from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/api/battle-reports")
async def recent_battle_reports(
    route: str = "", stage: str = "", outcome: battle_reports.Outcome | None = None,
    limit: int = Query(20, ge=1, le=100),
):
    return await battle_reports.list_recent_reports(route=route, stage=stage, outcome=outcome, limit=limit)


@router.get("/api/players/{player_id}/battle-reports")
async def player_battle_reports(
    player_id: str, route: str = "", stage: str = "", outcome: battle_reports.Outcome | None = None,
    before: int | None = Query(None, ge=1),
    limit: int = Query(battle_reports.DEFAULT_LIMIT, ge=1, le=battle_reports.MAX_LIMIT),
):
    try:
        profile = admin_players.existing_player_path(player_id)
        reports, unreadable = await battle_reports.list_reports(
            profile, route=route, stage=stage, outcome=outcome, before=before, limit=limit,
        )
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="找不到此玩家的开荒存档。") from error
    return {"reports": reports, "limit": battle_reports.report_limit(), "unreadable": unreadable}


async def _player_battle_report(player_id, report_id, *, raw=False):
    try:
        profile = admin_players.existing_player_path(player_id)
        report = await battle_reports.get_report(profile, report_id, raw=raw)
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="找不到此玩家的开荒存档。") from error
    except battle_reports.ReportNotFound as error:
        raise HTTPException(status_code=404, detail="找不到该战报。") from error
    except battle_reports.UnreadableReport as error:
        logger.warning("Could not read battle report %s for %s", report_id, profile)
        raise HTTPException(status_code=500, detail="读取战报失败。") from error
    return profile, report


@router.get("/api/players/{player_id}/battle-reports/{report_id}")
async def player_battle_report(player_id: str, report_id: int):
    profile, report = await _player_battle_report(player_id, report_id)
    return await battle_report_labels.enrich_report(profile, report)


@router.get("/api/players/{player_id}/battle-reports/{report_id}/raw")
async def raw_player_battle_report(player_id: str, report_id: str, download: bool = False):
    if not report_id.isascii() or not report_id.isdecimal():
        raise HTTPException(status_code=404, detail="找不到该战报。")
    try:
        report_number = int(report_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail="找不到该战报。") from error
    _, encoded = await _player_battle_report(player_id, report_number, raw=True)
    headers = {"X-Content-Type-Options": "nosniff"}
    if download:
        safe_save = re.sub(r"[^a-zA-Z0-9_.-]+", "_", player_id)
        filename = f"battle-report-{safe_save}-{report_number:08d}.json"
        headers["Content-Disposition"] = f'attachment; filename="{filename}"'
    return Response(encoded, media_type="application/json; charset=utf-8", headers=headers)


@router.get("/api/catalog")
async def catalog(kind: admin_mail.AttachmentKind, q: str = "", min_rarity: int = 0, for_pool: bool = False):
    try:
        items = admin_mail.search_catalog(kind, q, min_rarity=min_rarity)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    if for_pool:
        excluded = pool_excluded_ids()
        items = [item for item in items if item["id"] not in excluded]
    return {"items": items}


@router.get("/api/players/{player_id}/mail")
async def player_mail(player_id: str):
    try:
        return {"mail": await admin_mail.list_admin_mail(player_id)}
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="找不到此玩家的开荒存档。") from error


@router.post("/api/players/{player_id}/mail", status_code=201)
async def send_mail(player_id: str, draft: MailDraft):
    try:
        mail = await admin_mail.send_admin_mail(
            player_id, draft.subject, draft.content,
            [attachment.model_dump() for attachment in draft.attachments], draft.expireDays,
        )
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="找不到此玩家的开荒存档。") from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return {"mail": mail}


@router.delete("/api/players/{player_id}/mail")
async def delete_mail(player_id: str, mail_id: int | None = None):
    try:
        return {"removed": await admin_mail.delete_admin_mail(player_id, mail_id)}
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="找不到此玩家的开荒存档。") from error


@router.get("/api/pools")
async def pools():
    return {"pools": gacha.list_admin_pools()}


def pool_schedule_response(schedule):
    overrides = gacha.load_pool_overrides()
    pools = gacha_schedule.list_schedule_pools(schedule, overrides)
    search.add_schedule_fields(pools, overrides)
    return _with_resource_revision({"pools": pools})


def _rule_set_reports():
    """The report functions of the rule sets, each returning overview rows."""
    from ..medals import overview as medal_overview
    from ..modes.rlv2 import overview_items as rlv2_overview_items
    from ..modes.sandbox_perm.topics import topic_overlay_items
    from ..building.buffs.base import base_skill_overlay_items
    from ..crisis_v2.assets import season_overlay_items
    from ..quest.drops import drop_calibration_overlay_items
    from ..char_build.equipment import module_mission_template_items
    from ..tower.missions import tower_mission_template_items
    from ..gacha.normal_gacha import recruit_tag_overlay_items
    from ..gacha.linkage import linkage_overview_items
    from ..user.template import operator_asset_issues
    from .. import special_operator

    return (
        side_story_missing_stages, unsupported_event_items, side_story_mission_items, activities.overview_items,
        shop_overlay_items, drop_calibration_overlay_items, recruit_tag_overlay_items, base_skill_overlay_items,
        season_overlay_items, topic_overlay_items, medal_overview.overview_items, mission_template_items,
        module_mission_template_items, rlv2_overview_items, tower_mission_template_items, linkage_overview_items,
        special_operator.overview_items, operator_asset_issues, const_json_loader.local_operator.overview_items,
    )


@router.get("/api/overlays")
async def overlays():
    from ..shop.home_cosmetic_assets import home_cosmetic_overlay_items

    active = active_resources()
    configured = active.settings["gachaSchedule"] if active else await asyncio.to_thread(gacha_schedule.load_configured_schedule)
    gate = gacha_schedule.schedule_gate()
    items = await asyncio.to_thread(stock_base.overlay_items, configured, gate)
    if active is not None:
        table, prepared = gacha_schedule.table_pool_ids(), active.settings.get("gachaPoolIds", [])

        def pending_reason(pool_id):
            if pool_id in LOCAL_POOLS:
                return "历史卡池资源待准备。"
            if pool_id not in table:
                return "当前卡池表没有此卡池。"
            if pool_id not in prepared:
                return "当前版本的热更新清单已不含此卡池的卡面，也没有历史来源。"
            return "历史卡池资源待准备。"

        items.extend({"id": f"gacha-pool:{pool_id}", "state": "off", "reason": pending_reason(pool_id)}
                     for pool_id in sorted(active.settings.get("gachaPending", {})))
    local_items = await asyncio.to_thread(lambda: [item for report in _rule_set_reports() for item in report()])
    for item in local_items:
        stock_base.log_off(item["id"], item["reason"])
    items.extend(local_items)
    items.extend(home_cosmetic_overlay_items())
    items.extend(resource_overlay_items())
    for hook in features.FEATURES.hooks("overlay_items"):
        items.extend(hook())
    reopen = await asyncio.to_thread(reopen_settings, issues=items)
    if reopen["configuredActivityId"] is not None:
        item_id = f"activity-reopen:{reopen['configuredActivityId']}"
        reason = reopen["unavailableReason"]
        if reason is not None:
            stock_base.log_off(item_id, reason)
        items.append({"id": item_id, "state": "off" if reason else "on", "reason": reason})
    items.extend(stock_base.unsupported_items())
    for item in items:
        item.setdefault("code", None)
    return {
        "base": {
            "resVersion": gacha_schedule.base_version(), "clientVersion": gacha_schedule.base_client_version(),
        },
        "gate": gate,
        "items": items,
    }


@router.get("/api/pool-schedules")
async def pool_schedules():
    return pool_schedule_response(gacha_schedule.load_configured_schedule())


async def try_download(version, name, options):
    """Fetch a file the overlays read; one that cannot be fetched shows up as an off item instead."""
    try:
        await download_asset(version, get_asset_filename(name), "Android", **options)
    except (BadZipFile, httpx.HTTPError, OSError, ValueError) as error:
        logger.warning("Could not fetch %s/%s: %s", version, name, error)


async def fetch_base_files(base_version, names, options):
    await asyncio.gather(*(try_download(base_version, name, options) for name in dict.fromkeys(names)))


async def fetch_stock_inputs(schedule, options):
    base_version = gacha_schedule.base_version()
    try:
        await fetch_base_files(base_version, [stock_base.stock_manifest().index_name], options)
        index = stock_base.stock_index()
    except stock_base.StockError:
        return
    opened = {pool_id for pool_id, mode in schedule.items() if mode == "open"}
    shop_pools = {row["gachaPoolId"] for _, row in const_json_loader[SHOP_CLIENT_TABLE]["ls"]}
    wanted = []
    for needed, locate in (
        (bool(schedule), lambda: index.locate("gacha")),
        (bool(opened & shop_pools), lambda: index.locate("shop")),
        (gacha_schedule.needs_linkage_script_asset(schedule), index.scripts_name),
    ):
        if needed:
            try:
                wanted.append(locate())
            except stock_base.StockError:
                pass
    await fetch_base_files(base_version, wanted, options)


async def fetch_history_sources(pools, options):
    requested = {}
    for pool_id, spec in pools.items():
        chosen, local = gacha_history.preferred_index(pool_id, spec)
        if local is None:
            requested[(chosen["version"], chosen["index"])] = None
        requested[(chosen["version"], gacha_history.banner_name(pool_id))] = None
    for spec in gacha_history.archive_dependencies(pools.values()).values():
        requested[(gacha_history.UNITY2017_SOURCE_VERSION, spec.member)] = None
    await asyncio.gather(*(try_download(version, name, options) for version, name in requested))


def prepare_historical_pools(version, pools):
    sources = {}
    for pool_id, spec in pools.items():
        chosen, local = gacha_history.preferred_index(pool_id, spec)
        index = local or runtime_assets.source_path(chosen["version"], get_asset_filename(chosen["index"]))
        banner = runtime_assets.source_path(
            chosen["version"], get_asset_filename(gacha_history.banner_name(pool_id)),
        )
        sources[pool_id] = chosen, index, banner
    dependency_paths = {
        name: runtime_assets.source_path(gacha_history.UNITY2017_SOURCE_VERSION, get_asset_filename(spec.member))
        for name, spec in gacha_history.archive_dependencies(pools.values()).items()
    }
    metadata = gacha_history.prepare_history(sources, dependency_paths)
    path = gacha_bundle.asset_path(version).with_name("gacha_history.json")
    if pools.keys() & gacha_schedule.linkage_native_ui_pools():
        metadata["linkageScripts"] = gacha_linkage_asset.publish_rule_scripts(
            runtime_assets.source_path(
                gacha_schedule.base_version(), get_asset_filename(gacha_linkage_asset.entry_name()),
            ),
            path.with_name(get_asset_filename(gacha_linkage_asset.entry_name())),
        )
    gacha_schedule.write_atomic(path, json.dumps(metadata).encode())


def require_pool_schedule():
    if reason := gacha_schedule.schedule_gate():
        raise HTTPException(status_code=409, detail=reason)


class LocalManifestUnavailable(ValueError):
    pass


async def verify_local_android_manifest(version):
    result = await download_asset(
        version, HOT_UPDATE_LIST_JSON, "Android", force_local=True, local_only=True,
    )
    match result:
        case DownloadAssetResult.SendFile(file_path=path):
            manifest = json.loads(Path(path).read_bytes())
        case DownloadAssetResult.Response(response=manifest):
            pass
        case _:
            raise LocalManifestUnavailable("The selected asset manifest is not available offline")
    if (
        not isinstance(manifest, dict)
        or manifest.get("versionId") != version
        or not isinstance(manifest.get("abInfos"), list)
    ):
        raise ValueError("The selected local manifest does not match its resource version")
    index_name = manifest.get("manifestName")
    if (
        not isinstance(index_name, str)
        or Path(index_name).suffix != ".idx"
        or not is_valid_asset_filename(index_name)
        or not any(isinstance(entry, dict) and entry.get("name") == index_name for entry in manifest["abInfos"])
    ):
        raise ValueError("The selected local manifest does not identify a native index")
    index = await download_asset(
        version, get_asset_filename(index_name), "Android", force_local=True, local_only=True,
    )
    if not isinstance(index, DownloadAssetResult.SendFile):
        raise LocalManifestUnavailable("The selected native index is not available offline")
    with ZipFile(index.file_path) as archive:
        try:
            index_data = archive.read(index_name)
        except (KeyError, RuntimeError) as error:
            raise ValueError("The selected native index archive is unreadable") from error
    if not index_data:
        raise ValueError("The selected native index is empty")

    publication = runtime_assets.publication(version)
    if publication is not None and not all(Path(path).is_file() for path in publication.files.values()):
        raise ValueError("The selected local publication is incomplete")


async def publish_pool_schedule(schedule, *, local_only=False, save_settings=True):
    try:
        effective = schedule
        published = gacha_bundle.legacy_schedule_with_inertia(schedule)
        if published:
            options = {"force_local": True}
            if local_only:
                options["local_only"] = True
            base_version = gacha_schedule.base_version()
            manifest = await download_asset(base_version, HOT_UPDATE_LIST_JSON, "Android", **options)
            if not isinstance(manifest, DownloadAssetResult.SendFile):
                raise ValueError("未取得原始热更新清单。")
            stock_manifest = gacha_bundle.load_stock_manifest(manifest.file_path)
            await fetch_stock_inputs(published, options)
            historical = gacha_schedule.history_catalog()
            await fetch_history_sources(
                {key: historical[key] for key, mode in schedule.items() if mode == "open" and key in historical},
                options,
            )
            effective = await asyncio.to_thread(stock_base.effective_schedule, schedule)
            published = gacha_bundle.legacy_schedule_with_inertia(effective)
            if published != effective:
                try:
                    await asyncio.to_thread(gacha_bundle.check_pool, gacha_schedule.inertia_candidate())
                except stock_base.StockError as error:
                    stock_base.log_off("inertia-headhunting", str(error))
                    published = effective
        if published:
            version = gacha_schedule.resource_version(published)
            windows = gacha_schedule.open_contract_shop_windows(effective)
            prepare_shop = windows and not gacha_bundle.is_published_version(version, require_shop=True)
            if prepare_shop:
                gacha_shop_bundle.mark_publication(version, ready=False)
            source = runtime_assets.source_path(base_version, gacha_bundle.asset_name())
            if prepare_shop:
                shop_source = runtime_assets.source_path(base_version, gacha_shop_bundle.asset_name())
                await asyncio.to_thread(gacha_shop_bundle.publish_shop_bundle, shop_source, version, windows)
            opened = {
                key: historical[key] for key, mode in effective.items()
                if mode == "open" and key in historical
            }
            if opened:
                await asyncio.to_thread(prepare_historical_pools, version, opened)
            gacha_bundle.publish_asset(source, published, stock_manifest)
            if prepare_shop:
                gacha_shop_bundle.mark_publication(version, ready=True)
        if save_settings:
            if runtime_assets.active_roots().generated is not None:
                # Prepare the selected manifest without changing any other request's effective schedule.
                with gacha_schedule.preparing_schedule(effective):
                    runtime_assets.validate_activation()
                    version = (await prepare_android_assets())["resVersion"]
                    await verify_local_android_manifest(version)
            gacha_schedule.write_atomic(gacha_schedule.SCHEDULE_PATH, json.dumps(schedule).encode())
            gacha_schedule.set_effective_schedule(effective if effective != schedule else None)
    except (BadZipFile, httpx.HTTPError, OSError, ValueError) as error:
        logger.warning("Could not publish gacha pool schedule: %s", error)
        raise HTTPException(status_code=503, detail="卡池热更新生成失败，原档期已保留。") from error


async def migrate_pool_schedules():
    if not gacha_schedule.schedule_supported():
        return
    async with pool_schedule_lock:
        active = gacha_schedule.load_configured_schedule()
        schedule = gacha_schedule.managed_schedule(active)
        if schedule != active or schedule_needs_publish(schedule):
            try:
                await publish_pool_schedule(schedule)
            except HTTPException:
                # Keep the previous published revision available if rebuilding it fails.
                return


def schedule_needs_publish(schedule):
    effective = stock_base.effective_schedule(schedule)
    versions = gacha_schedule.resource_versions(gacha_bundle.legacy_schedule_with_inertia(effective))
    return len(versions) > 1 and not gacha_bundle.is_published_version(
        versions[0], require_shop=bool(gacha_schedule.open_contract_shop_windows(effective)),
    )


@router.put("/api/pool-schedules")
async def save_all_pool_schedules(draft: BulkPoolScheduleDraft):
    require_pool_schedule()
    if active_resources() is not None:
        return await _save_resource_setting("pool-schedules", draft.model_dump(), pool_schedules)
    async with side_story_reopen_lock, pool_schedule_lock:
        active = gacha_schedule.load_configured_schedule()
        candidates = gacha_schedule.schedule_pools() if draft.mode == "open" else active
        selected = gacha_schedule.editable_pool_ids(candidates, draft.category)
        if draft.category is None:
            selected -= LOCAL_POOLS.keys()
        schedule = gacha_schedule.apply_schedule_selection(active, selected, draft.mode)
        if (
            schedule != active
            or schedule != gacha_schedule.load_schedule()
            or schedule_needs_publish(schedule)
        ):
            await publish_pool_schedule(schedule)
    return pool_schedule_response(schedule)


@router.put("/api/pool-schedules/{pool_id}")
async def save_pool_schedule(pool_id: str, draft: PoolScheduleDraft):
    require_pool_schedule()
    if not gacha_schedule.editable_pool_ids({pool_id}) or pool_id not in gacha_schedule.schedule_pools():
        raise HTTPException(status_code=404, detail="找不到可调整档期的卡池。")
    if active_resources() is not None:
        return await _save_resource_setting("pool-schedules", {"mode": draft.mode, "poolId": pool_id}, pool_schedules)
    async with side_story_reopen_lock, pool_schedule_lock:
        active = gacha_schedule.load_configured_schedule()
        schedule = gacha_schedule.apply_schedule_selection(active, {pool_id}, draft.mode)
        if schedule != active or schedule != gacha_schedule.load_schedule() or schedule_needs_publish(schedule):
            await publish_pool_schedule(schedule)
    return pool_schedule_response(schedule)


@router.get("/api/pools/{pool_id}")
async def pool_override(pool_id: str):
    try:
        rows = gacha.get_pool_override(pool_id)
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="找不到可编辑的标准寻访卡池。") from error
    characters = const_json_loader[CHARACTER_TABLE]
    names = {row["id"]: characters[row["id"]]["name"] if row["id"] in characters else row["id"] for row in rows or ()}
    rarities = {
        row["id"]: int(characters[row["id"]]["rarity"][-1]) if row["id"] in characters else None
        for row in rows or ()
    }
    return {"rows": rows, "names": names, "rarities": rarities}


@router.put("/api/pools/{pool_id}")
async def save_pool_override(pool_id: str, draft: PoolDraft):
    try:
        return {"rows": gacha.set_pool_override(pool_id, [row.model_dump() for row in draft.rows])}
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="找不到可编辑的标准寻访卡池。") from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.delete("/api/pools/{pool_id}")
async def remove_pool_override(pool_id: str):
    try:
        gacha.clear_pool_override(pool_id)
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="找不到可编辑的标准寻访卡池。") from error
    return {"rows": None}
