"""Generate class defaults from the packaged stage-drop samples."""

import json
from argparse import ArgumentParser
from collections import defaultdict
from fractions import Fraction
from hashlib import sha256
from math import gcd
from pathlib import Path
from statistics import median

from ..const.filepath import OPENING_STAGE_DROP_CALIBRATION, OPENING_STAGE_DROP_DEFAULTS, RES_EXCEL_DIRPATH_CN


RELEASE_THRESHOLD: int = 1000
_MINIMUM_ROWS = 5
_PRIOR_RUNS = 100
_LICENSE = "https://creativecommons.org/licenses/by-nc/4.0/"
_PLAN_DEFAULTS = {
    "NORMAL|ALMOST|MATERIAL|TIER_3": (85, 80, 99),
    "NORMAL|USUAL|MATERIAL|TIER_3": (60, 50, 80),
    "NORMAL|OFTEN|MATERIAL|TIER_3": (37, 20, 50),
    "ADDITIONAL|OFTEN|MATERIAL|TIER_1": (30, 19, 46),
    "ADDITIONAL|OFTEN|MATERIAL|TIER_2": (30, 19, 46),
    "ADDITIONAL|SOMETIMES|MATERIAL|TIER_1": (8.5, 0.5, 28),
    "ADDITIONAL|SOMETIMES|MATERIAL|TIER_2": (8.5, 0.5, 28),
    "ADDITIONAL|SOMETIMES|MATERIAL|TIER_3": (1.5, 0.5, 3.5),
    "ADDITIONAL|SOMETIMES|MATERIAL|TIER_4": (10, 7.5, 20),
    "SPECIAL|SOMETIMES|MATERIAL|TIER_4": (3.5, 1.5, 5.5),
}


def drop_class_key(drop: dict, items: dict) -> str:
    rarity = items[drop["id"]]["rarity"] if drop["id"] in items else "-"
    return f'{drop["dropType"]}|{drop["occPercent"]}|{drop["type"]}|{rarity}'


def _pair(value):
    return [value.numerator, value.denominator]


def _plan_values(key):
    if key not in _PLAN_DEFAULTS:
        return None, None
    chance, low, high = (Fraction(str(percent)) / 100 for percent in _PLAN_DEFAULTS[key])
    return _pair(chance), [_pair(low), _pair(high)]


def _fields(value, *keys):
    return isinstance(value, dict) and value.keys() == set(keys)


def _probability(pair):
    return (isinstance(pair, list) and len(pair) == 2
            and all(type(value) is int for value in pair)
            and 0 <= pair[0] <= pair[1] and gcd(*pair) == 1)


def _validate_class(key, entry):
    parts = key.split("|")
    if len(parts) != 4 or not all(parts) or parts[1] == "ALWAYS":
        raise ValueError(f"Invalid class key: {key}")
    if not _fields(entry, "chance", "rows", "basis", "interval") or not _probability(entry["chance"]):
        raise ValueError(f"Invalid class entry: {key}")
    chance, interval = _plan_values(key)
    rows, basis = entry["rows"], entry["basis"]
    if entry["interval"] != interval or (interval is not None and not all(map(_probability, entry["interval"]))):
        raise ValueError(f"Invalid class interval: {key}")
    if type(rows) is int:
        if basis == "median" and rows >= _MINIMUM_ROWS:
            return
        if basis == "plan" and rows == 0 and entry["chance"] == chance:
            return
    raise ValueError(f"Invalid class basis or rows: {key}")


def load_defaults(path: Path) -> dict:
    defaults = json.loads(path.read_bytes())
    if isinstance(defaults, dict) and "defaultBelow" in defaults:
        raise ValueError("defaultBelow is obsolete")
    if not _fields(defaults, "schema", "provenance", "license", "source", "prior", "classes"):
        raise ValueError("Invalid defaults fields")
    if type(defaults["schema"]) is not int or defaults["schema"] != 1 or defaults["license"] != _LICENSE:
        raise ValueError("Invalid defaults schema or license")
    source = defaults["source"]
    if (not _fields(source, "table", "sha256", "minimumRows") or source["table"] != OPENING_STAGE_DROP_CALIBRATION
            or type(source["minimumRows"]) is not int or source["minimumRows"] != _MINIMUM_ROWS):
        raise ValueError("Invalid defaults source")
    digest = source["sha256"]
    if not isinstance(digest, str) or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
        raise ValueError("Invalid source SHA-256")
    provenance = defaults["provenance"]
    if (not isinstance(provenance, str) or not provenance.startswith("生成。")
            or any(part not in provenance for part in ("Penguin", "CC BY-NC 4.0", digest))):
        raise ValueError("Invalid defaults provenance")
    prior = defaults["prior"]
    if not _fields(prior, "runs") or type(prior["runs"]) is not int or prior["runs"] < 1:
        raise ValueError("prior.runs must be a positive integer")
    classes = defaults["classes"]
    if not isinstance(classes, dict) or _PLAN_DEFAULTS.keys() - classes.keys():
        raise ValueError("Invalid defaults classes")
    for key, entry in classes.items():
        _validate_class(key, entry)
    return defaults


def _build_defaults(table_bytes, items):
    stages = json.loads(table_bytes)["stages"]
    pool = defaultdict(list)
    for entries in stages.values():
        for name, row in entries.items():
            if ("sample" not in row or "range" in row or row.get("sourceStage") in stages
                    or row["band"] == "ALWAYS"):
                continue
            channel, item = name.split("/", 1)
            drop = {"dropType": channel, "id": item, "type": row["type"], "occPercent": row["band"]}
            pool[drop_class_key(drop, items)].append(Fraction(*row["sample"]))

    classes = {}
    for key in sorted(pool.keys() | _PLAN_DEFAULTS.keys()):
        rates = pool.get(key, ())
        chance, interval = _plan_values(key)
        if len(rates) >= _MINIMUM_ROWS:
            entry = {"chance": _pair(median(rates)), "rows": len(rates), "basis": "median", "interval": interval}
        elif chance is not None:
            entry = {"chance": chance, "rows": 0, "basis": "plan", "interval": interval}
        else:
            continue
        _validate_class(key, entry)
        classes[key] = entry

    digest = sha256(table_bytes).hexdigest()
    return {
        "schema": 1,
        "provenance": f"生成。Source table SHA-256: {digest}. Data: Penguin Statistics (penguin-stats.io), CC BY-NC 4.0.",
        "license": _LICENSE,
        "source": {"table": OPENING_STAGE_DROP_CALIBRATION, "sha256": digest, "minimumRows": _MINIMUM_ROWS},
        "prior": {"runs": _PRIOR_RUNS},
        "classes": classes,
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="OpenBachelorS checkout")
    parser.add_argument("--output", type=Path, help="Override the generated defaults path")
    parser.add_argument("--check", action="store_true", help="Compare with the regenerated defaults")
    args = parser.parse_args()
    path = args.output or args.root / OPENING_STAGE_DROP_DEFAULTS
    try:
        table_bytes = (args.root / OPENING_STAGE_DROP_CALIBRATION).read_bytes()
        items = json.loads((args.root / RES_EXCEL_DIRPATH_CN / "item_table.json").read_bytes())["items"]
        defaults = _build_defaults(table_bytes, items)
        contents = (json.dumps(defaults, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        if args.check:
            try:
                current = path.read_bytes()
            except FileNotFoundError:
                current = None
            if current != contents:
                print(f"Stage-drop defaults differ: {path}")
                return 1
            print(f"Stage-drop defaults match ({len(defaults['classes'])} classes)")
        else:
            path.write_bytes(contents)
            print(f"Wrote stage-drop defaults ({len(defaults['classes'])} classes): {path}")
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ZeroDivisionError) as error:
        parser.error(str(error))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
