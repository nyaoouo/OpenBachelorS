from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pydantic import BaseModel

    from ..util.resource_patch import BundleCompiler, Patch
    from ..util.resource_patch_index import ResourceIndex


@dataclass(frozen=True)
class SettingSpec:
    scope: str                           # job scope, unique across built-ins and features
    key: str                             # publication-settings key, unique likewise
    default: object                      # JSON value used when a settings dict lacks `key`
    input_model: type[BaseModel]         # extra="forbid"
    to_value: Callable[[dict], object]   # model-validated input -> stored value; never raises
    normalize: Callable[[object], object]  # stored value -> canonical; ValueError(msg) if invalid


@dataclass(frozen=True)
class BuildInputs:
    settings: Mapping[str, object]       # requested settings after built-in normalisation; read-only
    stock: object                        # the build's stock (manifest_bytes, raw_index, index)
    graph: ResourceIndex                 # read_resource_index(stock.raw_index)


@dataclass(frozen=True)
class FeatureBuild:
    patch: Patch | None
    compilers: Mapping[str, BundleCompiler]
    effective: Mapping[str, object]      # keys start with the setting key; a lazy view is read after the history patch
    history_member_edit: Callable[[str, bytes], bytes | None] | None


@dataclass(frozen=True)
class Feature:
    id: str
    setting: SettingSpec | None = None
    generator_tables: tuple[str, ...] = ()
    stock_members: Callable[[BuildInputs], tuple[str, ...]] | None = None
    build: Callable[[BuildInputs, Callable[[str], bytes]], FeatureBuild] | None = None
    battle_start_error: Callable[[object, object, object], str | None] | None = None
    overlay_items: Callable[[], list[dict]] | None = None
    admin_view: Callable[[Mapping, Mapping | None], dict] | None = None
    client_script: Callable[[], bytes | None] | None = None
    battle_settled: Callable[[object, dict, dict, int], None] | None = None
    retro_reward_claimed: Callable[[object, str, str, int], None] | None = None
    retro_synced: Callable[[object, int, bool], None] | None = None
    retro_reward_requested: Callable[[object, str, str, int], list[dict] | None] | None = None
    retro_progressed: Callable[[object, str, int], None] | None = None
    resource_refresh_due: Callable[[Mapping[str, object], int], bool] | None = None
    battle_started: Callable[[object, dict, dict], None] | None = None
    retro_story_finished: Callable[[object, str, str, int], None] | None = None


def check_distinct(label: str, names: Iterable[str], reserved: Iterable[str] = ()) -> None:
    seen = set(reserved)
    for name in names:
        if name in seen:
            raise RuntimeError(f"Feature registry: duplicate {label} {name!r}")
        seen.add(name)


def check_key_overlap(keys: Iterable[str], reserved: Iterable[str] = ()) -> None:
    """Refuse a feature key that equals, prefixes or extends another feature key or a reserved key."""
    keys, reserved = tuple(keys), tuple(reserved)
    for index, key in enumerate(keys):
        for other in (*keys[:index], *keys[index + 1:], *reserved):
            if key.startswith(other) or other.startswith(key):
                raise RuntimeError(f"Feature registry: setting key {key!r} overlaps key {other!r}")


def check_features(features: Iterable[Feature]) -> None:
    features = tuple(features)
    check_distinct("id", (f.id for f in features))
    check_distinct("scope", (f.setting.scope for f in features if f.setting))
    check_distinct("key", (f.setting.key for f in features if f.setting))
    check_key_overlap(f.setting.key for f in features if f.setting)
    for f in features:
        if f.setting is None and (f.stock_members or f.build or f.admin_view):
            raise RuntimeError(f"Feature registry: feature {f.id!r} needs a setting for its build and admin view")
