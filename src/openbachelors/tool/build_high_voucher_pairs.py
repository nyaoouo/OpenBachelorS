"""Merge the 高级凭证区 standard operator pairs of PRTS 卡池一览 raw pages into data/opening_high_voucher_shop.json."""

import json
import re
import sys
from argparse import ArgumentParser
from datetime import datetime, timedelta, timezone
from pathlib import Path

from ..const.filepath import CHARACTER_TABLE, GACHA_TABLE


DATA_FILE = "data/opening_high_voucher_shop.json"
# PRTS marks the sold operator of each rarity with shop=1 in the standard tables.
MARK = "shop=1"
RARITIES = ("TIER_6", "TIER_5")
WINDOW_SECONDS = 14 * 86400 - 1
CN_TIME = timezone(timedelta(hours=8))


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def parse_rows(text):
    """Yield (open timestamp, [six-star cell, five-star cell]) for each table row with a mark on either cell."""
    for chunk in re.split(r"\n\|-\n", text):
        lines = chunk.strip().split("\n")
        window = re.match(r"\|(\d{4}-\d\d-\d\d \d\d:\d\d)~<br/>", lines[2]) if len(lines) >= 5 else None
        if window is not None and any(MARK in cell for cell in lines[3:5]):
            opened = datetime.strptime(window.group(1), "%Y-%m-%d %H:%M").replace(tzinfo=CN_TIME)
            yield int(opened.timestamp()), lines[3:5]


def resolve_pair(cells, by_name, characters):
    pair = []
    for cell, rarity in zip(cells, RARITIES):
        names = re.findall(r"干员头像\|([^|}]+)\|" + re.escape(MARK) + r"\}\}", cell)
        if len(names) != 1 or len(by_name.get(names[0], ())) != 1:
            raise ValueError(f"cannot resolve a single {rarity} operator from {names}")
        char_id = by_name[names[0]][0]
        if characters[char_id]["rarity"] != rarity:
            raise ValueError(f"{names[0]} is not {rarity}")
        pair.append(char_id)
    return pair


def merge_pairs(root, pages):
    characters = load_json(root / CHARACTER_TABLE)
    by_name = {}
    for char_id, row in characters.items():
        if char_id.startswith("char_"):
            by_name.setdefault(row["name"], []).append(char_id)
    pools = {
        pool["openTime"]: pool for pool in load_json(root / GACHA_TABLE)["gachaPoolClient"]
        if pool["gachaRuleType"] == "DOUBLE"
    }
    data = load_json(root / DATA_FILE)
    unknown = set(data) - {"standardPairs", "standardShelves"}
    if unknown:
        raise ValueError(f"{DATA_FILE} has keys this tool does not render: {sorted(unknown)}")
    report = []
    for page in pages:
        for timestamp, cells in parse_rows(page.read_text(encoding="utf-8")):
            pool = pools.get(timestamp)
            if pool is None or pool["endTime"] != timestamp + WINDOW_SECONDS:
                report.append(f"{page.name}: no local pool opens at {timestamp}")
                continue
            if not all(MARK in cell for cell in cells):
                report.append(f"{page.name}: {pool['gachaPoolId']} has {MARK} on one rarity cell only")
                continue
            pair = resolve_pair(cells, by_name, characters)
            old = data["standardPairs"].get(pool["gachaPoolId"])
            if old is not None and old != pair:
                report.append(f"{pool['gachaPoolId']}: {old} -> {pair}")
            data["standardPairs"][pool["gachaPoolId"]] = pair
    opened = {pool["gachaPoolId"]: time for time, pool in pools.items()}
    data["standardPairs"] = dict(sorted(data["standardPairs"].items(), key=lambda item: opened.get(item[0], 0)))
    return data, report


def render(data):
    lines = ["{", '  "standardPairs": {']
    pairs = list(data["standardPairs"].items())
    for position, (pool_id, pair) in enumerate(pairs, 1):
        lines.append(f'    "{pool_id}": {json.dumps(pair)}{"," if position < len(pairs) else ""}')
    lines += ["  },", '  "standardShelves": {']
    shelves = list(data["standardShelves"].items())
    for position, (pool_id, rows) in enumerate(shelves, 1):
        lines.append(f'    "{pool_id}": [')
        lines += [f"      {json.dumps(row)}{',' if i < len(rows) else ''}" for i, row in enumerate(rows, 1)]
        lines.append("    ]" + ("," if position < len(shelves) else ""))
    lines += ["  }", "}"]
    return "\n".join(lines) + "\n"


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("pages", nargs="+", type=Path, help="Raw wikitext pages (index.php?title=...&action=raw)")
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="OpenBachelorS checkout")
    args = parser.parse_args()
    data, report = merge_pairs(args.root, args.pages)
    (args.root / DATA_FILE).write_bytes(render(data).encode("utf-8"))
    print(f"{len(data['standardPairs'])} standard pairs")
    for line in report:
        print(line, file=sys.stderr)


if __name__ == "__main__":
    main()
