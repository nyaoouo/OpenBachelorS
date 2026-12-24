import json
from argparse import ArgumentParser
from collections import defaultdict
from hashlib import md5, sha256
from pathlib import Path
from shutil import copy2, copystat
from zipfile import ZipFile, ZipInfo

from ..resource import gacha_history as history
from ..gacha import schedule
from ..util.helper import get_asset_filename
from ..resource.stock_base import StockIndex


def compact_index(pool_id, source, spec):
    banner, address, cacheable, direct, closure = history.read_banner_index(pool_id, source, spec)
    names = list(dict.fromkeys([banner, *direct, *closure]))
    numbers = {name: index for index, name in enumerate(names)}
    prefix = history.IndexPrefix()
    root = prefix.table(16, 4, 8, 12)
    prefix.link(0, root)
    bundles = prefix.vector([0] * len(names))
    assets = prefix.vector([0])
    prefix.link(root + 8, bundles)
    prefix.link(root + 12, assets)
    for index, name in enumerate(names):
        row = prefix.table(24, 4, 8, 12, 16, 20)
        prefix.link(bundles + 4 + index * 4, row)
        prefix.link(row + 4, prefix.string(name))
        prefix.data[row + 8] = cacheable if index == 0 else 0
        prefix.link(row + 16, prefix.vector([numbers[item] for item in direct] if index == 0 else []))
        prefix.link(row + 20, prefix.vector([numbers[item] for item in closure] if index == 0 else []))
    legacy = spec.get("legacyAssetPath")
    asset = prefix.table(20, 4, 8, 12, 0 if legacy else 16)
    prefix.link(assets + 4, asset)
    prefix.link(asset + 4, prefix.string(address[0]))
    prefix.link(asset + 12, prefix.string(address[1]))
    if not legacy:
        prefix.link(asset + 16, prefix.string(address[2]))
    return bytes(history.PAYLOAD_OFFSET) + prefix.data


def stock_bundle_numbers(source, catalog):
    base = source / schedule.base_version()
    name = json.loads((base / "hot_update_list.json").read_bytes())["manifestName"]
    with ZipFile(base / get_asset_filename(name)) as archive:
        raw = archive.read(name)
    indices = {bundle: index for index, bundle in enumerate(StockIndex(raw, name, md5(raw).hexdigest()).names)}
    # Dependency values that name no base bundle (archive bundles, CABs) only need distinct numbers here.
    for spec in catalog.values():
        for value in spec["dependencies"].values():
            indices.setdefault(value, len(indices))
    aliases = history.archive_dependencies(catalog.values())
    indices.update({name: indices.setdefault(name, len(indices)) for name in aliases})
    return indices


def prepare_seed(source, output):
    if output.exists() or source.resolve() in output.resolve().parents:
        raise ValueError(f"Choose a new directory outside the source seed: {output}")
    catalog = schedule.history_catalog()
    if not catalog:
        raise ValueError("Run from the OpenBachelorS repository root to load the history catalog")
    stock_indices = stock_bundle_numbers(source, catalog)
    replacements = defaultdict(list)
    retained_indices = set()
    for pool_id, spec in sorted(catalog.items()):
        path = source / spec["version"] / get_asset_filename(spec["index"])
        digest = spec.get("compactIndexSha256")
        if digest is None:
            retained_indices.add(path)
            continue
        original = history.read_member(path, spec["index"], spec["indexSha256"])
        compact = compact_index(pool_id, original, spec)
        actual_digest = sha256(compact).hexdigest()
        if actual_digest != digest:
            raise ValueError(f"{pool_id} compact index SHA-256 differs: {actual_digest}")
        if (history.remap_banner(pool_id, original, spec, stock_indices)
                != history.remap_banner(pool_id, compact, spec, stock_indices)):
            raise ValueError(f"{pool_id} compact index changes the published asset references")
        replacements[path].append((history.compact_index_name(pool_id, digest), compact))

    output.mkdir(parents=True)
    for version in source.iterdir():
        if not version.is_dir():
            continue
        directory = output / version.name
        directory.mkdir()
        for path in version.iterdir():
            if not path.is_file() or (path.suffix != ".dat" and path.name != "hot_update_list.json"):
                continue
            if path not in replacements or path in retained_indices:
                copy2(path, directory / path.name)
            for name, compact in replacements.get(path, ()):
                target = directory / get_asset_filename(name)
                with ZipFile(target, "w") as archive:
                    archive.writestr(ZipInfo(name), compact)
                copystat(path, target)
    print(f"Replaced {len(replacements.keys() - retained_indices)} historical indices in {output}")


if __name__ == "__main__":
    parser = ArgumentParser(description="Prepare a compact release seed from the full OBS asset seed.")
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    prepare_seed(**vars(parser.parse_args()))
