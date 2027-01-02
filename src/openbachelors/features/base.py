from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from ..registry import Entry

if TYPE_CHECKING:
    from pydantic import BaseModel

    from ..resource.patch import BundleCompiler, Patch
    from ..resource.patch_index import ResourceIndex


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
    remote_files: Mapping[str, object] = field(default_factory=dict)  # paths of the remote_inputs, for `build` only


@dataclass(frozen=True)
class FeatureBuild:
    patch: Patch | None
    compilers: Mapping[str, BundleCompiler]
    effective: Mapping[str, object]      # keys start with the setting key; a lazy view is read after the history patch
    history_member_edit: Callable[[str, bytes], bytes | None] | None
    # {table kind: part of that client table}, written only into places which the official table leaves empty
    client_rows: Mapping[str, dict] = field(default_factory=dict)


@dataclass(frozen=True, kw_only=True)
class Feature(Entry):
    """A local feature of our own, with a setting when it has a switch or a resource build; every hook is optional."""

    # its switch among the publication settings, which a build and an admin view need
    setting: SettingSpec | None = None
    # res/excel tables its build reads, for the resource generator fingerprint
    generator_tables: tuple[str, ...] = ()
    # planning a build with the switch on: (inputs) -> names of the stock members the build reads
    stock_members: Callable[[BuildInputs], tuple[str, ...]] | None = None
    # planning a build with the switch on: () -> {name: AssetInput} of official files outside the stock
    remote_inputs: Callable[[], dict] | None = None
    # a resource build with the switch on: (inputs, read_member) -> FeatureBuild
    build: Callable[[BuildInputs, Callable[[str], bytes]], FeatureBuild] | None = None
    # planning a build with the switch on: (settings) -> the table kinds for which `build` returns client_rows
    client_tables: Callable[[Mapping[str, object]], tuple[str, ...]] | None = None
    # the resource manager's settings view: (desired, active_settings) -> what it shows under the setting key
    admin_view: Callable[[Mapping, Mapping | None], dict] | None = None
    # checking whether the publication is stale: (settings, timestamp) -> True forces a rebuild
    resource_refresh_due: Callable[[Mapping[str, object], int], bool] | None = None
    # the admin overview: () -> rows {id, state, reason}
    overlay_items: Callable[[], list[dict]] | None = None
    # the Android script request: () -> JavaScript to append or None; with a setting only under the resource manager
    client_script: Callable[[], bytes | None] | None = None
    # a battle start that the stage checks passed: (player_data, stage_id, request_json) -> message refusing it, or None
    battle_start_error: Callable[[object, object, object], str | None] | None = None
    # an accepted battle starts: (player_data, attempt, request_json)
    battle_started: Callable[[object, dict, dict], None] | None = None
    # after the content hooks of the same name, also for practice and lost battles:
    # (player_data, attempt, summary, response, timestamp)
    battle_settled: Callable[[object, dict, dict, dict, int], None] | None = None
    # after the content hooks story_finished, for a stage of a permanent story:
    # (player_data, retro_id, stage_id, timestamp)
    retro_story_finished: Callable[[object, str, str, int], None] | None = None
    # asked for a story group the official archive does not show yet: (group_id) -> True while our client table shows it
    story_group_shown: Callable[[str], bool] | None = None
    # a permanent story was unlocked, or its stages, map or system moved on: (player_data, retro_id, timestamp)
    retro_progressed: Callable[[object, str, int], None] | None = None
    # with the saved mode medals, at login sync and at a status sync that asks for medals:
    # (player_data, include_progress, timestamp)
    retro_synced: Callable[[object, bool, int], None] | None = None
    # after a claim of a trail reward: (player_data, retro_id, reward_id, timestamp)
    retro_reward_claimed: Callable[[object, str, str, int], None] | None = None
    # a claim of a trail reward the table lacks: (player_data, retro_id, reward_id, timestamp) -> items,
    # None when the row is not this feature's
    retro_reward_requested: Callable[[object, str, str, int], list[dict] | None] | None = None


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
    check_distinct("scope", (f.setting.scope for f in features if f.setting))
    check_distinct("key", (f.setting.key for f in features if f.setting))
    check_key_overlap(f.setting.key for f in features if f.setting)
    for f in features:
        if f.setting is None and (f.stock_members or f.build or f.admin_view):
            raise RuntimeError(f"Feature registry: feature {f.id!r} needs a setting for its build and admin view")
