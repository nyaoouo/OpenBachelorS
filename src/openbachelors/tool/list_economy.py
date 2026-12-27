"""List the numbers of the play modes with value, layer and source; exit 1 when code and rows do not match or a tier is broken.

Reads are found in the syntax tree, as the literals of economy("<key>") and economy_values(...)["<key>"]. Any other
form is reported, because it cannot be followed. A file in modes/<mode>/<season>/ reads for that season, a file in
modes/<mode>/ for all of them; economy_values("<mode>", "<season>") names its own.
"""
import argparse
import ast
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
READERS = ("economy", "economy_values")
# These define or list the values and read none of their own.
SKIPPED = ("modes/run_economy.py", "tool/list_economy.py")


def literal(node):
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def called(node):
    """The reader a call goes to, else None."""
    if not isinstance(node, ast.Call):
        return None
    name = getattr(node.func, "id", None) or getattr(node.func, "attr", None)
    return name if name in READERS else None


def reads_in(tree, place):
    """(mode, season or None, key, line) of every read in a file; a part that is no literal is None."""
    parts = place.split("/")
    in_mode = parts[0] == "modes" and len(parts) > 2
    mode, season = (parts[1] if in_mode else None), (parts[2] if in_mode and len(parts) > 3 else None)
    subscripts = {id(node.value): literal(node.slice) for node in ast.walk(tree) if isinstance(node, ast.Subscript)}
    for node in ast.walk(tree):
        reader = called(node)
        if reader == "economy":
            yield mode, season, literal(node.args[0]) if node.args else None, node.lineno
        elif reader == "economy_values":
            named = [literal(arg) for arg in node.args[:2]] + [None, None]
            yield named[0] or mode, named[1] or season, subscripts.get(id(node)), node.lineno


def find_reads():
    """({(mode, season or None): {key: places}}, problems) of the package."""
    reads, problems = defaultdict(lambda: defaultdict(list)), []
    for path in sorted(ROOT.rglob("*.py")):
        place = path.relative_to(ROOT).as_posix()
        text = path.read_text("utf-8")
        if place in SKIPPED or "economy" not in text:
            continue
        for mode, season, key, line in reads_in(ast.parse(text), place):
            if key is None:
                problems.append(f"{place}:{line}: the key is no literal")
            elif mode is None:
                problems.append(f'{place}:{line}: {key}: the mode is unknown here; use economy_values("<mode>", ...)')
            else:
                reads[mode, season][key].append(f"{place}:{line}")
    return reads, problems


def mismatches(reads, seasons):
    """Reads without a row, core reads of a season's own key, and rows nobody reads."""
    from openbachelors.modes.run_economy import SHARED, economy_rows

    for (mode, season), keys in reads.items():
        rows = economy_rows(mode, season or SHARED)
        for key, places in keys.items():
            if key in rows:
                continue
            owners = [] if season else [one for one in seasons.get(mode, ()) if key in economy_rows(mode, one)]
            reason = f"a key of {', '.join(owners)} read outside it" if owners else f"no row for {season or SHARED}"
            yield f"{', '.join(places)}: {key}: {reason}"
    for mode, ids in seasons.items():
        core, shared = reads.get((mode, None), {}), economy_rows(mode, SHARED)
        read = set(core).union(*(keys for (where, _), keys in reads.items() if where == mode))
        yield from (f"{mode}/{SHARED}: {key}: nobody reads this row" for key in shared if key not in read)
        for season in ids:
            for key in economy_rows(mode, season):
                if key not in shared and key not in reads.get((mode, season), {}):
                    yield f"{mode}/{season}: {key}: nobody reads this row"


def tier_problems(mode, paths):
    """Tiers that cannot be chosen, and tier files that no tier uses."""
    from openbachelors.modes.run_economy import RUN_ECONOMY_DIR, TIER_FILE, TIERS, tier_choices

    tiers, folder = tier_choices(mode), f"{RUN_ECONOMY_DIR}{mode}/"
    if not tiers and f"{folder}{TIERS}.json" in paths:
        yield f"{mode}/{TIERS}: no usable tier"
    yield from (f"{mode} {tier['id']}: {tier['reason']}" for tier in tiers if not tier["available"])
    used = {f"{folder}{TIER_FILE}{tier['id']}.json" for tier in tiers[1:]}
    for path in sorted(paths):
        if path.startswith(folder + TIER_FILE) and path not in used:
            yield f"{path}: no tier uses this file"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--season", help="all values that hold in this season; without it the rows of every file")
    parser.add_argument("--tier", help="the values of this tier in place of the default ones, in every mode with tiers")
    args = parser.parse_args()
    season = args.season
    from openbachelors.modes.rlv2.economy_names import check_investigation_rows
    from openbachelors.modes.run_economy import (
        SHARED, check_economies, economy_rows, economy_seasons, preset_rows, tier_changes, tier_choices,
    )
    from openbachelors.util.const_json_loader import const_json_loader

    check_economies()
    check_investigation_rows()
    seasons = economy_seasons()
    # The id of a season without a file does not tell its mode.
    for mode in [mode for mode, ids in seasons.items() if season in ids] or seasons:
        ids, tier = seasons[mode], args.tier if tier_choices(mode) else None
        if args.tier and not tier:
            print(f"{mode} has no tiers: default values", file=sys.stderr)
        if tier and (reason := tier_changes(mode, tier)[1]):
            sys.exit(f"{mode} {tier}: {reason}")
        for one in [season] if season else [SHARED, *ids]:
            print(f"{mode} {one}")
            for key, row in economy_rows(mode, one, tier).items():
                if season or row.layer.split("/")[-1] == one:
                    value = json.dumps(row.value, default=dict, ensure_ascii=False)
                    print(f"  {key} = {value}  [{row.layer}; {row.source}]")
            for preset, rows in preset_rows(mode, one).items():
                print(f"{mode} {one} {preset}")
                for key, row in rows.items():
                    print(f"  {key} = {json.dumps(row.value, default=dict, ensure_ascii=False)}  [{row.source}]")
    reads, problems = find_reads()
    problems += mismatches(reads, seasons)
    for mode in seasons:
        problems += tier_problems(mode, const_json_loader.const_json_dict)
    for problem in problems:
        print(problem, file=sys.stderr)
    sys.exit(bool(problems))


if __name__ == "__main__":
    main()
