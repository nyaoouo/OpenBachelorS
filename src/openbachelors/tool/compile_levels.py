"""Convert the levels of an archived level bundle to the current schema revision."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import BadZipFile, ZipFile
from zlib import error as ZlibError

from ..resource import gacha_bundle
from ..util.helper import get_asset_filename
from ..resource.level_data import (
    BASE_REVISION, HEADER_SIZE, REVISIONS, LevelDataError, convert, decode, encode, read_levels, write_levels,
)


class Refused(Exception):
    pass


class BadInput(Exception):
    pass


def read_source(path, member_name):
    try:
        raw = path.read_bytes()
    except OSError as error:
        raise BadInput(f"cannot read {path}: {error}") from None
    if raw.startswith(b"UnityFS\0"):
        return raw, member_name or path.name, raw
    try:
        with ZipFile(BytesIO(raw)) as archive:
            names = archive.namelist()
            if member_name is None and len(names) != 1:
                raise BadInput(f"{path.name} holds {len(names)} members; pass --member")
            name = member_name or names[0]
            if name not in names:
                raise BadInput(f"{path.name} has no member {name}")
            return raw, name, archive.read(name)
    except (BadZipFile, ZlibError, EOFError, NotImplementedError, RuntimeError) as error:
        raise BadInput(f"{path.name} is neither a UnityFS bundle nor a readable zip ({type(error).__name__})") from None


def select(levels, prefixes, assets, expect):
    chosen = set()
    for prefix in prefixes:
        matched = {name: asset for name, asset in levels.items() if name.startswith(prefix)}
        for name, asset in matched.items():
            if asset.problem is not None:
                print(f"skipped {name} ({asset.problem})", file=sys.stderr)
        live = {name for name, asset in matched.items() if asset.problem is None}
        if not live:
            raise Refused(f"--prefix {prefix} matches no live level")
        chosen |= live
    for name in assets:
        asset = levels.get(name)
        if asset is None or asset.problem is not None:
            raise Refused(f"--asset {name} is not a live level" + (f" ({asset.problem})" if asset else ""))
        chosen.add(name)
    names = [name for name in levels if name in chosen]
    if expect is not None and len(names) != expect:
        raise Refused(f"selected {len(names)} levels, expected {expect}")
    return names


def compile_levels(source, schema, target, prefixes, assets, expect, member_name):
    raw, name, member = read_source(source, member_name)
    try:
        levels = read_levels(member)
    except LevelDataError as error:
        raise BadInput(f"{source.name}: {error}") from None
    payloads, rows, lines = {}, [], []
    for asset in select(levels, prefixes, assets, expect):
        level = levels[asset]
        try:
            model, counts = convert(decode(level.flatbuffer, schema), schema, target)
            flatbuffer = encode(model, target)
        except LevelDataError as error:
            raise Refused(f"{asset}: {error}") from None
        payloads[asset] = bytes(HEADER_SIZE) + flatbuffer
        rows.append({
            "asset": asset,
            "signedSourceSha256": sha256(level.header + level.flatbuffer).hexdigest(),
            "v080FlatbufferSha256": sha256(flatbuffer).hexdigest(),
            "v080Size": len(flatbuffer),
            "converted": {key: counts[key] for key in ("dropped", "filled", "remapped")},
        })
        lines.append(f"{asset} dropped={counts['dropped']} filled={counts['filled']} remapped={counts['remapped']}")
    try:
        converted = write_levels(member, payloads)
    except LevelDataError as error:
        raise Refused(str(error)) from None
    prelude, directory, cab = gacha_bundle.read_bundle(converted)
    transport = gacha_bundle.pack_asset(name, prelude, directory, bytes(cab), stable=True)
    receipt = {
        "receiptVersion": 1,
        "source": {
            "file": source.name,
            "sha256": sha256(raw).hexdigest(),
            "member": name,
            "memberSha256": sha256(member).hexdigest(),
        },
        "sourceSchema": schema,
        "levelSchema": target,
        "levels": rows,
    }
    return get_asset_filename(name), transport, receipt, lines


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="archived transport zip or raw UnityFS level bundle")
    parser.add_argument("--schema", required=True, help="schema revision of the source levels")
    parser.add_argument("--out", type=Path, required=True, help="output directory (absent or empty)")
    parser.add_argument("--prefix", action="append", default=[], help="select every live level starting with this")
    parser.add_argument("--asset", action="append", default=[], help="select one level by exact name")
    parser.add_argument("--target", default=BASE_REVISION, help="schema revision to write (default: the base's)")
    parser.add_argument("--member", help="zip member to read (default: the only one)")
    parser.add_argument("--expect", type=int, help="required number of selected levels")
    args = parser.parse_args()
    if not args.prefix and not args.asset:
        parser.error("at least one --prefix or --asset is required")

    def fail(code, message):
        print(f"compile_levels: {message}", file=sys.stderr)
        return code

    if args.schema not in REVISIONS or args.target not in REVISIONS:
        return fail(1, f"schema and target must be one of {', '.join(REVISIONS)}")
    if REVISIONS.index(args.schema) > REVISIONS.index(args.target):
        return fail(1, f"{args.schema} -> {args.target} is a downgrade")
    if args.out.exists() and (not args.out.is_dir() or any(args.out.iterdir())):
        return fail(1, f"{args.out} exists and is not an empty directory")
    try:
        filename, transport, receipt, lines = compile_levels(
            args.source, args.schema, args.target, args.prefix, args.asset, args.expect, args.member)
    except Refused as error:
        return fail(1, str(error))
    except BadInput as error:
        return fail(2, str(error))
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / filename).write_bytes(transport)
    (args.out / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(lines))
    print(f"converted {len(lines)} levels {args.schema} -> {args.target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
