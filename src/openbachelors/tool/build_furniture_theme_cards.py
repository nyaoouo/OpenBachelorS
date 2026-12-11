"""Write data/opening_furniture_theme_cards.json: store cards for the themes that have client art but no official card.

Run from the OBS checkout root. The art is read from the arts/shop/furngroup bundles the base manifest names.
"""

import json
import re
import sys
from argparse import ArgumentParser
from datetime import datetime
from hashlib import md5
from pathlib import Path
from struct import unpack_from
from zipfile import ZipFile

from ..const.filepath import BUILDING_DATA
from ..util.const_json_loader import const_json_loader
from ..util.gacha_bundle import read_bundle
from ..util.opening_furniture_shop import (
    FURNITURE_SHOP, THEME_CARDS, local_furniture_good_id, opening_furniture_catalog,
)
from ..util.stock_base import logical_name


BUNDLE_DIR = "arts/shop/furngroup/"
HUB = "arts/ui/furnitureicons/furni_icon_hub.ab"
ICON_PREFIX = "icon_furngroup_"
THEME_PREFIX = "furni_set_"


class MissingBundle(ValueError):
    """A bundle that none of the given packs holds."""


def named_strings(data, pattern):
    """Length-prefixed strings of decoded bundle data that `pattern` matches as a whole."""
    found = set()
    for match in pattern.finditer(data):
        start = match.start()
        if start < 4:
            continue
        size = unpack_from("<I", data, start - 4)[0]
        text = data[start:start + size]
        if len(text) == size and pattern.fullmatch(text):
            found.add(text.decode("ascii"))
    return found


def hub_icons(data):
    """Icon names as the hub's asset paths spell them; its sprites carry the lower-cased names."""
    paths = named_strings(data, re.compile(rb"Arts/UI/FurnitureIcons/furnGroup/icon_furngroup_[A-Za-z0-9_]+"))
    return {path.rsplit("/", 1)[1] for path in paths}


def derive_card(stem, data, icons):
    """Group id, icon and image list of one bundle's decoded data; ValueError when its names do not fit."""
    pattern = re.compile(re.escape(stem.encode()) + rb"(?:_[0-9]+)?", re.IGNORECASE)
    names = named_strings(data, pattern)
    spellings = {name[:len(stem)] for name in names}
    if len(spellings) != 1:
        raise ValueError(f"{stem}: expected one spelling of the sprite names, found {sorted(spellings) or 'none'}")
    group_id = spellings.pop()
    numbers = sorted(int(name[len(stem) + 1:]) for name in names if len(name) > len(stem))
    if not numbers or numbers != list(range(1, len(numbers) + 1)):
        raise ValueError(f"{stem}: the numbered sprites are {numbers}, not 1..n")
    wanted = {ICON_PREFIX + stem, ICON_PREFIX + stem + "_0"}
    icon = sorted(name for name in icons if name.lower() in wanted)
    if len(icon) != 1:
        raise ValueError(f"{stem}: expected one icon in the icon hub, found {icon or 'none'}")
    return {
        "groupId": group_id, "icon": icon[0],
        "imageList": [{"picId": f"{group_id}_{number}", "index": number - 1} for number in numbers],
    }


def resolve_stems(name, stems):
    pattern = re.compile(re.escape(name.lower()) + r"_[0-9]{4}(?:_[a-z0-9]+)?")
    return sorted(stem for stem in stems if pattern.fullmatch(stem))


class Source:
    """The furngroup bundles of a base manifest, read from local pack archives and checked against its md5."""

    def __init__(self, manifest, packs):
        self.entries = {logical_name(entry["name"]): entry for entry in manifest["abInfos"]}
        self.stems = {
            name[len(BUNDLE_DIR):-len(".ab")]
            for name in self.entries if name.startswith(BUNDLE_DIR) and name.endswith(".ab")
        }
        self.archives = [ZipFile(path) for path in packs]
        self.where = {}
        for archive in self.archives:
            for name in archive.namelist():
                self.where.setdefault(name, archive)

    def close(self):
        for archive in self.archives:
            archive.close()

    def read(self, name, strict=True):
        if name not in self.where:
            raise MissingBundle(f"{name} is in none of the given packs")
        raw = self.where[name].read(name)
        digest = self.entries[name]["md5"] if name in self.entries else None
        if isinstance(digest, str) and len(digest) == 32 and md5(raw).hexdigest() != digest:
            message = f"{name} differs from the base manifest (md5 {md5(raw).hexdigest()}, manifest {digest})"
            if strict:
                raise ValueError(message)
            print(f"warning: {message}", file=sys.stderr)
        return raw

    def load(self, stem):
        """Decoded data of a furngroup bundle and its source note."""
        name = f"{BUNDLE_DIR}{stem}.ab"
        raw = self.read(name)
        return bytes(read_bundle(raw)[2]), f"{name} md5 {self.entries[name]['md5']}"

    def icons(self):
        """Icon names of the icon hub; an older base's hub is accepted, as the icon set only grows."""
        return hub_icons(bytes(read_bundle(self.read(HUB, strict=False))[2]))


def build_cards(wanted, source, icons):
    """(cards, noArt, problems) for the theme ids in `wanted`."""
    cards, no_art, problems = {}, [], []
    for theme_id in wanted:
        if not theme_id.startswith(THEME_PREFIX):
            problems.append(f"{theme_id}: not a {THEME_PREFIX} theme id")
            continue
        found = resolve_stems(theme_id[len(THEME_PREFIX):], source.stems)
        if not found:
            no_art.append(theme_id)
        elif len(found) > 1:
            problems.append(f"{theme_id}: several bundles match: {found}")
        else:
            try:
                data, note = source.load(found[0])
                cards[theme_id] = {**derive_card(found[0], data, icons), "source": note}
            except ValueError as error:
                problems.append(f"{theme_id}: {error}")
    return cards, no_art, problems


def check_existing(shop, source, icons):
    """Derive each official group again: (exact count, skipped notes, other-case notes, problems)."""
    exact, skipped, other_case, problems = 0, [], [], []
    groups = list(shop["groups"].items())
    if "carouselGroups" in shop:
        groups += list(shop["carouselGroups"].items())
    seen = set()
    for group_id, group in groups:
        if group["themeId"] in seen:
            continue
        seen.add(group["themeId"])
        stem = group_id.lower()
        if stem not in source.stems:
            problems.append(f"{group_id}: no bundle in the manifest")
            continue
        if stem not in resolve_stems(group["themeId"][len(THEME_PREFIX):], source.stems):
            problems.append(f"{group_id}: the theme name does not resolve to its bundle")
            continue
        try:
            data, _ = source.load(stem)
            card = derive_card(stem, data, icons)
        except MissingBundle as error:
            skipped.append(f"{group_id}: {error}")
            continue
        except ValueError as error:
            problems.append(f"{group_id}: {error}")
            continue
        derived = json.dumps([card["icon"], card["imageList"]])
        recorded = json.dumps([group["icon"], group["imageList"]])
        if derived == recorded:
            exact += 1
        elif derived.lower() == recorded.lower():
            other_case.append(f"{group_id}: the client spells {card['icon']}, the data {group['icon']}")
        else:
            problems.append(f"{group_id}: derived {derived}, data has {recorded}")
    return exact, skipped, other_case, problems


def selling_themes(timestamp):
    """Theme ids with at least one piece the local rule sells at `timestamp`."""
    goods, _, _ = opening_furniture_catalog(timestamp)
    themes = const_json_loader[BUILDING_DATA]["customData"]["themes"]
    theme_of = {furniture_id: theme_id for theme_id, theme in themes for _, furniture_id in theme["furnitures"]}
    return sorted({
        theme_of[good["furniId"]] for good_id, good in goods.items()
        if good_id == local_furniture_good_id(good["furniId"]) and good["furniId"] in theme_of
    })


def render(cards, no_art):
    rows = sorted(cards.items())
    lines = ["{", '  "cards": {']
    lines += [
        f"    {json.dumps(theme_id)}: {json.dumps(row, ensure_ascii=False)}{',' if i < len(rows) else ''}"
        for i, (theme_id, row) in enumerate(rows, 1)
    ]
    lines += ["  },", f'  "noArt": {json.dumps(sorted(no_art))}', "}"]
    return "\n".join(lines) + "\n"


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True, help="hot_update_list.json of the current base")
    parser.add_argument("--pack", type=Path, action="append", required=True, help="lpack archive with bundles")
    parser.add_argument("--at", type=datetime.fromisoformat, required=True, help="ISO time with offset, sale check")
    args = parser.parse_args()
    if args.at.tzinfo is None:
        parser.error("--at needs a UTC offset")
    shop = json.loads(Path(FURNITURE_SHOP).read_bytes())
    official = {group["themeId"] for group in shop["groups"].values()}
    if "carouselGroups" in shop:
        official.update(group["themeId"] for group in shop["carouselGroups"].values())
    source = Source(json.loads(args.manifest.read_bytes()), args.pack)
    try:
        icons = source.icons()
        exact, skipped, other_case, problems = check_existing(shop, source, icons)
        wanted = [theme_id for theme_id in selling_themes(int(args.at.timestamp())) if theme_id not in official]
        cards, no_art, more = build_cards(wanted, source, icons)
    finally:
        source.close()
    problems += more
    print(
        f"{exact} official groups reproduced exactly, {len(other_case)} in other case, {len(skipped)} skipped, "
        f"{len(cards)} cards, {len(no_art)} without art"
    )
    for label, lines in (("skipped", skipped), ("other case", other_case), ("problem", problems)):
        for line in lines:
            print(f"{label}: {line}", file=sys.stderr)
    if problems:
        sys.exit(1)
    Path(THEME_CARDS).write_bytes(render(cards, no_art).encode("utf-8"))


if __name__ == "__main__":
    main()
