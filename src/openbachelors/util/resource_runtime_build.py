import asyncio
from dataclasses import dataclass, replace
from hashlib import sha256
import json

from . import gacha_schedule, opening_crisis_assets, resource_generator_fingerprint, startup_progress
from .opening_growth_cost import growth_setting_value, parse_growth_setting
from .opening_home_cosmetic_bundles import HOME_BUNDLE_PREFIX, home_bundle_definitions
from .opening_side_story_reopen import ReopenWindow, build_reopen_window
from .resource_inputs import AssetInput, InvalidResource, ResourceUnavailable, run_file_operation
from .resource_jobs import ApplyResources, ResourceJobFailure
from .resource_patch import (
    AddressEdit, FieldEdit, ResourcePatchError, _apply_routes, _claim, _order_patches, compose, composition_key,
)
from .resource_patch_cosmetic_covers import donor_input
from .resource_patch_cosmetics import (
    DONOR_MISSING_REASON, Cosmetics, CoverInputs, cosmetic_compilers, cosmetic_hub_name, cosmetic_patches, cover_donor_member,
    load_cover_store,
)
from .resource_patch_crisis import crisis_archive_inputs, crisis_member_names, crisis_patch
from .resource_patch_fields import field_compilers
from .resource_patch_gacha import HistoryInput, gacha_inputs, gacha_patch_and_inertia, inertia_member_name, supported_profession_pools
from .resource_patch_growth import PATCH_ID as GROWTH_PATCH, growth_cost_patch, growth_member_names
from .resource_patch_history import (
    ACTIVITY_ASSET_MAP, ACTIVITY_ASSET_MAP_COMPILER, build_history_patch, history_patch_members, history_remote_inputs,
)
from .resource_patch_hub import hub_compilers
from .resource_patch_index import ResourceIndex, read_resource_index
from .resource_patch_rogue import rogue_repair_input, rogue_repair_patch
from .resource_patch_rogue_month import rogue_month_member_name, rogue_month_patch
from .resource_patch_shop_portraits import (
    PATCH_ID as SHOP_PORTRAIT_PATCH, PORTRAIT_COMPILER, hub_name as shop_portrait_hub_name, shop_portrait_patch,
)
from .resource_patch_weekly import weekly_patch
from .resource_publications import json_bytes
from .resource_runtime_state import record_warning
from .stock_base import StockError, log_off


OPTIONAL_INPUT_ERRORS = (InvalidResource, ResourceUnavailable, ResourcePatchError, StockError, OSError)


@dataclass(frozen=True)
class _BuildPlan:
    window: ReopenWindow | None
    stock_members: dict[str, AssetInput]
    histories: tuple[HistoryInput, ...]
    history_remotes: dict[str, AssetInput]
    gacha_catalog: dict
    pool_ids: list[str]
    inertia_name: str | None
    inertia_input: AssetInput | None
    rogue_month_name: str | None
    rogue_month_input: AssetInput | None
    crisis: dict[str, AssetInput]
    rogue: AssetInput | None
    graph: ResourceIndex
    portrait_hub: tuple[str, AssetInput] | None
    gift_hub: tuple[str, AssetInput] | None
    gift_reason: str | None
    shop_name: str | None
    shop_input: AssetInput | None
    shop_reason: str | None
    covers: CoverInputs
    donor: AssetInput | None


def _ticked(items):
    for item in items:
        yield item
        startup_progress.tick()


def _requested_settings(settings):
    if not isinstance(settings, dict):
        raise ResourceJobFailure("资源设置必须是对象。", status_code=422, retryable=False)
    try:
        copied = json.loads(json_bytes(settings))
    except (TypeError, ValueError) as error:
        raise ResourceJobFailure("资源设置包含无法保存的值。", status_code=422, retryable=False) from error

    for key in ("weeklySupply", "rogueRepair", "crisis"):
        if type(copied.setdefault(key, False)) is not bool:
            raise ResourceJobFailure(f"资源设置 {key} 必须是开关。", status_code=422, retryable=False)
    schedule = copied.setdefault("gachaSchedule", {})
    if not isinstance(schedule, dict) or any(not pool or mode not in ("open", "closed") for pool, mode in schedule.items()):
        raise ResourceJobFailure("卡池设置只能包含卡池 ID 与开放或关闭状态。", status_code=422, retryable=False)
    copied["gachaSchedule"] = gacha_schedule.managed_schedule(schedule)
    if "gachaPending" in copied:
        copied["gachaPending"] = gacha_schedule.managed_schedule(copied["gachaPending"])

    try:
        copied["growthCost"] = growth_setting_value(parse_growth_setting(copied.setdefault("growthCost", None)))
    except ValueError as error:
        raise ResourceJobFailure(str(error), status_code=422, retryable=False) from error

    activity = copied.setdefault("sideStoryReopen", None)
    if activity is None:
        return copied, None
    if not isinstance(activity, dict) or not isinstance(activity.get("activityId"), str):
        raise ResourceJobFailure("需要活动 ID 和有效的战斗结束时间。", status_code=422, retryable=False)
    try:
        window = build_reopen_window(activity.get("battleEndTime"), activity["activityId"])
    except ValueError as error:
        raise ResourceJobFailure(str(error), status_code=422, retryable=False) from error
    return copied, window


def _portrait_input(sources, stock, index):
    try:
        name = shop_portrait_hub_name(index)
        return name, sources.input_for_member(stock, name)
    except OPTIONAL_INPUT_ERRORS as error:
        record_warning(SHOP_PORTRAIT_PATCH, str(error))
        return None


def _gift_input(sources, stock, index):
    if not home_bundle_definitions():
        return None, None
    try:
        name = cosmetic_hub_name(index)
        return (name, sources.input_for_member(stock, name)), None
    except OPTIONAL_INPUT_ERRORS as error:
        return None, str(error)


def _shop_input(sources, stock, required):
    """(member name, optional input, reason): the shop member is optional unless the build needs it anyway."""
    if not home_bundle_definitions():
        return None, None, None
    try:
        name = stock.index.locate("shop")
        return name, None if name in required else sources.input_for_member(stock, name), None
    except OPTIONAL_INPUT_ERRORS as error:
        return None, None, str(error)


def _plan_build(sources, stock, settings, window):
    schedule = settings["gachaSchedule"]
    catalog = gacha_schedule.carried_history_catalog()
    pool_ids = sorted(
        pool for pool in gacha_schedule.table_pool_ids() if pool.lower() in stock.manifest.banners or pool in catalog
    )
    pool_ids.extend(supported_profession_pools(stock.index))
    if unsupported := schedule.keys() - set(pool_ids):
        raise ResourceJobFailure("当前资源不支持卡池：" + ", ".join(sorted(unsupported)), status_code=409, retryable=False)
    gacha_names, histories = gacha_inputs(schedule, stock.manifest, stock.index, catalog=catalog)
    names = set(gacha_names)
    inertia_name = inertia_input = None
    try:
        inertia_name = inertia_member_name(stock.manifest, stock.index)
        if inertia_name is not None and inertia_name not in names:
            inertia_input = sources.input_for_member(stock, inertia_name)
    except OPTIONAL_INPUT_ERRORS as error:
        log_off("inertia-headhunting", str(error))
    rogue_month_name = rogue_month_input = None
    try:
        rogue_month_name = rogue_month_member_name(stock.index)
        if rogue_month_name is not None:
            rogue_month_input = sources.input_for_member(stock, rogue_month_name)
    except OPTIONAL_INPUT_ERRORS as error:
        log_off("inertia-roguelike", str(error))
    startup_progress.tick()
    if settings["weeklySupply"]:
        names.add(stock.index.locate("stage"))
    if settings["growthCost"] is not None:
        try:
            names.update(growth_member_names(stock.index))
        except StockError:
            pass
    if window is not None:
        names.update(history_patch_members(window, stock.manifest_bytes, stock.raw_index))
        startup_progress.tick()
    if settings["crisis"] and not opening_crisis_assets.active_season():
        raise ResourceJobFailure("当前客户端没有受支持的危机合约赛季。", status_code=409, retryable=False)
    crisis = crisis_archive_inputs() if settings["crisis"] else {}
    if crisis:
        names.update(crisis_member_names(stock.index))
    rogue = rogue_repair_input(stock.manifest_bytes, stock.raw_index, enabled=settings["rogueRepair"])
    graph = read_resource_index(stock.raw_index)
    startup_progress.tick()
    portrait_hub = _portrait_input(sources, stock, graph)
    gift_hub, gift_reason = _gift_input(sources, stock, graph)
    shop_name, shop_input, shop_reason = _shop_input(sources, stock, names)
    members = {name: sources.input_for_member(stock, name) for name in _ticked(sorted(names))}
    history_remotes = history_remote_inputs(window) if window is not None else {}
    covers = load_cover_store() if home_bundle_definitions() else CoverInputs()
    startup_progress.tick()
    return _BuildPlan(window, members, histories, history_remotes, catalog, pool_ids, inertia_name, inertia_input,
                      rogue_month_name, rogue_month_input, crisis, rogue, graph, portrait_hub, gift_hub, gift_reason,
                      shop_name, shop_input, shop_reason, covers, donor_input() if covers.usable else None)


async def _try_optional(sources, asset, progress, *, allow_network=False, degraded=None):
    events = [] if progress is not None else None
    if allow_network and progress is not None:
        progress.resources((asset,))
    try:
        callback = progress.resource if allow_network and progress is not None else events.append if events is not None else None
        acquired = await sources.acquire(asset, allow_network=allow_network, on_progress=callback)
    except OPTIONAL_INPUT_ERRORS as error:
        if degraded is not None and isinstance(error, ResourceUnavailable) and sources.online_bootstrap:
            degraded.append(str(error))
        return None, str(error)
    if progress is not None and not allow_network:
        progress.resources((asset,))
        for event in events:
            progress.resource(event)
    return acquired, None


async def _acquire_inputs(sources, plan, allow_network, progress, degraded):
    acquired = {}
    required = [*plan.stock_members.values(), *plan.crisis.values()]
    if plan.rogue is not None:
        required.append(plan.rogue)
    for history in plan.histories:
        alternative = history.local_alternative
        if alternative is not None:
            if alternative not in acquired:
                found, _ = await _try_optional(sources, alternative, progress)
                if found is not None:
                    acquired[alternative] = found
            if alternative in acquired:
                continue
        required.append(history.required)
    required = tuple(dict.fromkeys(required))
    if progress is not None:
        progress.resources((*required, *plan.history_remotes.values()))
    callback = progress.resource if progress is not None else None
    for asset in required:
        if asset not in acquired:
            acquired[asset] = await sources.acquire(asset, allow_network=allow_network, on_progress=callback)

    remote_files = {}
    remotes = tuple(plan.history_remotes.items())
    for offset in range(0, len(remotes), 4):
        batch = remotes[offset:offset + 4]
        outcomes = await asyncio.gather(*(
            sources.acquire(asset, allow_network=allow_network, on_progress=callback) for _, asset in batch
        ), return_exceptions=True)
        for (name, _), result in zip(batch, outcomes, strict=True):
            if isinstance(result, BaseException):
                raise result
            remote_files[name] = result.path

    gift_reason = plan.gift_reason
    if plan.gift_hub is not None:
        _, asset = plan.gift_hub
        if asset not in acquired:
            gift, _ = await _try_optional(
                sources, asset, progress, allow_network=allow_network, degraded=degraded,
            )
            if gift is None:
                gift_reason = "本机没有已验证的装扮礼包封面索引。"
            else:
                acquired[asset] = gift
    shop_reason = plan.shop_reason
    if plan.shop_input is not None:
        shop, _ = await _try_optional(
            sources, plan.shop_input, progress, allow_network=allow_network, degraded=degraded,
        )
        if shop is None:
            shop_reason = "本机没有已验证的客户端商店表。"
        else:
            acquired[plan.shop_input] = shop
    if plan.inertia_input is not None:
        member, reason = await _try_optional(
            sources, plan.inertia_input, progress, allow_network=allow_network,
        )
        if member is None:
            log_off("inertia-headhunting", reason)
            if sources.online_bootstrap:
                degraded.append(reason)
        else:
            acquired[plan.inertia_input] = member
    if plan.rogue_month_input is not None:
        member, reason = await _try_optional(
            sources, plan.rogue_month_input, progress, allow_network=allow_network,
        )
        if member is None:
            log_off("inertia-roguelike", reason)
            if sources.online_bootstrap:
                degraded.append(reason)
        else:
            acquired[plan.rogue_month_input] = member
    donor_reason = None
    if plan.donor is not None and plan.donor not in acquired:
        donor, _ = await _try_optional(
            sources, plan.donor, progress, allow_network=allow_network, degraded=degraded,
        )
        if donor is None:
            donor_reason = DONOR_MISSING_REASON
        else:
            acquired[plan.donor] = donor
    if plan.portrait_hub is not None:
        _, asset = plan.portrait_hub
        if asset not in acquired:
            member, reason = await _try_optional(sources, asset, progress, allow_network=allow_network)
            if member is None:
                degraded.append(reason)
                record_warning(SHOP_PORTRAIT_PATCH, f"无法取得时装商店缩图索引：{reason}")
            else:
                acquired[asset] = member
    return acquired, remote_files, gift_reason, shop_reason, donor_reason


def _read_object(acquired):
    data = acquired.path.read_bytes()
    if len(data) != acquired.ref.size:
        raise InvalidResource("已验证的补丁输入在编译前发生变化。")
    return data


def _projected_index(graph, patches):
    changes = {}
    for patch in _order_patches(patches):
        for operation in patch.operations:
            if isinstance(operation, AddressEdit):
                _claim(changes, operation.address, patch.id, operation)
    if not changes:
        return graph
    addresses = graph.addresses.copy()
    _apply_routes(addresses, changes)
    return replace(graph, addresses=addresses)


def _cover_inputs(plan, acquired, donor_reason):
    covers = plan.covers
    if not covers.usable:
        return covers
    if plan.donor not in acquired:
        return covers.refused(donor_reason or DONOR_MISSING_REASON)
    try:
        return covers.with_donor(cover_donor_member(_read_object(acquired[plan.donor])))
    except OPTIONAL_INPUT_ERRORS as error:
        return covers.refused(str(error))


def _cosmetic_result(sources, stock, plan, patches, acquired, members, gift_reason, shop_reason, donor_reason):
    definitions = home_bundle_definitions()
    if not definitions:
        return Cosmetics([], {}, {}, None, None, {}, None)
    covers = _cover_inputs(plan, acquired, donor_reason)
    index, hub = plan.graph, gift_reason is None and plan.gift_hub is not None
    shop_name = plan.shop_name if shop_reason is None else None
    try:
        if shop_name is not None and shop_name not in members:
            members[shop_name] = sources.read_member(stock, shop_name, acquired[plan.shop_input])
    except OPTIONAL_INPUT_ERRORS as error:
        shop_name, shop_reason = None, str(error)
    if hub:
        name, asset = plan.gift_hub
        index = _projected_index(plan.graph, patches)
        try:
            if cosmetic_hub_name(index) != name:
                raise ResourcePatchError("候选版本的礼包封面索引没有已验证的编译输入。")
            if name not in members:
                members[name] = sources.read_member(stock, name, acquired[asset])
        except OPTIONAL_INPUT_ERRORS as error:
            gift_reason, hub = str(error), False

    def build(with_hub):
        return cosmetic_patches(
            index, members.__getitem__, hub=with_hub, shop_name=shop_name, shop_reason=shop_reason, covers=covers,
        )

    if hub:
        try:
            return build(True)
        except OPTIONAL_INPUT_ERRORS as error:
            gift_reason = str(error)
    reason = gift_reason or "当前资源索引缺少装扮礼包封面。"
    return build(False)._replace(covers={}, reasons={HOME_BUNDLE_PREFIX + item["id"]: reason for item in definitions})


def _portrait_patch(sources, stock, plan, acquired, members, patches):
    if plan.portrait_hub is None:
        return None
    name, asset = plan.portrait_hub
    if asset not in acquired:
        return None
    try:
        index = _projected_index(plan.graph, patches)
        if shop_portrait_hub_name(index) != name:
            raise ResourcePatchError("候选版本的时装商店缩图索引没有已验证的编译输入。")
        member = sources.read_member(stock, name, acquired[asset])
        patch, unresolved = shop_portrait_patch(index, name, member)
    except OPTIONAL_INPUT_ERRORS as error:
        record_warning(SHOP_PORTRAIT_PATCH, str(error))
        return None
    if unresolved:
        record_warning(SHOP_PORTRAIT_PATCH, "时装缩图没有可用资源：" + "、".join(unresolved))
    if patch is not None:
        members[name] = member
    return patch


def _patches(sources, stock, settings, plan, acquired, remote_files, gift_reason, shop_reason, donor_reason, degraded):
    members = {
        name: sources.read_member(stock, name, acquired[asset]) for name, asset in _ticked(plan.stock_members.items())
    }
    if plan.inertia_input is not None and plan.inertia_input in acquired:
        try:
            members[plan.inertia_name] = sources.read_member(stock, plan.inertia_name, acquired[plan.inertia_input])
        except OPTIONAL_INPUT_ERRORS as error:
            reason = str(error)
            log_off("inertia-headhunting", reason)
            if sources.online_bootstrap:
                degraded.append(reason)
    rogue_month, rogue_month_inertia = None, {}
    if plan.rogue_month_input is not None and plan.rogue_month_input in acquired:
        name = plan.rogue_month_name
        try:
            members[name] = sources.read_member(stock, name, acquired[plan.rogue_month_input])
        except OPTIONAL_INPUT_ERRORS as error:
            reason = str(error)
            log_off("inertia-roguelike", reason)
            if sources.online_bootstrap:
                degraded.append(reason)
        else:
            rogue_month, rogue_month_inertia = rogue_month_patch(name, members[name])

    def read_history(asset):
        return _read_object(acquired[asset]) if asset in acquired else None

    gacha, inertia_pool_ids = gacha_patch_and_inertia(
        settings["gachaSchedule"], stock.manifest, stock.index, members.__getitem__, read_history,
        catalog=plan.gacha_catalog, graph=plan.graph, include_inertia=plan.inertia_name in members,
    )
    startup_progress.tick()
    weekly = weekly_patch(stock.index, members.__getitem__, enabled=settings["weeklySupply"])
    startup_progress.tick()
    history = build_history_patch(
        plan.window, stock.manifest_bytes, stock.raw_index, members.__getitem__, remote_files=remote_files,
    ) if plan.window is not None else None
    startup_progress.tick()
    crisis = crisis_patch(
        stock.index, members.__getitem__, lambda name: _read_object(acquired[plan.crisis[name]]),
    ) if settings["crisis"] else None
    rogue = rogue_repair_patch(
        stock.manifest_bytes, stock.raw_index, lambda asset: _read_object(acquired[asset]), enabled=settings["rogueRepair"],
    )
    startup_progress.tick()
    for key, patch in (("gachaSchedule", gacha), ("weeklySupply", weekly), ("sideStoryReopen", history),
                       ("crisis", crisis), ("rogueRepair", rogue)):
        if settings[key] and patch is None:
            raise ResourceJobFailure(f"请求的补丁 {key} 无法应用到当前资源。", status_code=409, retryable=False)

    growth_cost = parse_growth_setting(settings["growthCost"])
    growth, growth_reason = growth_cost_patch(stock.index, members.__getitem__, growth_cost)
    if growth_reason is not None:
        record_warning(GROWTH_PATCH, growth_reason)
    patches = [patch for patch in (gacha, weekly, history, crisis, rogue, rogue_month, growth) if patch is not None]
    startup_progress.tick()
    cosmetic = _cosmetic_result(
        sources, stock, plan, patches, acquired, members, gift_reason, shop_reason, donor_reason,
    )
    patches.extend(cosmetic.patches)
    if portraits := _portrait_patch(sources, stock, plan, acquired, members, patches):
        patches.append(portraits)
    effective = dict(settings, activeCrisisSeason=opening_crisis_assets.SEASON if crisis is not None else None,
                     cosmeticCovers=cosmetic.covers, cosmeticReasons=cosmetic.reasons, cosmeticTab=cosmetic.tab,
                     cosmeticTabReason=cosmetic.tab_reason, cosmeticCoverReasons=cosmetic.cover_reasons,
                     cosmeticCoverState=cosmetic.cover_state, gachaPoolIds=plan.pool_ids,
                     gachaInertiaPoolIds=list(inertia_pool_ids), roguelikeMonthInertia=rogue_month_inertia,
                     growthCostEffective=growth_cost is not None and growth_reason is None,
                     growthCostReason=growth_reason)
    return patches, members, effective


def _build_identity(stock, patches, members, compilers):
    field_names = {edit.bundle for patch in patches for edit in patch.operations if isinstance(edit, FieldEdit)}
    digests = {name: sha256(members[name]).hexdigest() for name in field_names}
    key = composition_key(stock.manifest_bytes, stock.raw_index, patches, compilers=compilers, field_member_digests=digests)
    return key, digests


async def build_resource_candidate(publications, sources, settings, *, allow_network=False, progress=None) -> ApplyResources:
    """Prepare a verified candidate and its derived settings without changing the active publication."""
    requested, window = _requested_settings(settings)
    if progress is not None:
        progress.phase("checking")
    callback = progress.resource if progress is not None else None
    stock = await sources.load_stock(allow_network=allow_network, on_progress=callback)
    plan = await run_file_operation(_plan_build, sources, stock, requested, window)
    degraded = []
    acquired, remote_files, gift_reason, shop_reason, donor_reason = await _acquire_inputs(
        sources, plan, allow_network, progress, degraded,
    )

    if progress is not None:
        progress.phase("compiling")
    patches, members, effective = await run_file_operation(
        _patches, sources, stock, requested, plan, acquired, remote_files, gift_reason, shop_reason, donor_reason, degraded,
    )
    fingerprint = None if degraded else await run_file_operation(resource_generator_fingerprint.generator_fingerprint)
    effective["generatorFingerprint"] = fingerprint
    compilers = {
        **field_compilers(), **hub_compilers(), **cosmetic_compilers(),
        ACTIVITY_ASSET_MAP: ACTIVITY_ASSET_MAP_COMPILER, SHOP_PORTRAIT_PATCH: PORTRAIT_COMPILER,
    }
    key, digests = await run_file_operation(_build_identity, stock, patches, members, compilers)
    cached = await run_file_operation(publications.cached_build, key)
    if cached is not None:
        if progress is not None:
            progress.phase("verifying")
        return ApplyResources(cached, effective)

    candidate = await run_file_operation(
        compose, stock.manifest_bytes, stock.raw_index, patches, read_member=members.__getitem__,
        compilers=compilers, field_member_digests=digests, on_compile=progress.compile if progress is not None else None,
    )
    if progress is not None:
        progress.phase("verifying")
    return ApplyResources(await publications.prepare(candidate), effective)
