import os
import json
from typing import Any
from dataclasses import dataclass
from collections import defaultdict
from pathlib import Path
import asyncio
import re

from fastapi import APIRouter
from fastapi import Request, Response
from fastapi.responses import FileResponse
from fastapi.responses import RedirectResponse
import aiofiles

from ..const.json_const import true, false, null
from ..const.filepath import (
    CONFIG_JSON,
    VERSION_JSON,
    VERSION_WINDOWS_JSON,
    ASSET_DIRPATH,
    TMP_DIRPATH,
)
from ..util.const_json_loader import const_json_loader
from ..resource import gacha_bundle, gacha_history, gacha_linkage_asset, gacha_shop_bundle, runtime_assets, stock_base
from ..gacha import schedule
from ..crisis_v2 import assets as crisis_v2_assets
from ..quest import weekly_supply
from ..util.mod_loader import mod_loader, mod_windows_loader
from ..resource.inputs import InvalidResource
from ..resource.publications import ResourcePublicationError
from ..resource.state import resource_runtime
from ..util.helper import (
    is_valid_res_version,
    is_valid_asset_filename,
    download_file,
    download_file_with_httpx,
    try_get_filelock,
    release_filelock,
    get_httpx_client,
    get_asset_filename,
)
from ..util.log_helper import IS_DEBUG
from ..const.region import GAME_REGION, GameRegion

router = APIRouter()


HOT_UPDATE_LIST_JSON = runtime_assets.MANIFEST_NAME
publication_locks = defaultdict(asyncio.Lock)
ORIG_ASSET_URL_PREFIX_CN = "https://ak.hycdn.cn"
ORIG_ASSET_URL_PREFIX_EN = "https://ark-us-static-online.yo-star.com"


match GAME_REGION:
    case GameRegion.GAME_REGION_CN:
        ORIG_ASSET_URL_PREFIX = ORIG_ASSET_URL_PREFIX_CN
    case GameRegion.GAME_REGION_EN:
        ORIG_ASSET_URL_PREFIX = ORIG_ASSET_URL_PREFIX_EN


class DownloadAssetResult:
    @dataclass
    class Response:
        response: Any

    @dataclass
    class HttpStatusCode:
        status_code: int

    @dataclass
    class SendFile:
        file_path: str

    @dataclass
    class Redirect:
        url: str


DownloadAssetResultType = (
    DownloadAssetResult.Response
    | DownloadAssetResult.HttpStatusCode
    | DownloadAssetResult.SendFile
    | DownloadAssetResult.Redirect
)


def get_platform_mod_loader(platform_name):
    match platform_name:
        case "Android":
            return mod_loader
        case "Windows":
            return mod_windows_loader


async def try_mod_result(res_version, asset_filename, src_res_version, platform_name):
    platform_mod_loader = get_platform_mod_loader(platform_name)

    if platform_mod_loader.hot_update_list is None:
        await download_asset(src_res_version, HOT_UPDATE_LIST_JSON, platform_name)
        async with aiofiles.open(
            os.path.join(ASSET_DIRPATH, src_res_version, HOT_UPDATE_LIST_JSON),
            encoding="utf-8",
        ) as f:
            src_hot_update_list = json.loads(await f.read())
        platform_mod_loader.build_hot_update_list(src_hot_update_list)
    if asset_filename == HOT_UPDATE_LIST_JSON:
        hot_update_list = platform_mod_loader.hot_update_list.copy()
        hot_update_list["versionId"] = res_version
        if IS_DEBUG:
            os.makedirs(TMP_DIRPATH, exist_ok=True)
            async with aiofiles.open(
                os.path.join(TMP_DIRPATH, HOT_UPDATE_LIST_JSON),
                "w",
                encoding="utf-8",
            ) as f:
                await f.write(json.dumps(hot_update_list, ensure_ascii=False, indent=4))
        return DownloadAssetResult.Response(response=hot_update_list)

    mod_filename = platform_mod_loader.get_mod_filename_by_asset_filename(
        asset_filename
    )
    if mod_filename is not None:
        mod_filepath = os.path.join(platform_mod_loader.mod_dirpath, mod_filename)
        mod_abs_filepath = os.path.abspath(mod_filepath)
        return DownloadAssetResult.SendFile(file_path=mod_abs_filepath)

    return None


async def download_crisis_asset(res_version, source_version, asset_filename, *, force_local, local_only, prepare):
    cached = crisis_v2_assets.asset_path(res_version, asset_filename)
    if cached.is_file():
        return DownloadAssetResult.SendFile(file_path=cached)
    if asset_filename == HOT_UPDATE_LIST_JSON:
        source = await download_asset(
            source_version, HOT_UPDATE_LIST_JSON, "Android", local_only=local_only, prepare=prepare,
        )
        match source:
            case DownloadAssetResult.SendFile(file_path=file_path):
                if source_version == schedule.base_version():
                    manifest = gacha_bundle.load_stock_manifest(file_path)
                else:
                    manifest = json.loads(Path(file_path).read_bytes())
            case DownloadAssetResult.Response(response=manifest):
                pass
            case _:
                return source
        scripts_name = gacha_linkage_asset.asset_name()
        if scripts_name is None:
            return DownloadAssetResult.HttpStatusCode(status_code=503)
        index, scripts = await asyncio.gather(
            download_asset(
                source_version, get_asset_filename(manifest["manifestName"]), "Android",
                force_local=True, local_only=local_only, prepare=prepare,
            ),
            download_asset(
                source_version, scripts_name, "Android",
                force_local=True, local_only=local_only, prepare=prepare,
            ),
        )
        if not isinstance(index, DownloadAssetResult.SendFile):
            return index
        if not isinstance(scripts, DownloadAssetResult.SendFile):
            return scripts
        result = await asyncio.to_thread(
            crisis_v2_assets.publish_manifest, res_version, manifest, index.file_path, scripts.file_path,
        )
        return DownloadAssetResult.Response(response=result)

    archived = crisis_v2_assets.archive_asset(asset_filename)
    if archived is not None and archived.is_file():
        return DownloadAssetResult.SendFile(file_path=archived)
    return await download_asset(
        source_version, asset_filename, "Android", force_local=force_local, local_only=local_only,
    )


async def download_weekly_supply_asset(res_version, source_version, asset_filename, *, force_local, local_only, prepare):
    asset_name = weekly_supply.asset_name()
    if asset_filename not in (HOT_UPDATE_LIST_JSON, asset_name):
        return await download_asset(
            source_version, asset_filename, "Android", force_local=force_local, local_only=local_only,
        )
    if asset_name is None or not (path := weekly_supply.asset_path()).is_file():
        return DownloadAssetResult.HttpStatusCode(status_code=503)
    if asset_filename == asset_name:
        return DownloadAssetResult.SendFile(file_path=path)

    source = await download_asset(
        source_version, HOT_UPDATE_LIST_JSON, "Android", local_only=local_only, prepare=prepare,
    )
    match source:
        case DownloadAssetResult.SendFile(file_path=file_path):
            async with aiofiles.open(file_path, encoding="utf-8") as f:
                manifest = json.loads(await f.read())
        case DownloadAssetResult.Response(response=manifest):
            pass
        case _:
            return source
    entry = next((row for row in manifest["abInfos"] if row["name"] == weekly_supply.entry_name()), None)
    if entry is None:
        return DownloadAssetResult.HttpStatusCode(status_code=503)
    async with aiofiles.open(path, "rb") as f:
        crisis_v2_assets.replace_asset_entry(entry, await f.read())
    manifest["versionId"] = res_version
    return DownloadAssetResult.Response(response=manifest)


def managed_generated_version(res_version):
    suffix = res_version.removeprefix(crisis_v2_assets.version_prefix())
    return (
        runtime_assets.active_roots().generated is not None
        and suffix != res_version
        and res_version != schedule.base_version()
        and re.fullmatch("[abcdef][0-9a-f]{7}", suffix) is not None
    )


def publication_files(res_version):
    weekly_source = weekly_supply.source_version(res_version)
    crisis_source = crisis_v2_assets.source_version(res_version)
    parent = weekly_source or crisis_source
    inherited = runtime_assets.publication(parent) if parent is not None else None
    files = dict(inherited.files) if inherited else {}
    if weekly_source:
        files[get_asset_filename(weekly_supply.entry_name())] = weekly_supply.asset_path()
        return files

    files.update(
        (path.name, path) for path in runtime_assets.generated_path(res_version).glob("*.dat")
    )
    if crisis_source:
        for season in crisis_v2_assets.published_seasons():
            for name in season.art:
                filename = get_asset_filename(name)
                files[filename] = crisis_v2_assets.archive_asset(filename)
    elif history := gacha_history.revision_history(res_version):
        entries = [history["index"], *history.get("dependencies", ())]
        entries.extend(banner["entry"] for banner in history["banners"])
        for entry in entries:
            filename = get_asset_filename(entry["name"])
            files[filename] = gacha_history.history_asset(res_version, filename)
    return files


async def serve_publication(publication, filename, *, force_local, local_only, prepare=False):
    if prepare and publication.roots.generated != runtime_assets.active_roots().generated:
        return DownloadAssetResult.HttpStatusCode(status_code=503)
    if filename == HOT_UPDATE_LIST_JSON:
        path = publication.manifest
    elif filename in publication.files:
        path = Path(publication.files[filename])
    else:
        return await download_stock_asset(
            publication.source_version, filename, "Android",
            force_local=force_local, local_only=local_only, roots=publication.roots,
        )
    if path.is_file():
        return DownloadAssetResult.SendFile(file_path=path)
    return DownloadAssetResult.HttpStatusCode(status_code=404)


async def prepare_managed_publication(res_version):
    async with publication_locks[res_version]:
        if publication := runtime_assets.publication(res_version):
            return await serve_publication(
                publication, HOT_UPDATE_LIST_JSON, force_local=True, local_only=True, prepare=True,
            )
        result = await download_asset_overlay(
            res_version, HOT_UPDATE_LIST_JSON, "Android", force_local=True, local_only=True, prepare=True,
        )
        match result:
            case DownloadAssetResult.Response(response=manifest):
                data = json.dumps(manifest, ensure_ascii=False, separators=(",", ":")).encode()
            case DownloadAssetResult.SendFile(file_path=file_path):
                data = Path(file_path).read_bytes()
            case _:
                return result
        if json.loads(data).get("versionId") != res_version:
            return DownloadAssetResult.HttpStatusCode(status_code=503)
        try:
            files = publication_files(res_version)
        except stock_base.StockError:
            return DownloadAssetResult.HttpStatusCode(status_code=503)
        if not all(path is not None and Path(path).is_file() for path in files.values()):
            return DownloadAssetResult.HttpStatusCode(status_code=503)
        path = runtime_assets.freeze_publication(res_version, data, schedule.base_version(), files)
        return DownloadAssetResult.SendFile(file_path=path)


async def download_asset(res_version, asset_filename, platform_name, *, force_local=False, local_only=False, prepare=False):
    if not is_valid_res_version(res_version) or not is_valid_asset_filename(
        asset_filename
    ):
        return DownloadAssetResult.HttpStatusCode(status_code=400)

    if platform_name == "Android":
        if runtime := resource_runtime():
            try:
                path = await runtime.download(res_version, asset_filename, local_only=local_only, force_local=force_local)
            except (InvalidResource, ResourcePublicationError, OSError):
                return DownloadAssetResult.HttpStatusCode(status_code=503)
            if isinstance(path, str):
                return DownloadAssetResult.Redirect(url=path)
            if path is not None:
                return DownloadAssetResult.SendFile(file_path=path)
        if publication := runtime_assets.publication(res_version):
            return await serve_publication(
                publication, asset_filename, force_local=force_local, local_only=local_only, prepare=prepare,
            )
        if roots := runtime_assets.explicit_roots(res_version):
            if res_version != const_json_loader[VERSION_JSON]["version"]["resVersion"]:
                path = runtime_assets.explicit_version_path(roots, res_version, asset_filename)
                if path is not None:
                    return DownloadAssetResult.SendFile(file_path=path)
                return DownloadAssetResult.HttpStatusCode(status_code=404)
        if managed_generated_version(res_version):
            if prepare and asset_filename == HOT_UPDATE_LIST_JSON:
                return await prepare_managed_publication(res_version)
            # Older installations may have an exact file still in the shared cache.
            legacy = Path(ASSET_DIRPATH) / res_version / asset_filename
            if legacy.is_file():
                return DownloadAssetResult.SendFile(file_path=legacy)
            return DownloadAssetResult.HttpStatusCode(status_code=404)
        if runtime is not None and runtime.candidate_version(res_version):
            return DownloadAssetResult.HttpStatusCode(status_code=404)

    return await download_asset_overlay(
        res_version, asset_filename, platform_name, force_local=force_local, local_only=local_only, prepare=prepare,
    )


async def download_asset_overlay(res_version, asset_filename, platform_name, *, force_local, local_only, prepare):
    match platform_name:
        case "Android":
            if schedule.schedule_supported():
                if weekly_source := weekly_supply.source_version(res_version):
                    return await download_weekly_supply_asset(
                        res_version, weekly_source, asset_filename,
                        force_local=force_local, local_only=local_only, prepare=prepare,
                    )
            if crisis_source := crisis_v2_assets.source_version(res_version):
                return await download_crisis_asset(
                    res_version, crisis_source, asset_filename,
                    force_local=force_local, local_only=local_only, prepare=prepare,
                )
            src_res_version = const_json_loader[VERSION_JSON]["version"]["resVersion"]
        case "Windows":
            src_res_version = const_json_loader[VERSION_WINDOWS_JSON]["version"][
                "resVersion"
            ]

    local_gacha = platform_name == "Android" and schedule.schedule_supported()
    published = local_gacha and gacha_bundle.is_published_version(res_version)
    if local_gacha and not published and gacha_shop_bundle.has_publication(res_version):
        return DownloadAssetResult.HttpStatusCode(status_code=503)
    if published:
        if asset_filename == gacha_bundle.asset_name():
            return DownloadAssetResult.SendFile(file_path=gacha_bundle.asset_path(res_version))
        if asset_filename == gacha_shop_bundle.asset_name():
            shop = gacha_shop_bundle.asset_path(res_version)
            if shop.is_file():
                return DownloadAssetResult.SendFile(file_path=shop)
        historical = gacha_history.history_asset(res_version, asset_filename)
        if historical is not None:
            return DownloadAssetResult.SendFile(file_path=historical)
        if asset_filename == HOT_UPDATE_LIST_JSON:
            base = await download_asset(src_res_version, HOT_UPDATE_LIST_JSON, platform_name, local_only=local_only)
            if isinstance(base, DownloadAssetResult.SendFile):
                manifest = gacha_bundle.load_stock_manifest(base.file_path)
                return DownloadAssetResult.Response(
                    response=gacha_bundle.published_manifest(manifest, res_version)
                )
            return base
        res_version = src_res_version

    if const_json_loader[CONFIG_JSON]["mod"] and res_version != src_res_version:
        mod_result = await try_mod_result(
            res_version, asset_filename, src_res_version, platform_name
        )

        if mod_result is not None:
            return mod_result

        # not found in mod, fall back to src res version
        res_version = src_res_version

    return await download_stock_asset(
        res_version, asset_filename, platform_name, force_local=force_local, local_only=local_only,
    )


async def download_stock_asset(res_version, asset_filename, platform_name, *, force_local, local_only, roots=None):
    if platform_name == "Android":
        cached = runtime_assets.source_path(res_version, asset_filename, roots)
        destination = runtime_assets.download_path(res_version, asset_filename)
    else:
        cached = destination = Path(ASSET_DIRPATH) / res_version / asset_filename
    if cached.is_file():
        return DownloadAssetResult.SendFile(file_path=cached.absolute())
    # Serve old client requests without making a new publication depend on retired roots.
    if platform_name == "Android" and roots is None and not force_local and not local_only:
        for retained in runtime_assets.read_roots()[1:]:
            path = runtime_assets.source_path(res_version, asset_filename, retained)
            if path.is_file():
                return DownloadAssetResult.SendFile(file_path=path.absolute())
    if local_only:
        return DownloadAssetResult.HttpStatusCode(status_code=404)
    url = f"{ORIG_ASSET_URL_PREFIX}/assetbundle/official/{platform_name}/assets/{res_version}/{asset_filename}"

    while not try_get_filelock(url):
        await asyncio.sleep(10)

    try:
        if not destination.is_file():
            if (
                const_json_loader[CONFIG_JSON]["redirect_asset"]
                and asset_filename != HOT_UPDATE_LIST_JSON
                and not force_local
            ):
                return DownloadAssetResult.Redirect(url=url)

            client = get_httpx_client()
            req = await client.head(url)

            if req.status_code != 200:
                return DownloadAssetResult.HttpStatusCode(status_code=404)

            if force_local:
                await download_file_with_httpx(url, asset_filename, str(destination.parent))
            else:
                await download_file(url, asset_filename, str(destination.parent))

        return DownloadAssetResult.SendFile(file_path=destination.absolute())
    finally:
        release_filelock(url)


@router.get(
    "/assetbundle/official/{platform_name}/assets/{res_version}/{asset_filename}"
)
async def assetbundle_official_Android_assets(
    res_version: str, asset_filename: str, platform_name: str, request: Request
):
    result = await download_asset(res_version, asset_filename, platform_name)

    match result:
        case DownloadAssetResult.Response(response=response):
            return response
        case DownloadAssetResult.HttpStatusCode(status_code=status_code):
            return Response(status_code=status_code)
        case DownloadAssetResult.SendFile(file_path=file_path):
            media_type = "application/octet-stream" if asset_filename.endswith(".dat") else None
            return FileResponse(file_path, media_type=media_type)
        case DownloadAssetResult.Redirect(url=url):
            return RedirectResponse(url)
        case _:
            raise AssertionError(result)
