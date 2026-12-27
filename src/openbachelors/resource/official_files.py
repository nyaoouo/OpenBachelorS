"""The files of older official versions that features read and the release does not carry."""
from functools import cache, partial
import json
import logging
from pathlib import Path

from ..gacha.schedule import carried_history_catalog
from ..side_story.local_reopen import local_reopen_ids
from ..side_story.reopen import DEFAULT_BATTLE_END, build_reopen_window, reopen_successor
from . import garrison, runtime_assets
from .gacha_history import archive_dependencies
from .inputs import AssetInput, request_key
from .patch import ResourcePatchError
from .patch_cosmetic_covers import donor_input
from .patch_crisis import RUNE_HUB, all_crisis_archive_inputs
from .patch_gacha import _history_inputs, _legacy_input, gacha_inputs
from .patch_history import history_patch_members
from .sources import packaged_cdn_input
from .stock_base import ASSET_PATTERNS, StockError


DATA = Path("data/official_files.json")  # download sizes of the files whose request names only the member
logger = logging.getLogger(__name__)


def _banner_inputs():
    catalog = carried_history_catalog()
    # The release carries the compact and the local pool indices; an official one without a compact form is fetched.
    for pool_id, spec in catalog.items():
        index, banner = _history_inputs(pool_id, spec)
        yield banner.required
        if "compactIndexSha256" not in spec and not spec["index"].startswith("local-"):
            yield index.required
    for spec in archive_dependencies(catalog.values()).values():
        yield _legacy_input(spec).required


@cache
def _common_files() -> dict[AssetInput, int]:
    """Every file with its download size, requested exactly as the feature that reads it does."""
    recorded = {row["path"]: row["bytes"] for row in json.loads(DATA.read_bytes())["files"]}
    packaged = runtime_assets.packaged_assets(runtime_assets.SIDE_STORY_RESOURCES.absolute()).values()
    assets = (
        *(packaged_cdn_input(row) for row in packaged if "cdnVersion" in row),
        *_banner_inputs(), *all_crisis_archive_inputs(), donor_input(),
    )
    return {
        asset: recorded[f"{asset.version}/{asset.filename}"] if asset.transport_size is None else asset.transport_size
        for asset in assets
    }


def official_files(active=None) -> dict[AssetInput, int]:
    files = _common_files()
    if active is None or not (names := active.settings.get("garrisonArchives")):
        return files
    return files | {asset: asset.transport_size for asset in garrison.preload(names)}


def _cached(asset, *caches):
    key = request_key(asset)
    try:
        return any(store._read_receipt(store._receipt(key), asset.kind) for store in caches)
    except PermissionError:  # Windows, while a download replaces this very receipt
        return False


def _available(sources, asset, size):
    if _cached(asset, sources.cache, *sources.retained_caches):
        return True
    for local in sources._local_candidates(asset):
        try:
            if local.path.stat().st_size == size:
                return True
        except FileNotFoundError:
            pass
    return False


def missing_files(sources, active=None) -> dict[AssetInput, int]:
    """The files that no cache or release directory holds; compares sizes, reads no content."""
    return {asset: size for asset, size in official_files(active).items() if not _available(sources, asset, size)}


def files_to_cache(sources, active=None) -> dict[AssetInput, int]:
    """The files that the cache shared by all releases lacks, also those an older release still holds."""
    return {asset: size for asset, size in official_files(active).items() if not _cached(asset, sources.cache)}


def base_inputs(sources, stock, pool_ids) -> list[AssetInput]:
    """The bundles of the current base that publishing pools, events and settings edits."""
    def event_members(activity_id):
        window = build_reopen_window(DEFAULT_BATTLE_END, activity_id)
        return history_patch_members(window, stock.manifest_bytes, stock.raw_index)

    lookups = (
        *(lambda kind=kind: (stock.index.locate(kind),) for kind in ASSET_PATTERNS),
        lambda: (stock.index.by_logical(RUNE_HUB),),
        lambda: gacha_inputs(dict.fromkeys(pool_ids, "open"), stock.manifest, stock.index)[0],
        *(partial(event_members, key) for key in local_reopen_ids() if not reopen_successor(key)),
    )
    names = set()
    for lookup in lookups:
        try:
            names.update(lookup())
        except (StockError, ResourcePatchError) as error:
            logger.warning("A build input is not in the current base: %s", error)
    return [sources.input_for_member(stock, name) for name in sorted(names)]
