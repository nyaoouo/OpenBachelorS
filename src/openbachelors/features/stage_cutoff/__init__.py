from collections.abc import Iterator, Mapping
import json
import logging
from pathlib import Path

from pydantic import BaseModel, ConfigDict, StrictBool

from ...const.filepath import RETRO_TABLE, STAGE_TABLE
from ...util.resource_patch import FieldEdit, Patch, ResourcePatchError
from ...util.resource_runtime_state import active_resources, resource_runtime
from ...util.runtime_assets import SIDE_STORY_RESOURCES
from ..base import BuildInputs, Feature, FeatureBuild, SettingSpec
from . import level_runes, resolver
from .descriptions import description_edits, retro_description_edits

KEY = "stageOperatorCutoff"
SCOPE = PATCH_ID = "stage-operator-cutoff"
EFFECTIVE, REASON, SKIPPED, DIGEST, COUNTS = (KEY + name for name in ("Effective", "Reason", "Skipped", "Digest", "Counts"))
NOT_A_SWITCH = "资源设置 stageOperatorCutoff 必须是开关。"
NOTHING = "没有可写入时代限制的关卡"
PENDING = "已设置，重建资源后生效"
UNKNOWN_OPERATORS = "暂不限制，待补上线时间"
ZERO_COUNTS = {"stages": 0, "levels": 0, "descriptions": 0, "skippedLevels": 0, "unresolvedStages": 0, "unknownOperators": 0}
EXAMPLES = 3
logger = logging.getLogger(__name__)
_logged = set()
_digest_warned = set()
_persisted = {"signature": None, "effective": False}
_examples = {"digest": None, "stages": ()}


class StageCutoffInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: StrictBool


def _normalize(value):
    if type(value) is not bool:
        raise ValueError(NOT_A_SWITCH)
    return value


def _log_once(label, error):
    if label not in _logged:
        _logged.add(label)
        logger.error("Stage operator cutoff: %s", label, exc_info=error)


def _reopen_id(settings):
    reopen = settings.get("sideStoryReopen") if isinstance(settings, Mapping) else None
    activity = reopen.get("activityId") if isinstance(reopen, Mapping) else None
    return activity if isinstance(activity, str) else None


def _pairs(rows):
    return [f"{key}={'|'.join(map(str, value)) if isinstance(value, tuple) else value}" for key, value in sorted(rows.items())]


def _log_plan_lists(plan):
    for label, rows in (
        ("unresolved stages", plan.unresolved), ("operators without a release row", plan.unknown_operators),
        ("stages with differing cutoffs", plan.conflicts), ("data problems", plan.data_problems),
    ):
        if rows:
            items = _pairs(rows) if isinstance(rows, Mapping) else sorted(rows)
            logger.info("Stage operator cutoff %s (%d): %s", label, len(rows), ", ".join(items))


def _delta_catalog(reopen):
    """The level bundle name and a lower-cased -> exact asset name map for a stored reopen, or None."""
    if reopen is None:
        return None
    try:
        entry = json.loads((SIDE_STORY_RESOURCES / "catalog.json").read_bytes())["activities"].get(reopen)
        if entry is None or (isinstance(entry, dict) and not entry.get("levels")):
            return None
        bundle, levels = entry["levelBundle"], {row["asset"].lower(): row["asset"] for row in entry["levels"]}
        if not isinstance(bundle, str):
            raise TypeError(f"levelBundle {bundle!r}")
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        _log_once(f"the stored level catalog for {reopen} is unreadable", error)
        return None
    return bundle, levels


def _split(plan, graph, catalog):
    """Excluded level keys by where they live: stock bundles, the stored reopen bundle, or nowhere."""
    stock, delta, absent = {}, {}, []
    for key in plan.excluded:
        route = graph.addresses.get(key)
        if catalog is not None and (asset := catalog[1].get(key.rpartition("/")[2])) is not None:
            delta[asset] = key
        elif route is not None and route.asset:
            stock.setdefault(route.bundle, {}).setdefault(route.asset, []).append(key)
        else:
            absent.append(key)
    return stock, delta, absent


def _stock_edits(plan, stock, read_member):
    edits, edited, skipped = [], set(), []
    for bundle, assets in sorted(stock.items()):
        reasons = level_runes.inspect(read_member(bundle), assets)
        for asset, keys in sorted(assets.items()):
            texts = {"|".join(plan.excluded[key]) for key in keys}
            if reasons[asset] is not None or len(texts) != 1:
                logger.info("Stage operator cutoff skips %s: %s", asset, reasons[asset] or "different lists")
                skipped.extend(keys)
                continue
            edits.append(FieldEdit(bundle, level_runes.COMPILER_ID, (asset,), None, texts.pop()))
            edited.update(keys)
    return edits, edited, skipped


def _description_edits(plan, restricted, inputs, read_member):
    names = {"stage": inputs.stock.index.locate("stage"), "retro": inputs.stock.index.locate("retro")}
    tables = {"stage": resolver.table_rows(STAGE_TABLE, "stages"), "retro": resolver.table_rows(RETRO_TABLE, "stageList")}
    edits, bad = [], {}
    for kind, name in names.items():
        texts = {}
        for stage_id in restricted:
            row = tables[kind].get(stage_id)
            if isinstance(row, Mapping):
                current = row.get("description") or ""
                line = resolver.description_line(plan.levels[plan.stages[stage_id].level_key])
                texts[stage_id] = (current, f"{current}\n{line}" if current else line)
        editor = retro_description_edits if kind == "retro" else description_edits
        found, problems = editor(name, read_member(name), texts)
        edits.extend(found)
        for stage_id, reason in problems.items():
            bad.setdefault(stage_id, reason)
    return edits, bad


class _Effective(Mapping):
    """The effective keys, read when the hub merges them, after the history patch has run its member edit."""

    def __init__(self, snapshot):
        self._snapshot = snapshot

    def __getitem__(self, key):
        return self._snapshot()[key]

    def __iter__(self) -> Iterator[str]:
        return iter(self._snapshot())

    def __len__(self):
        return len(self._snapshot())


def _stock_members(inputs: BuildInputs) -> tuple[str, ...]:
    reopen = _reopen_id(inputs.settings)
    plan = resolver.build_plan(reopen)
    stock, _, _ = _split(plan, inputs.graph, _delta_catalog(reopen))
    index = inputs.stock.index
    return (index.locate("stage"), index.locate("retro"), *sorted(stock))


def _build(inputs: BuildInputs, read_member) -> FeatureBuild:
    reopen = _reopen_id(inputs.settings)
    plan = resolver.build_plan(reopen)
    _log_plan_lists(plan)
    catalog = _delta_catalog(reopen)
    stock, delta, absent = _split(plan, inputs.graph, catalog)
    if absent:
        logger.info("Stage operator cutoff skips %d levels absent from the resource index: %s",
                    len(absent), ", ".join(sorted(absent)))
    level_edits, edited, skipped = _stock_edits(plan, stock, read_member)
    skipped = set(skipped) | set(absent)
    if not level_edits and not delta:
        raise ResourcePatchError(NOTHING)
    restricted = sorted(stage_id for stage_id, target in plan.stages.items()
                        if target.level_key in edited or target.level_key in delta.values())
    description_edits_, bad = _description_edits(plan, restricted, inputs, read_member)
    if bad:
        logger.info("Stage operator cutoff descriptions not edited: %s", dict(sorted(bad.items())))
    done, seen, reported = set(), set(), []

    def snapshot():
        final = edited | {delta[asset] for asset in done}
        missing = set(delta.values()) - final
        if not reported and (unseen := sorted(key for asset, key in delta.items() if asset not in seen)):
            reported.append(True)
            logger.info("Stage operator cutoff skips %d stored reopen levels the history patch did not pass on: %s",
                        len(unseen), ", ".join(unseen))
        lost = sorted(skipped | missing)
        stages = [stage_id for stage_id in restricted if plan.stages[stage_id].level_key in final]
        _examples.update(digest=plan.digest, stages=tuple(stage_id for stage_id in stages if stage_id in bad))
        counts = {
            "stages": len(stages), "levels": len(final), "descriptions": sum(stage_id not in bad for stage_id in stages),
            "skippedLevels": len(lost), "unresolvedStages": len(plan.unresolved),
            "unknownOperators": len(plan.unknown_operators),
        }
        return {
            EFFECTIVE: bool(final), REASON: None if final else NOTHING, SKIPPED: lost, DIGEST: plan.digest, COUNTS: counts,
        }

    def history_edit(destination, member):
        bundle = catalog[0]
        if destination not in (bundle, f"local/history/{reopen}/{bundle}"):
            return None
        seen.update(delta)
        reasons = level_runes.inspect(member, delta)
        present = {asset for asset, reason in reasons.items() if reason is None}
        for asset, reason in reasons.items():
            if reason is not None:
                logger.info("Stage operator cutoff skips %s: %s", asset, reason)
        output = level_runes.edit_member(member, {asset: "|".join(plan.excluded[delta[asset]]) for asset in sorted(present)})
        if output is not None:
            done.update(present)
        return output

    patch = Patch(PATCH_ID, (*level_edits, *description_edits_), parameters={"digest": plan.digest})
    return FeatureBuild(
        patch, {level_runes.COMPILER_ID: level_runes.compiler()}, _Effective(snapshot), history_edit if delta else None,
    )


def _inst_key(value):
    if type(value) is int or (isinstance(value, str) and value.isascii() and value.isdigit()):
        return str(value)
    return None


def _item(container, key):
    """container[key], or None; player data is a dict in tests and an OverlayJson in a session."""
    try:
        return container[key]
    except (KeyError, TypeError, IndexError):
        return None


def _squad_slots(request_json):
    squad = request_json.get("squad") if isinstance(request_json, Mapping) else None
    slots = squad.get("slots") if isinstance(squad, Mapping) else None
    return slots if isinstance(slots, list) else []


def _support_char_id(request_json):
    assist = request_json.get("assistFriend") if isinstance(request_json, Mapping) else None
    if not assist or not isinstance(assist, Mapping):
        return None
    slots, index = assist.get("assistCharList") or [], assist.get("assistSlotIndex", 0)
    if isinstance(slots, list) and isinstance(index, int) and 0 <= index < len(slots) and isinstance(slots[index], Mapping):
        return slots[index].get("charId")
    return None


def _start_error(player_data, stage_id, request_json):
    active = active_resources()
    if active is None or not isinstance(stage_id, str):
        return None
    if active.settings.get(KEY) is not True or active.settings.get(EFFECTIVE) is not True:
        return None
    plan = resolver.build_plan(_reopen_id(active.settings))
    published = active.settings.get(DIGEST)
    if plan.digest != published:
        if (plan.digest, published) not in _digest_warned:
            _digest_warned.add((plan.digest, published))
            logger.warning("Stage operator cutoff: the live plan (digest %s) differs from the published one (%s); the check "
                           "follows the published plan until the next rebuild", plan.digest, published)
        return None
    target = plan.stages.get(stage_id)
    skipped = active.settings.get(SKIPPED)
    if target is None or (isinstance(skipped, list) and target.level_key in skipped):
        return None
    cutoff = plan.levels[target.level_key]
    message = f"此关卡仅可使用 {resolver.cutoff_text(cutoff)} 前上线的干员。"
    chars = _item(_item(player_data, "troop"), "chars")
    for slot in _squad_slots(request_json):
        if slot is None:
            continue
        if not isinstance(slot, Mapping):
            return "编队数据无效。"
        key = _inst_key(slot.get("charInstId"))
        if key is None or _item(chars, key) is None:
            return "编队包含未持有的干员。"
    if not resolver.allowed(_support_char_id(request_json), cutoff):
        return message
    return None


def _battle_start_error(player_data, stage_id, request_json) -> str | None:
    try:
        return _start_error(player_data, stage_id, request_json)
    except ResourcePatchError as error:
        _log_once("the server check passes while its data is unreadable", error)
        return None


def _desired(runtime, active):
    from ...util.resource_publications import ResourcePublicationError

    try:
        return runtime.publications.draft(active).changes.get(KEY, active.settings.get(KEY)) is True
    except ResourcePublicationError as error:
        _log_once("the saved resource draft is unreadable", error)
        return active.settings.get(KEY) is True


def _count_rows(settings):
    counts = settings.get(COUNTS)
    counts = counts if isinstance(counts, Mapping) else ZERO_COUNTS
    skipped = settings.get(SKIPPED)
    rows = []

    def add(name, count, text, examples=(), state="off", code=None):
        if count > 0:
            shown = "、".join(list(examples)[:EXAMPLES])
            rows.append({"id": f"{SCOPE}:{name}", "state": state, "reason": f"{count} {text}" + (f"：{shown}" if shown else ""),
                         "code": code})

    add("levels", counts.get("skippedLevels", 0), "个关卡数据无法写入，已跳过",
        [key.rpartition("/")[2] for key in skipped] if isinstance(skipped, list) else ())
    undone = counts.get("stages", 0) - counts.get("descriptions", 0)
    shown = _examples["stages"] if _examples["digest"] == settings.get(DIGEST) else ()
    add("descriptions", undone, "个关卡的说明无法加注，详见日志", shown, "on", "warning")
    try:
        plan = resolver.build_plan(_reopen_id(settings))
    except ResourcePatchError as error:
        _log_once("the overlay cannot read its data", error)
        return rows
    add("stages", len(plan.unresolved), "个关卡未能确定截止时间，不受限制", sorted(plan.unresolved))
    if plan.unknown_operators:
        add("operators", len(plan.unknown_operators), f"名干员{UNKNOWN_OPERATORS}", plan.unknown_operators, "on")
    add("conflicts", len(plan.conflicts), "个关卡的截止时间不一致，取最晚者", sorted(plan.conflicts), "on", "warning")
    add("data", len(plan.data_problems), "条时代限制数据无法使用", sorted(plan.data_problems))
    return rows


def _overlay_items() -> list[dict]:
    runtime, active = resource_runtime(), active_resources()
    if runtime is None or active is None:
        return []
    on = active.settings.get(KEY) is True
    if not on and not _desired(runtime, active):
        return []
    effective = on and active.settings.get(EFFECTIVE) is True
    reason = None if effective else (active.settings.get(REASON) if on else PENDING)
    rows = [{"id": SCOPE, "state": "on" if effective else "off", "reason": reason}]
    return rows + (_count_rows(active.settings) if effective else [])


def _admin_view(desired: Mapping, active_settings: Mapping | None) -> dict:
    active = active_settings is not None and active_settings.get(KEY) is True
    effective = active and active_settings.get(EFFECTIVE) is True
    counts = active_settings.get(COUNTS) if effective else None
    return {
        "enabled": desired[KEY] is True, "active": active, "effective": effective,
        "reason": active_settings.get(REASON) if active else None,
        "counts": {**ZERO_COUNTS, **counts} if isinstance(counts, Mapping) else dict(ZERO_COUNTS),
    }


def _persisted_effective():
    from ...util import resource_runtime as runtime_module
    from ...util.resource_publications import ResourcePublicationError, read_activation

    path = Path(runtime_module.STATE_ROOT).resolve() / "resource-manager" / "active.json"
    try:
        status = path.stat()
    except OSError:
        return False
    signature = (str(path), status.st_mtime_ns, status.st_size, status.st_ino)
    if _persisted["signature"] != signature:
        try:
            active = read_activation(path)
        except ResourcePublicationError as error:
            _log_once("the saved active publication is unreadable", error)
            return False
        settings = active.settings if active is not None else {}
        _persisted.update(signature=signature, effective=settings.get(KEY) is True and settings.get(EFFECTIVE) is True)
    return _persisted["effective"]


def _client_script() -> bytes | None:
    return (Path(__file__).parent / "client" / "index.js").read_bytes() if _persisted_effective() else None


ENTRY = Feature(
    id="stage_cutoff",
    setting=SettingSpec(SCOPE, KEY, False, StageCutoffInput, lambda data: data["enabled"], _normalize),
    generator_tables=("retro_table.json",),
    stock_members=_stock_members,
    build=_build,
    battle_start_error=_battle_start_error,
    overlay_items=_overlay_items,
    admin_view=_admin_view,
    client_script=_client_script,
)
