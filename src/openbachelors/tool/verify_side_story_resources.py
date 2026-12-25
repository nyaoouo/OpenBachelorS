"""Verify packaged historical activities against their pinned APK and level receipts."""

import argparse
from hashlib import file_digest, sha256
import json
from pathlib import Path
import re
from struct import pack
from zipfile import ZipFile

from ..resource import bundle_patch, gacha_bundle, level_data
from ..util.helper import get_asset_filename
from ..side_story.history import LEVEL_HEADER_SIZE
from ..side_story.records import RECORDS
from ..resource.sources import packaged_cdn_input
from ..resource.runtime_assets import SIDE_STORY_RESOURCES


def patched_member(root, history_assets, row):
    """The bundle of a patched row, built from the official original."""
    original = history_assets / row["cdnVersion"] / row["original"]["file"]
    patches = root / row["path"].split("/")[0] / row["patch"]
    return bundle_patch.build_member(row, original, patches.read_bytes())


def verify(root, client_apk=None, stock_assets=None, history_assets=None):
    catalog = json.loads((root / "catalog.json").read_bytes())
    schema = catalog["schema"]
    if schema not in (1, 2):
        raise ValueError(f"Unsupported catalog schema: {schema}")
    if schema == 2 and (client_apk is not None or stock_assets is not None):
        raise ValueError("Catalog schema 2 has no baseline to verify against")
    records = {row["path"]: row for row in catalog["files"]}
    if len(records) != len(catalog["files"]):
        raise ValueError("Duplicate historical resource receipt")
    remote = {path: packaged_cdn_input(row) for path, row in records.items() if "cdnVersion" in row}
    actual = {path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()}
    expected = (records.keys() - remote.keys()) | {"catalog.json"}
    if actual != expected:
        raise ValueError(f"Packaged file list differs: {actual.symmetric_difference(expected)}")
    for relative, row in records.items():
        receipt = row["original"] if "patch" in row else row
        if relative in remote:
            if history_assets is None:
                raise ValueError("A historical CDN cache is required to verify offloaded files")
            source = remote[relative]
            path = history_assets / source.version / source.filename
        else:
            path = root / relative
        with path.open("rb") as source:
            digest = file_digest(source, "sha256").hexdigest()
        if path.stat().st_size != receipt["bytes"] or digest != receipt["sha256"]:
            raise ValueError(f"Packaged resource differs from its receipt: {relative}")
        if "patch" in row:
            built = patched_member(root, history_assets, row)
            if len(built) != row["memberBytes"] or sha256(built).hexdigest() != row["memberSha256"]:
                raise ValueError(f"Patched resource differs from its receipt: {relative}")

    embedded = {}
    if stock_assets is not None:
        manifest = stock_assets / catalog["baseline"]["resVersion"] / "hot_update_list.json"
        if sha256(manifest.read_bytes()).hexdigest() != catalog["baseline"]["manifestSha256"]:
            raise ValueError("The stock resource manifest differs from the pinned baseline")
    if client_apk is not None:
        with client_apk.open("rb") as source:
            if file_digest(source, "sha256").hexdigest() != catalog["baseline"]["apkSha256"]:
                raise ValueError("The APK is not the pinned adapted client")
        with ZipFile(client_apk) as apk:
            for activity in catalog["activities"].values():
                for row in activity["required"]:
                    if "clientSha256" in row and row["name"] not in embedded:
                        member = apk.read(f"assets/AB/Android/{row['name']}")
                        embedded[row["name"]] = sha256(member).hexdigest()

    level_count = 0
    for activity_id, activity in catalog["activities"].items():
        if schema == 2:
            version = activity["directory"]
            if re.fullmatch(r"[A-Za-z0-9._-]+", version) is None or version in (".", ".."):
                raise ValueError(f"Invalid catalog directory: {version}")
            for row in activity["required"]:
                if type(row) is not dict or row.keys() != {"name", "path"}:
                    raise ValueError(f"Malformed required row: {row}")
                if row["path"] not in records:
                    raise ValueError(f"Required bundle is absent from the package: {row['path']}")
            name = activity["levelBundle"]
        else:
            version = activity["version"]
            manifest = json.loads((root / version / "hot_update_list.json").read_bytes())
            entries = {row["name"]: row for row in manifest["abInfos"]}
            for row in activity["required"]:
                if row["name"] not in entries:
                    raise ValueError(f"Required bundle is absent from the manifest: {row['name']}")
                if "path" in row and row["path"] not in records:
                    raise ValueError(f"Required bundle is absent from the package: {row['path']}")
                if "path" in row and entries[row["name"]].get("pid"):
                    raise ValueError(f"Standalone dependency still requests an aggregate pack: {row['name']}")
                if stock_assets is not None and "sourceVersion" in row:
                    source = stock_assets / row["sourceVersion"] / row["filename"]
                    with ZipFile(source) as archive:
                        if sha256(archive.read(row["name"])).hexdigest() != row["memberSha256"]:
                            raise ValueError(f"Stock CDN dependency differs: {row['name']}")
                if client_apk is not None and "clientSha256" in row and embedded[row["name"]] != row["clientSha256"]:
                    raise ValueError(f"Client-embedded dependency differs: {row['name']}")
            name = RECORDS.get(activity_id).restoration.level_bundle
        if name is None and activity["levels"]:
            raise ValueError(f"Compiled levels without a level bundle: {activity_id}")
        revision = None
        if schema == 2 and activity["levels"]:
            revision = activity.get("levelSchema")
            if type(revision) is not str or revision not in level_data.REVISIONS:
                raise ValueError(f"Missing or unknown level schema revision: {activity_id}")
        if name is not None:
            filename = get_asset_filename(name)
            row = records.get(f"{version}/{filename}", {})
            if "patch" in row:
                bundle = patched_member(root, history_assets, row)
            else:
                with ZipFile(root / version / filename) as archive:
                    bundle = archive.read(name)
            _, _, data = gacha_bundle.read_bundle(bundle)
        for row in activity["levels"]:
            encoded = row["asset"].encode()
            prefix = pack("<I", len(encoded)) + encoded
            prefix += bytes(-len(prefix) % 4)
            prefix += pack("<I", LEVEL_HEADER_SIZE + row["v080Size"]) + bytes(LEVEL_HEADER_SIZE)
            position = data.find(prefix)
            if position < 0 or data.find(prefix, position + 1) >= 0:
                raise ValueError(f"Compiled TextAsset is absent or ambiguous: {row['asset']}")
            start = position + len(prefix)
            if sha256(data[start:start + row["v080Size"]]).hexdigest() != row["v080FlatbufferSha256"]:
                raise ValueError(f"Compiled level differs from its receipt: {row['asset']}")
            if revision is not None:
                try:
                    level_data.decode(data[start:start + row["v080Size"]], revision)
                except level_data.LevelDataError as error:
                    raise ValueError(f"Compiled level does not decode as {revision}: {row['asset']}") from error
            level_count += 1
        print(f"{activity_id}: {len(activity['required'])} dependencies, {len(activity['levels'])} compiled levels OK")
    patched = sum("patch" in row for row in records.values())
    print(
        f"OK: {len(records) - len(remote)} bundled files, {len(remote) - patched} CDN files, "
        f"{patched} patched CDN files, {level_count} compiled levels"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=SIDE_STORY_RESOURCES)
    parser.add_argument("--client-apk", type=Path)
    parser.add_argument("--stock-assets", type=Path, help="full current-version CDN cache, containing resource-version directories")
    parser.add_argument("--history-assets", type=Path, help="historical CDN cache, containing resource-version directories")
    args = parser.parse_args()
    verify(args.root, args.client_apk, args.stock_assets, args.history_assets)


if __name__ == "__main__":
    main()
