from collections.abc import Callable
import json
from pathlib import Path

from . import level_data
from ..util import startup_progress
from .patch import ResourcePatchError
from .runtime_assets import SIDE_STORY_RESOURCES


_ABSENT = object()


def _no_edit(destination, raw):
    return None


def _invalid(activity_id):
    return ResourcePatchError(f"历史关卡数据版本无效：{activity_id}")


def _entry(activity_id, root):
    """(level bundle, asset names, schema revision) of the levels to convert, or None when nothing converts."""
    try:
        catalog = json.loads((root / "catalog.json").read_bytes())
        entry = catalog["activities"].get(activity_id)
        if entry is None or "levels" not in entry or not entry["levels"]:
            return None
        bundle, schema = entry["levelBundle"], entry["levelSchema"] if "levelSchema" in entry else _ABSENT
        assets = tuple(row["asset"] for row in entry["levels"])
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise _invalid(activity_id) from error
    base = level_data.BASE_REVISION
    if schema is _ABSENT or schema == base:
        return None
    revisions = level_data.REVISIONS
    if type(schema) is not str or schema not in revisions or revisions.index(schema) > revisions.index(base):
        raise _invalid(activity_id)
    if type(bundle) is not str or not all(type(asset) is str for asset in assets):
        raise _invalid(activity_id)
    return bundle, assets, schema


def _convert(raw, bundle, assets, schema):
    try:
        live = level_data.read_levels(raw)
    except level_data.LevelDataError as error:
        raise ResourcePatchError(f"历史关卡转换失败：{bundle}：{error}") from error
    payloads = {}
    for asset in assets:
        stored = live.get(asset)
        if stored is None or stored.problem is not None:
            raise ResourcePatchError(f"历史关卡缺失：{asset}")
        try:
            model, _ = level_data.convert(level_data.decode(stored.flatbuffer, schema), schema)
            payloads[asset] = stored.header + level_data.encode(model)
        except level_data.LevelDataError as error:
            raise ResourcePatchError(f"历史关卡转换失败：{asset}：{error}") from error
        startup_progress.tick()
    try:
        return level_data.write_levels(raw, payloads)
    except level_data.LevelDataError as error:
        raise ResourcePatchError(f"历史关卡转换失败：{bundle}：{error}") from error


def member_edit(
    activity_id: object, *, template_root: Path = SIDE_STORY_RESOURCES,
) -> Callable[[str, bytes], bytes | None]:
    """An F6 member edit that converts the stored levels of `activity_id` to the base schema."""
    found = _entry(activity_id, template_root) if type(activity_id) is str else None
    if found is None:
        return _no_edit
    bundle, assets, schema = found
    names = (bundle, f"local/history/{activity_id}/{bundle}")

    def edit(destination, raw):
        return _convert(raw, bundle, assets, schema) if destination in names else None

    return edit
