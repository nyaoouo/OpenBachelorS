"""Refresh the supplemental table from downloaded Penguin Statistics CN JSON."""

import asyncio
import json
from argparse import ArgumentParser
from collections import Counter, defaultdict
from datetime import UTC, datetime
from fractions import Fraction
from hashlib import sha256
from math import ceil, floor, gcd
from pathlib import Path
from time import time

from ..const.filepath import ITEM_TABLE, OPENING_STAGE_DROP_CALIBRATION, RETRO_TABLE, STAGE_TABLE, ZONE_TABLE


API = "https://penguin-stats.io/PenguinStats/api/v2"
SOURCE_FILES = {
    "penguin-cn-matrix-all.json": f"{API}/result/matrix?server=CN&show_closed_zones=true",
    "penguin-cn-pattern.json": f"{API}/result/pattern?server=CN&showAllPatterns=true",
    "penguin-cn-stages.json": f"{API}/stages?server=CN",
}
CHANNELS = {"NORMAL": "NORMAL_DROP", "ADDITIONAL": "EXTRA_DROP", "SPECIAL": "SPECIAL_DROP"}
MINIMUM_RUNS = 100
# Measured on CN 2026-12-07: openTime - startTs of rejected activity stages was 14400 s or 18000 s (maintenance end).
OPEN_DELAY_LIMIT_MS = 18_000_000


def matches_window(stage, observation, now_ms):
    close = stage["existence"]["CN"].get("closeTime")
    end = observation["end"]
    if close is None or end is None:
        # A run still open at the snapshot has no end yet.
        return close == end or (end is None and close > now_ms)
    # Some historical stages use an inclusive last second in the stage index.
    return abs(close - end) <= 1000


def matching_patterns(rows, stage, now_ms):
    if not rows:
        return ()
    first = rows[0]
    window = first["times"], first["start"], first["end"]
    if (first["times"] < MINIMUM_RUNS or not matches_window(stage, first, now_ms)
            or any((row["times"], row["start"], row["end"]) != window for row in rows)
            or not 0 < sum(row["quantity"] for row in rows) <= first["times"]):
        return ()
    return rows


def pattern_counts(rows, item_id):
    counts = Counter()
    for row in rows:
        amount = sum(drop["quantity"] for drop in row["pattern"]["drops"] if drop["itemId"] == item_id)
        counts[amount] += row["quantity"]
    return counts


def add_estimated_counts(counts, runs, mean, allowed):
    mean = min(max(mean, allowed[0]), allowed[-1])
    lower = max(count for count in allowed if count <= mean)
    upper = min(count for count in allowed if count >= mean)
    if lower == upper:
        counts[lower] += runs
    else:
        extra_chance = (mean - lower) / (upper - lower)
        counts = Counter({count: weight * extra_chance.denominator for count, weight in counts.items()})
        counts[lower] += runs * (extra_chance.denominator - extra_chance.numerator)
        counts[upper] += runs * extra_chance.numerator
    return counts


def anchor_to_matrix_mean(counts, mean, allowed):
    runs = counts.total()
    pattern_mean = Fraction(sum(count * weight for count, weight in counts.items()), runs)
    if pattern_mean == mean:
        return counts
    # Patterns include only single-run reports. Preserve their shape while matching all-run yield.
    endpoint = allowed[0] if pattern_mean > mean else allowed[-1]
    correction = (mean - pattern_mean) / (endpoint - pattern_mean)
    adjusted = Counter({
        count: weight * (correction.denominator - correction.numerator) for count, weight in counts.items()
    })
    adjusted[endpoint] += runs * correction.numerator
    return adjusted


def reduced_weights(counts):
    divisor = gcd(*counts.values())
    return sorted((count, weight // divisor) for count, weight in counts.items() if weight)


def observed_item(row, bounds, patterns, drop):
    quantity, times = row["quantity"], row["times"]
    mean = Fraction(quantity, times)
    minimum = int(drop["occPercent"] == "ALWAYS")
    maximum = max(minimum, ceil(mean))
    if bounds:
        minimum = max(minimum, bounds.get("lower", 0))
        maximum = bounds.get("upper", maximum)
    exceptions = set(bounds.get("exceptions", ())) if bounds else set()
    if not minimum <= mean <= maximum:
        return None

    result = {
        "type": drop["type"], "band": drop["occPercent"], "sample": [quantity, times],
        "window": [row["start"], row["end"]],
    }
    counts = pattern_counts(patterns, drop["id"])
    if not bounds:
        maximum = max(maximum, max(counts, default=0))
    allowed = [count for count in range(minimum, maximum + 1) if count not in exceptions]
    if not allowed or not allowed[0] <= mean <= allowed[-1]:
        return None
    if (any(count not in (floor(mean), ceil(mean)) for count in counts)
            and set(counts).issubset(allowed)):
        window = patterns[0]
        represented = counts.total()
        missing = window["times"] - represented
        if missing:
            # The API can return just the most common patterns. Fit only the remaining runs.
            known_units = sum(count * weight for count, weight in counts.items())
            remaining_mean = (mean * window["times"] - known_units) / missing
            counts = add_estimated_counts(counts, missing, remaining_mean, allowed)
        result["counts"] = reduced_weights(anchor_to_matrix_mean(counts, mean, allowed))
        result["pattern"] = [window["times"], represented, window["start"], window["end"]]
    elif floor(mean) in exceptions or ceil(mean) in exceptions:
        result["counts"] = reduced_weights(add_estimated_counts(Counter(), 1, mean, allowed))
    return result


def drop_table(stage):
    reward = stage["stageDropInfo"]
    if not reward or reward["completeRewards"] is not None:
        return None
    return Counter(
        (drop["type"], drop["id"], drop["dropType"], drop["occPercent"])
        for drop in reward["displayDetailRewards"] or ()
    )


def reuse_stage_rows(result, stages, retro, report):
    """Copy rows to `#s` and `_perm` stages whose drop table equals that of the stage they repeat."""
    for stage_id, stage in stages.items():
        base_id = stage_id.removesuffix("#s")
        if base_id == stage_id or stage_id in result:
            continue
        table = drop_table(stage)
        if table is None or base_id not in result or base_id not in stages:
            report["#s without source"] += 1
        elif table != drop_table(stages[base_id]):
            report["#s rejected"] += 1
        else:
            result[stage_id] = {
                key: {**row, "sourceStage": row.get("sourceStage", base_id)} for key, row in result[base_id].items()
            }
            report["#s reused"] += 1
    for stage_id, stage in retro.items():
        key = f"{stage_id}_perm"
        if key in result or not stage["zoneId"].startswith("permanent_") or stage_id not in stages:
            continue
        table = drop_table(stage)
        if table is None or stage_id not in result:
            report["_perm without source"] += 1
        elif table != drop_table(stages[stage_id]):
            report["_perm rejected"] += 1
        else:
            result[key] = {
                name: {**{k: v for k, v in row.items() if k != "stageWindow"},
                       "sourceStage": row.get("sourceStage", stage_id)}
                for name, row in result[stage_id].items()
            }
            report["_perm reused"] += 1


def generate_stages(root, matrix, patterns, penguin_stages, report=None, now_ms=None):
    now_ms = time() * 1000 if now_ms is None else now_ms
    stage_table = json.loads((root / STAGE_TABLE).read_bytes())
    stages = stage_table["stages"]
    windows = stage_table["stageValidInfo"]
    retro = json.loads((root / RETRO_TABLE).read_bytes())["stageList"]
    items = json.loads((root / ITEM_TABLE).read_bytes())["items"]
    weekly = json.loads((root / ZONE_TABLE).read_bytes())["weeklyAdditionInfo"]
    by_stage = defaultdict(dict)
    for row in matrix:
        by_stage[row["stageId"]][row["itemId"]] = row
    pattern_index = defaultdict(list)
    for row in patterns:
        pattern_index[row["stageId"]].append(row)

    result = {}
    for source in penguin_stages:
        source_id = source["stageId"]
        availability = source["existence"].get("CN", {})
        if not availability.get("exist"):
            continue
        stage_window = None
        if source_id.endswith("_perm"):
            stage_id = source_id
            stage = retro.get(source_id.removesuffix("_perm"))
        else:
            stage_id = source_id.removesuffix("_rep")
            stage = stages.get(stage_id)
            official = windows.get(stage_id)
            if stage and stage["stageType"] == "ACTIVITY" and official and official["endTs"] >= 0:
                start, end = official["startTs"], official["endTs"]
                remote_start, remote_end = availability.get("openTime"), availability.get("closeTime")
                if (remote_start is None or remote_end is None
                        or not -1000 <= remote_start - start * 1000 <= OPEN_DELAY_LIMIT_MS
                        or abs(end * 1000 - remote_end) > 1000):
                    continue
                stage_window = [start, end]
            elif source_id != stage_id:
                continue
        if not stage:
            continue
        reward = stage["stageDropInfo"]
        if not reward or reward["completeRewards"] is not None:
            continue
        display = [drop for drop in reward["displayDetailRewards"] or ()
                   if drop["dropType"] in CHANNELS]
        display_item_counts = Counter(drop["id"] for drop in display)
        source_drops = source.get("dropInfos", ())
        source_by_item = defaultdict(list)
        for drop in source_drops:
            source_by_item[drop.get("itemId")].append(drop)
        stage_patterns = matching_patterns(pattern_index.get(source_id, ()), source, now_ms)
        is_chip_stage = weekly.get(stage["zoneId"], {}).get("type") == "EVOLVE"
        for drop in display:
            item_id, channel = drop["id"], drop["dropType"]
            # The matrix totals all channels for an item. A duplicated ID cannot be split reliably.
            if (display_item_counts[item_id] != 1 or drop["type"] not in ("MATERIAL", "CARD_EXP")
                    or item_id not in items or items[item_id]["itemType"] != drop["type"]):
                continue
            if is_chip_stage and channel == "NORMAL" and drop["occPercent"] == "USUAL":
                continue
            source_rows = source_by_item[item_id]
            if source_drops and (len(source_rows) != 1 or source_rows[0]["dropType"] != CHANNELS[channel]):
                continue
            row = by_stage[source_id].get(item_id)
            if not row or row["times"] < MINIMUM_RUNS or not matches_window(source, row, now_ms):
                continue
            bounds = source_rows[0].get("bounds") if source_rows else None
            if entry := observed_item(row, bounds, stage_patterns, drop):
                if source_id != stage_id:
                    entry["sourceStage"] = source_id
                if stage_window:
                    entry["stageWindow"] = stage_window
                result.setdefault(stage_id, {})[f"{channel}/{item_id}"] = entry
    reuse_stage_rows(result, stages, retro, Counter() if report is None else report)
    return result


def validate_penguin_rows(stages):
    if not isinstance(stages, dict) or not stages:
        raise ValueError("Invalid statistical stages")
    for entries in stages.values():
        if not isinstance(entries, dict) or not entries:
            raise ValueError("Invalid statistical stage")
        for row in entries.values():
            units, runs = row["sample"]
            if type(units) is not int or units < 0 or type(runs) is not int or runs <= 0:
                raise ValueError("Invalid statistical drop sample")
            if not isinstance(row["type"], str) or not isinstance(row["band"], str) or "range" in row:
                raise ValueError("Invalid statistical drop annotation")
            if "stageWindow" in row:
                start, end = row["stageWindow"]
                if type(start) is not int or type(end) is not int or start > end:
                    raise ValueError("Invalid statistical stage window")
            if "counts" in row and (not row["counts"] or any(
                type(units) is not int or units < 0 or type(weight) is not int or weight <= 0
                for units, weight in row["counts"]
            )):
                raise ValueError("Invalid statistical drop counts")


def build_penguin_calibration(root, sources, previous_row_count=0, report=None, now_ms=None):
    matrix, patterns, stage_list = (json.loads(source) for source in sources)
    matrix, patterns = matrix["matrix"], patterns["pattern_matrix"]
    if any(not isinstance(rows, list) or not rows for rows in (matrix, patterns, stage_list)):
        raise ValueError("Incomplete Penguin Statistics response")
    stages = generate_stages(root, matrix, patterns, stage_list, report, now_ms)
    packaged = json.loads((root / OPENING_STAGE_DROP_CALIBRATION).read_bytes())["stages"]
    packaged_row_count = sum("sample" in row for rows in packaged.values() for row in rows.values())
    row_count = sum(map(len, stages.values()))
    if not row_count or row_count * 2 < max(packaged_row_count, previous_row_count):
        raise ValueError(f"Too few matched Penguin Statistics rows: {row_count}")
    validate_penguin_rows(stages)
    return stages


def write_table(path, table, stages):
    from ..util.resource_publications import write_atomic

    # One record per line keeps generated changes readable in Git.
    header = json.dumps(table, ensure_ascii=False, indent=2)
    lines = [header.removesuffix("\n}") + ',', '  "stages": {']
    for stage_id, entries in sorted(stages.items()):
        lines.append(f'    {json.dumps(stage_id)}: {{')
        for key, row in sorted(entries.items()):
            lines.append(f'      {json.dumps(key)}: {json.dumps(row, ensure_ascii=False)},')
        lines[-1] = lines[-1].removesuffix(",")
        lines.append("    },")
    lines[-1] = lines[-1].removesuffix(",")
    lines.extend(["  }", "}", ""])
    write_atomic(path, "\n".join(lines).encode("utf-8"))


def require_legacy_schema(table):
    if table.get("schema", 1) >= 2:
        raise SystemExit("Use openbachelors.tool.stage_drop_table for schema 2 and later.")


def build_packaged_snapshot(root, path, sources, snapshot_at):
    table = json.loads((root / OPENING_STAGE_DROP_CALIBRATION).read_bytes())
    require_legacy_schema(table)
    manual = table.pop("stages")
    report = Counter()
    calibrated = build_penguin_calibration(root, sources, report=report, now_ms=snapshot_at.timestamp() * 1000)
    for stage_id, entries in manual.items():
        for key, row in entries.items():
            if "range" in row:
                calibrated.setdefault(stage_id, {})[key] = row
    table["penguin"] = {
        "provenance": "生成。Data: Penguin Statistics (penguin-stats.io), CC BY-NC 4.0.",
        "license": "https://creativecommons.org/licenses/by-nc/4.0/",
        "server": "CN", "snapshotDate": snapshot_at.date().isoformat(),
        "updatedAt": int(snapshot_at.timestamp()), "minimumRuns": MINIMUM_RUNS,
        "sources": {
            name: {"url": url, "sha256": sha256(contents).hexdigest()}
            for (name, url), contents in zip(SOURCE_FILES.items(), sources, strict=True)
        },
        "sample": "[total units, runs]. window is [start, end) in epoch milliseconds.",
        "counts": "[units, weight] pairs. Single-run patterns shape the distribution, anchored to the all-run matrix mean within known bounds.",
        "pattern": "[total single runs, represented single runs, start, end] for the pattern sample.",
        "stageWindow": "[start, end] of the official limited stage, in epoch seconds.",
    }
    write_table(path, table, calibrated)
    print(f"{len(calibrated)} stages, {sum(map(len, calibrated.values()))} calibrated items")
    for name, count in sorted(report.items()):
        print(f"{name}: {count}")


async def fetch_release_sources():
    import httpx

    from ..util.opening_drop_refresh import download_drop_sources

    async with httpx.AsyncClient() as client:
        return await download_drop_sources(client)


def main():
    parser = ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--download", action="store_true", help="Fetch the three public CN API datasets once")
    source.add_argument("--snapshots", type=Path, help="Directory containing the three public API JSON files")
    parser.add_argument("--snapshot-at", type=datetime.fromisoformat, help="Download time with timezone in ISO 8601")
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="OpenBachelorS checkout")
    parser.add_argument("--output", type=Path, help="Override the generated table path")
    args = parser.parse_args()
    require_legacy_schema(json.loads((args.root / OPENING_STAGE_DROP_CALIBRATION).read_bytes()))
    if args.download:
        if args.snapshot_at is not None:
            parser.error("--snapshot-at requires local --snapshots")
        sources = asyncio.run(fetch_release_sources())
        snapshot_at = datetime.now(UTC)
    else:
        if args.snapshot_at is None or args.snapshot_at.utcoffset() is None:
            parser.error("--snapshots requires --snapshot-at with a timezone")
        sources = [(args.snapshots / name).read_bytes() for name in SOURCE_FILES]
        snapshot_at = args.snapshot_at.astimezone(UTC)
    path = args.output or args.root / OPENING_STAGE_DROP_CALIBRATION
    build_packaged_snapshot(args.root, path, sources, snapshot_at)


if __name__ == "__main__":
    main()
