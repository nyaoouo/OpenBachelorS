import asyncio
from collections.abc import Mapping
from dataclasses import dataclass, replace
from hashlib import sha256
import json
from types import MappingProxyType

from .. import features
from ..crisis_v2 import rune_icon
from ..features.base import BuildInputs
from ..gacha import schedule as gacha_schedule
from . import garrison, history_level_reexport, generator_fingerprint, local_operator, retained_topic
from ..util import startup_progress
from ..char_build.upgrade_cost import growth_setting_value, parse_growth_setting
from ..shop.home_bundles import HOME_BUNDLE_PREFIX, home_bundle_definitions
from ..side_story.reopen import ReopenWindow, build_reopen_window, reopen_successor
from .inputs import AssetInput, InvalidResource, ResourceUnavailable, run_file_operation
from .gacha_bundle import forget_blocks
from .garrison_table import filled
from .jobs import ApplyResources, ResourceJobFailure
from .patch import (
    AddressEdit, FieldEdit, ResourcePatchError, _apply_routes, _claim, _order_patches, compose, composition_key,
)
from .patch_cosmetic_covers import donor_input
from .patch_campaign import campaign_time_patch
from .patch_cosmetics import (
    DONOR_MISSING_REASON, Cosmetics, CoverInputs, cosmetic_compilers, cosmetic_hub_name, cosmetic_patches, cover_donor_member,
    load_cover_store,
)
from .patch_crisis import (
    RUNE_HUB, acquire_season_art, acquired_seasons, crisis_member_names, crisis_patch, icon_archive_input, icon_patch,
    season_art_inputs,
)
from .patch_fields import field_compilers
from .patch_gacha import HistoryInput, gacha_inputs, gacha_patch_and_inertia, inertia_member_name, supported_local_pools
from .patch_growth import PATCH_ID as GROWTH_PATCH, growth_cost_patch, growth_member_names
from .patch_history import (
    ACTIVITY_ASSET_MAP, ACTIVITY_ASSET_MAP_COMPILER, build_history_patch, check_history_entry, checked_history_members,
    history_remote_inputs,
)
from .patch_hub import hub_compilers
from .patch_index import ResourceIndex, read_resource_index
from .patch_rogue import rogue_repair_input, rogue_repair_patch
from .patch_rogue_month import rogue_month_member_name, rogue_month_patch
from .patch_shop_portraits import (
    PATCH_ID as SHOP_PORTRAIT_PATCH, PORTRAIT_COMPILER, hub_name as shop_portrait_hub_name, shop_portrait_patch,
)
from .patch_tables import table_compilers
from .patch_weekly import weekly_patch
from .publications import BUILT_IN_EFFECTIVE_KEYS, json_bytes
from .state import record_warning
from .stock_base import StockError, log_off, log_unsupported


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
    campaign_input: tuple[str, AssetInput] | None
    crisis: dict[str, AssetInput]
    icons: dict[str, AssetInput] | None
    rogue: AssetInput | None
    graph: ResourceIndex
    garrison: garrison.Repair | None
    topics: tuple[list[retained_topic.Plan], dict]
    operator: local_operator.Repair | None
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


def _active_features(settings):
    return [f for f in features.FEATURES if f.setting is not None and settings[f.setting.key] != f.setting.default]


class _GatedEffective(Mapping):
    """A feature's effective view, readable only after the history patch has run its member edits."""

    def __init__(self, feature_id, view):
        self._feature_id, self._view, self._open = feature_id, view, False

    def open(self):
        self._open = True

    def _read(self):
        if not self._open:
            raise RuntimeError(f"Feature {self._feature_id!r} effective keys were read before the history patch ran")
        return self._view

    def __getitem__(self, key):
        return self._read()[key]

    def __iter__(self):
        return iter(self._read())

    def __len__(self):
        return len(self._read())


def _check_built_in_effective(keys):
    if unlisted := sorted(set(keys) - BUILT_IN_EFFECTIVE_KEYS):
        raise RuntimeError(f"Hub effective keys missing from BUILT_IN_EFFECTIVE_KEYS: {unlisted}")


def _requested_settings(settings):
    if not isinstance(settings, dict):
        raise ResourceJobFailure("资源设置必须是对象。", status_code=422, retryable=False)
    try:
        copied = json.loads(json_bytes(settings))
    except (TypeError, ValueError) as error:
        raise ResourceJobFailure("资源设置包含无法保存的值。", status_code=422, retryable=False) from error

    copied.pop("garrisonArchives", None)
    copied.pop("garrisonMissing", None)
    copied.pop("garrisonInstalled", None)
    copied.pop("garrisonChosen", None)
    copied.pop("sideStoryReopenReason", None)
    copied.pop("customOperatorReason", None)
    copied.pop("customOperatorIds", None)
    copied.pop("customOperatorFiles", None)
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

    for feature in features.FEATURES:
        setting = feature.setting
        if setting is None:
            continue
        try:
            copied[setting.key] = setting.normalize(copied.setdefault(setting.key, setting.default))
        except ValueError as error:
            raise ResourceJobFailure(str(error), status_code=422, retryable=False) from error
        # Effective feature metadata describes the new candidate, not the active input publication.
        for key in tuple(copied):
            if key != setting.key and key.startswith(setting.key):
                del copied[key]

    activity = copied.setdefault("sideStoryReopen", None)
    if activity is None:
        return copied, None
    if not isinstance(activity, dict) or not isinstance(activity.get("activityId"), str):
        raise ResourceJobFailure("需要活动 ID 和有效的战斗结束时间。", status_code=422, retryable=False)
    if reopen_successor(activity["activityId"]):
        copied["sideStoryReopen"] = None
        return copied, None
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


def _plan_build(sources, stock, settings, window, graph, history_members):
    schedule = settings["gachaSchedule"]
    catalog = gacha_schedule.carried_history_catalog()
    pool_ids = sorted(
        pool for pool in gacha_schedule.table_pool_ids()
        if pool.lower() in stock.manifest.banners or gacha_schedule.has_shared_view(pool) or pool in catalog
    )
    pool_ids.extend(supported_local_pools(stock.index))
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
    campaign_input = None
    try:
        name = stock.index.locate("campaign")
        campaign_input = name, sources.input_for_member(stock, name)
    except OPTIONAL_INPUT_ERRORS as error:
        log_off("inertia-annihilation", str(error))
    startup_progress.tick()
    if settings["weeklySupply"]:
        names.add(stock.index.locate("stage"))
    if settings["growthCost"] is not None:
        try:
            names.update(growth_member_names(stock.index))
        except StockError:
            pass
    names.update(history_members)
    crisis = season_art_inputs() if settings["crisis"] else {}
    if settings["crisis"] and not crisis:
        raise ResourceJobFailure("当前客户端没有受支持的危机合约赛季。", status_code=409, retryable=False)
    if crisis:
        names.update(crisis_member_names(stock.index))
    icons = None
    if rune_icon.requested():
        try:
            hub = stock.index.by_logical(RUNE_HUB)
            icons = {hub: sources.input_for_member(stock, hub), rune_icon.archive()["member"]: icon_archive_input()}
        except OPTIONAL_INPUT_ERRORS as error:
            log_off("crisis-rune-icon", str(error))
            icons = {}
    rogue = rogue_repair_input(stock.manifest_bytes, stock.raw_index, enabled=settings["rogueRepair"])
    filling = tuple(dict.fromkeys(
        kind for feature in _active_features(settings) if feature.client_tables is not None
        for kind in feature.client_tables(settings)
    ))
    repair = garrison.plan(stock, sources, graph, window, settings.get("garrisonEditions"), filling)
    topics = retained_topic.plan(stock, sources, graph, settings)
    operator = local_operator.plan(stock, sources, graph, settings)
    inputs = BuildInputs(MappingProxyType(settings), stock, graph)
    for feature in _active_features(settings):
        if feature.stock_members is not None:
            names.update(feature.stock_members(inputs))
    startup_progress.tick()
    portrait_hub = _portrait_input(sources, stock, graph)
    gift_hub, gift_reason = _gift_input(sources, stock, graph)
    shop_name, shop_input, shop_reason = _shop_input(sources, stock, names)
    members = {name: sources.input_for_member(stock, name) for name in _ticked(sorted(names))}
    history_remotes = history_remote_inputs(window) if window is not None else {}
    for feature in _active_features(settings):
        if feature.remote_inputs is not None:
            history_remotes.update(feature.remote_inputs())
    covers = load_cover_store() if home_bundle_definitions() else CoverInputs()
    startup_progress.tick()
    return _BuildPlan(window, members, histories, history_remotes, catalog, pool_ids, inertia_name, inertia_input,
                      rogue_month_name, rogue_month_input, campaign_input, crisis, icons, rogue, graph, repair, topics, operator,
                      portrait_hub,
                      gift_hub, gift_reason, shop_name, shop_input, shop_reason, covers,
                      donor_input() if covers.usable else None)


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


async def _acquire_inputs(sources, plan, allow_network, progress, degraded, refresh_icons, acquired):
    required = [*plan.stock_members.values()]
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

    acquired.update(await acquire_season_art(plan.crisis, lambda asset: _try_optional(
        sources, asset, progress, allow_network=allow_network, degraded=degraded,
    )))
    if plan.icons:
        acquired.update(await acquire_season_art({"crisis-rune-icon": plan.icons}, lambda asset: _try_optional(
            sources, asset, progress, allow_network=allow_network or refresh_icons, degraded=degraded,
        )))

    if plan.garrison:
        network = allow_network or refresh_icons and plan.garrison.chosen
        for name, asset in {**plan.garrison.inputs, **plan.garrison.archives}.items():
            if asset in acquired:
                continue
            local = garrison.record()["bundles"].get(name, {}).get("localOnly")
            result, reason = await _try_optional(
                sources, asset, progress, allow_network=network and not local,
            )
            if result is None:
                if name in plan.garrison.event_tables:
                    log_unsupported("activity-reopen:assets", f"重开活动无法补回 {name}：{reason}")
                else:
                    log_off("garrison:assets", f"卫戍协议无法补回 {name}：{reason}")
            else:
                acquired[asset] = result

    for topic in plan.topics[0]:
        missing = [asset for asset in topic.assets() if asset not in acquired]
        for offset in range(0, len(missing), 4):
            batch = missing[offset:offset + 4]
            results = await asyncio.gather(*(
                _try_optional(sources, asset, progress, allow_network=allow_network) for asset in batch
            ))
            acquired.update((asset, found) for asset, (found, _) in zip(batch, results, strict=True) if found is not None)

    if plan.operator:
        for asset in plan.operator.inputs.values():
            if asset not in acquired:
                found, _ = await _try_optional(
                    sources, asset, progress, allow_network=allow_network, degraded=degraded,
                )
                if found is not None:
                    acquired[asset] = found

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
    for item, asset in (
        ("inertia-roguelike", plan.rogue_month_input),
        ("inertia-annihilation", plan.campaign_input[1] if plan.campaign_input else None),
    ):
        if asset is None or asset in acquired:
            continue
        member, reason = await _try_optional(
            sources, asset, progress, allow_network=allow_network,
        )
        if member is None:
            log_off(item, reason)
            if sources.online_bootstrap:
                degraded.append(reason)
        else:
            acquired[asset] = member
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

    campaign, campaign_inertia = None, []
    if plan.campaign_input and plan.campaign_input[1] in acquired:
        name, asset = plan.campaign_input
        try:
            members[name] = sources.read_member(stock, name, acquired[asset])
            campaign, campaign_inertia = campaign_time_patch(name, members[name])
        except OPTIONAL_INPUT_ERRORS as error:
            log_off("inertia-annihilation", str(error))
            if sources.online_bootstrap:
                degraded.append(str(error))

    def read_history(asset):
        return _read_object(acquired[asset]) if asset in acquired else None

    gacha, inertia_pool_ids = gacha_patch_and_inertia(
        settings["gachaSchedule"], stock.manifest, stock.index, members.__getitem__, read_history,
        catalog=plan.gacha_catalog, graph=plan.graph, include_inertia=plan.inertia_name in members,
    )
    startup_progress.tick()
    weekly = weekly_patch(stock.index, members.__getitem__, enabled=settings["weeklySupply"])
    startup_progress.tick()
    inputs = BuildInputs(MappingProxyType(settings), stock, plan.graph, remote_files)
    feature_builds = []
    gates = []
    for feature in _active_features(settings):
        if feature.build is not None:
            built = feature.build(inputs, members.__getitem__)
            gates.append(_GatedEffective(feature.id, built.effective))
            feature_builds.append((feature, replace(built, effective=gates[-1])))
    history = build_history_patch(
        plan.window, stock.manifest_bytes, stock.raw_index, members.__getitem__, remote_files=remote_files,
        defer_windows=plan.garrison.event_tables if plan.garrison else (),
        member_edits=(
            history_level_reexport.member_edit(plan.window.activity_id),
            *(built.history_member_edit for _, built in feature_builds if built.history_member_edit is not None),
        ),
    ) if plan.window is not None else None
    for gate in gates:
        gate.open()
    startup_progress.tick()
    seasons, crisis_art = acquired_seasons(plan.crisis, acquired)
    crisis = crisis_patch(
        stock.index, members.__getitem__, lambda name: _read_object(acquired[crisis_art[name]]), seasons,
    ) if settings["crisis"] else None
    rogue = rogue_repair_patch(
        stock.manifest_bytes, stock.raw_index, lambda asset: _read_object(acquired[asset]), enabled=settings["rogueRepair"],
    )
    startup_progress.tick()
    for key, patch in (("gachaSchedule", gacha), ("weeklySupply", weekly), ("sideStoryReopen", history),
                       ("rogueRepair", rogue)):
        if settings[key] and patch is None:
            raise ResourceJobFailure(f"请求的补丁 {key} 无法应用到当前资源。", status_code=409, retryable=False)

    growth_cost = parse_growth_setting(settings["growthCost"])
    growth, growth_reason = growth_cost_patch(stock.index, members.__getitem__, growth_cost)
    if growth_reason is not None:
        record_warning(GROWTH_PATCH, growth_reason)
    patches = [patch for patch in (gacha, weekly, history, crisis, rogue, rogue_month, campaign, growth) if patch is not None]
    icons = plan.icons and all(asset in acquired for asset in plan.icons.values())
    if icons:
        hub = stock.index.by_logical(RUNE_HUB)
        members[hub] = sources.read_member(stock, hub, acquired[plan.icons[hub]])
        patches.append(icon_patch(hub, _read_object(acquired[icon_archive_input()])))
    patches.extend(built.patch for _, built in feature_builds if built.patch is not None)
    startup_progress.tick()
    cosmetic = _cosmetic_result(
        sources, stock, plan, patches, acquired, members, gift_reason, shop_reason, donor_reason,
    )
    patches.extend(cosmetic.patches)
    if portraits := _portrait_patch(sources, stock, plan, acquired, members, patches):
        patches.append(portraits)
    added = dict(activeCrisisSeason=[season.id for season in seasons] if crisis is not None else None,
                 cosmeticCovers=cosmetic.covers, cosmeticReasons=cosmetic.reasons, cosmeticTab=cosmetic.tab,
                 cosmeticTabReason=cosmetic.tab_reason, cosmeticCoverReasons=cosmetic.cover_reasons,
                 cosmeticCoverState=cosmetic.cover_state, gachaPoolIds=plan.pool_ids,
                 gachaInertiaPoolIds=list(inertia_pool_ids), roguelikeMonthInertia=rogue_month_inertia,
                 campaignInertia=campaign_inertia,
                 growthCostEffective=growth_cost is not None and growth_reason is None,
                 growthCostReason=growth_reason,
                 classicIcons=None if plan.icons is None else bool(icons) and rune_icon.archive()["hash"],
                 filledTables=None)
    rows = {}
    for _, built in feature_builds:
        for kind, part in built.client_rows.items():
            rows[kind] = filled(part, rows.get(kind, {}))
    added.update(garrison.append(
        patches, plan.garrison, stock, sources, acquired, members, _read_object, plan.window, rows,
    ))
    topics, topic_reasons = plan.topics
    topic_reasons = topic_reasons | retained_topic.append(patches, topics, stock, sources, acquired, members)
    for name in added.get("garrisonMissing", ()):
        if not garrison.record()["bundles"].get(name, {}).get("localOnly"):
            degraded.append(name)
    added.update(local_operator.append(patches, plan.operator, stock, sources, acquired, members,
                                       growth_cost if growth_reason is None else None))
    _check_built_in_effective(added)
    effective = dict(settings, **added, **{key + "Missing": reason for key, reason in topic_reasons.items()})
    feature_compilers = {}
    for feature, built in feature_builds:
        reported = dict(built.effective)
        if foreign := [key for key in reported if not key.startswith(feature.setting.key)]:
            raise RuntimeError(f"Feature {feature.id!r} reports effective keys outside its setting: {foreign}")
        effective.update(reported)
        feature_compilers.update(built.compilers)
    return patches, members, effective, feature_compilers


def _build_identity(stock, patches, members, compilers):
    field_names = {edit.bundle for patch in patches for edit in patch.operations if isinstance(edit, FieldEdit)}
    digests = {name: sha256(members[name]).hexdigest() for name in field_names}
    key = composition_key(stock.manifest_bytes, stock.raw_index, patches, compilers=compilers, field_member_digests=digests)
    return key, digests


async def build_resource_candidate(
    publications, sources, settings, *, allow_network=False, progress=None, refresh_icons=False,
) -> ApplyResources:
    """Prepare a verified candidate and its derived settings without changing the active publication."""
    try:
        return await _build_candidate(publications, sources, settings, allow_network, progress, refresh_icons)
    finally:
        forget_blocks()
        read_resource_index.cache_clear()


async def _build_candidate(publications, sources, settings, allow_network, progress, refresh_icons):
    requested, window = _requested_settings(settings)
    if progress is not None:
        progress.phase("checking")
    callback = progress.resource if progress is not None else None
    stock = await sources.load_stock(allow_network=allow_network, on_progress=callback)
    graph = await run_file_operation(read_resource_index, stock.raw_index)
    acquired, history_members, reason = {}, (), None
    if window is not None:
        try:
            history_members, hub = await run_file_operation(checked_history_members, window, stock, graph)
            if hub:
                asset = sources.input_for_member(stock, hub)
                if progress is not None:
                    progress.resources((asset,))
                acquired[asset] = await sources.acquire(asset, allow_network=allow_network, on_progress=callback)
                member = await run_file_operation(sources.read_member, stock, hub, acquired[asset])
                await run_file_operation(check_history_entry, window.activity_id, member, graph)
        except StockError as error:
            reason = f"活动 {window.activity_id} 暂停重开：{error}"
            log_off(f"activity-reopen:{window.activity_id}", reason)
            requested["sideStoryReopen"] = None
            window, history_members = None, ()
    plan = await run_file_operation(_plan_build, sources, stock, requested, window, graph, history_members)
    degraded = []
    acquired, remote_files, gift_reason, shop_reason, donor_reason = await _acquire_inputs(
        sources, plan, allow_network, progress, degraded, refresh_icons, acquired,
    )

    if progress is not None:
        progress.phase("compiling")
    patches, members, effective, feature_compilers = await run_file_operation(
        _patches, sources, stock, requested, plan, acquired, remote_files, gift_reason, shop_reason, donor_reason, degraded,
    )
    fingerprint = None if degraded else await run_file_operation(generator_fingerprint.generator_fingerprint)
    effective["generatorFingerprint"] = generator_fingerprint.with_operators(fingerprint, settings)
    # Retain a displaced choice for later tables, but build every patch without it.
    effective["sideStoryReopen"] = settings.get("sideStoryReopen")
    if reason:
        effective["sideStoryReopenReason"] = reason
    compilers = {
        **field_compilers(), **hub_compilers(), **cosmetic_compilers(), **table_compilers(),
        ACTIVITY_ASSET_MAP: ACTIVITY_ASSET_MAP_COMPILER, SHOP_PORTRAIT_PATCH: PORTRAIT_COMPILER,
    }
    if clash := compilers.keys() & feature_compilers.keys():
        raise RuntimeError(f"Feature compiler ids collide with built-in ones: {sorted(clash)}")
    compilers.update(feature_compilers)
    key, digests = await run_file_operation(_build_identity, stock, patches, members, compilers)
    cached = await run_file_operation(publications.cached_build, key)
    if cached is not None:
        if progress is not None:
            progress.phase("verifying")
        return ApplyResources(cached, effective)

    candidate = await run_file_operation(
        compose, stock.manifest_bytes, stock.raw_index, patches, parsed_index=plan.graph, read_member=members.__getitem__,
        compilers=compilers, field_member_digests=digests, on_compile=progress.compile if progress is not None else None,
    )
    if progress is not None:
        progress.phase("verifying")
    return ApplyResources(await publications.prepare(candidate), effective)
