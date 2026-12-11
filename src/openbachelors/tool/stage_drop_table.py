"""Build and review the packaged stage-drop table from local snapshots."""

import json
import os
import re
import sys
from argparse import ArgumentParser
from collections import Counter
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from fractions import Fraction
from hashlib import sha256
from math import floor
from pathlib import Path
from tempfile import TemporaryDirectory

from ..const.filepath import (
    ITEM_TABLE, OPENING_STAGE_DROP_CALIBRATION, OPENING_STAGE_DROP_DEFAULTS, RETRO_TABLE, STAGE_TABLE, ZONE_TABLE,
)
from ..util.opening_hand_table import HAND_SECTIONS, validate_hand_sections
from ..util.resource_publications import write_atomic
from .generate_stage_drop_calibration import CHANNELS, SOURCE_FILES, write_table
from .stage_drop_defaults import RELEASE_THRESHOLD, drop_class_key, load_defaults
from .stage_drop_fit import _materializable_groups, _own_shape, _stage_window, fit_stage, item_allocations, load_evidence


_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
_VERSION = re.compile(r"[0-9]{8}-[0-9a-f]{8}")
_SHA256 = re.compile(r"[0-9a-f]{64}")
_DIAGNOSTICS = ("otherWindow", "otherRegion", "duplicate", "unmatchedStage")
_INPUT_ERRORS = (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError, ZeroDivisionError)


def _hash(contents):
    return sha256(contents).hexdigest()


def _version(stages, at):
    date = _EPOCH + timedelta(seconds=at)
    canonical = json.dumps(stages, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return f"{date.year:04d}{date.month:02d}{date.day:02d}-{_hash(canonical)[:8]}"


def _integer(value, minimum=0):
    return type(value) is int and value >= minimum


def _pair(value, first=0, second=1):
    return (isinstance(value, list) and len(value) == 2
            and _integer(value[0], first) and _integer(value[1], second))


def _ratio(pair):
    if _pair(pair):
        fraction = Fraction(*pair)
        if [fraction.numerator, fraction.denominator] == pair:
            return fraction
    raise ValueError(f"Invalid reduced fraction: {pair!r}")


def _value(row):
    if "range" in row:
        bounds = row["range"]
        if _pair(bounds, second=0) and bounds[0] <= bounds[1]:
            return "range", Fraction(sum(bounds), 2)
    elif "counts" in row:
        counts = row["counts"]
        if (isinstance(counts, list) and counts and all(_pair(pair) for pair in counts)
                and len({units for units, _ in counts}) == len(counts)):
            return "counts", Fraction(sum(units * weight for units, weight in counts),
                                      sum(weight for _, weight in counts))
    elif "mean" in row:
        return "mean", _ratio(row["mean"])
    elif _pair(row.get("sample")):
        return "sample", Fraction(*row["sample"])
    raise ValueError("Invalid or missing drop value")


def _validate_row(name, row, version, mode, prior_runs):
    channel, separator, item = name.partition("/")
    if not separator or not item or "/" in item or not isinstance(row["type"], str):
        raise ValueError("Invalid row name or type")
    form, expected = _value(row)
    for field in ("range", "counts", "mean", "sample"):
        if field in row and field != form:
            _value({field: row[field]})
    if channel == "ITEM":
        bands, caps, floors, split = (row[field] for field in ("bands", "caps", "floors", "split"))
        if (not 2 <= len(bands) or not bands.keys() <= CHANNELS.keys() or caps.keys() != bands.keys()
                or floors.keys() != bands.keys()
                or not all(isinstance(band, str) for band in bands.values())
                or not all(_integer(cap, 1) for cap in caps.values())
                or not all(_integer(minimum, int(bands[key] == "ALWAYS")) and minimum <= caps[key]
                           for key, minimum in floors.items())
                or not isinstance(split, list) or not split
                or not all(isinstance(pair, list) and len(pair) == 2 and pair[0] in bands
                           and _integer(pair[1], 1) for pair in split)
                or len({key for key, _ in split}) != len(split)
                or ("assumption" in row and not isinstance(row["assumption"], str))):
            raise ValueError("Invalid ITEM allocation")
        always_count = sum(band == "ALWAYS" for band in bands.values())
        least = min(units for units, _ in row["counts"]) if form == "counts" else floor(expected)
        if form == "range":
            least = row["range"][0]
        if least < always_count:
            raise ValueError("ITEM value can draw fewer units than its ALWAYS channels")
        always = bool(always_count)
    elif channel not in CHANNELS or not isinstance(row["band"], str):
        raise ValueError("Invalid channel or band")
    else:
        always = row["band"] == "ALWAYS"

    basis = row.get("basis")
    if "basis" not in row or basis in ("manual", "published"):
        if "fit" in row or ("range" not in row and "sample" not in row):
            raise ValueError("Invalid carried row")
        return
    fit = row["fit"]
    runs, since, k = fit["runs"], fit["since"], fit["k"]
    if (not _integer(runs) or not isinstance(fit["class"], str) or not fit["class"]
            or not _VERSION.fullmatch(since) or (mode == "correct" and since != version)
            or form not in ("counts", "mean") or "range" in row):
        raise ValueError("Invalid fit")
    if basis == "weighted":
        if not _integer(k, 1) or (since == version and k != prior_runs):
            raise ValueError("Invalid fitted prior strength")
    elif k is not None:
        raise ValueError("Invalid fitted prior strength")
    prior = None if fit["prior"] is None else _ratio(fit["prior"])
    if basis == "default" and runs == 0 and "sample" not in row:
        fitted = prior
    elif basis in ("weighted", "sample") and runs and _pair(row.get("sample")) and row["sample"][1] == runs:
        quantity = row["sample"][0]
        if basis == "weighted" and not always and prior is not None:
            fitted = (quantity + k * prior) / (runs + k)
        elif basis == "sample" and always and prior is None:
            fitted = Fraction(quantity, runs)
        else:
            raise ValueError("Invalid fitted prior")
    else:
        raise ValueError("Invalid fitted runs or basis")
    if fitted != expected:
        raise ValueError("Value does not match fit evidence")


def validate_table(table: dict, *, hand: bool = True) -> None:
    """Validate a schema-2 table and its version against the written rows; hand=True also checks the hand sections."""
    try:
        metadata, stages = table["table"], table["stages"]
        version, mode, at, prior_runs = (metadata[key] for key in ("version", "mode", "at", "priorRuns"))
        if (type(table["schema"]) is not int or table["schema"] != 2 or not _VERSION.fullmatch(version)
                or mode not in ("fit", "release", "correct") or not _integer(at, -62135596800)
                or at > 253402300799 or metadata["threshold"] != RELEASE_THRESHOLD
                or not _integer(prior_runs, 1) or "defaultBelow" in metadata):
            raise ValueError("Invalid table metadata")
        previous = metadata["previous"]
        if (previous["version"] is not None and not _VERSION.fullmatch(previous["version"])
                or not _SHA256.fullmatch(previous["sha256"]) or not _SHA256.fullmatch(metadata["defaults"]["sha256"])
                or not all(_integer(metadata["changes"][key]) for key in ("stages", "rows"))
                or not isinstance(metadata["inputs"], list)):
            raise ValueError("Invalid table provenance or changes")
        for source in metadata["inputs"]:
            if (not all(isinstance(source[key], str) for key in ("name", "url", "license"))
                    or not _SHA256.fullmatch(source["sha256"])
                    or source["retrievedAt"] is not None and not isinstance(source["retrievedAt"], str)):
                raise ValueError("Invalid snapshot provenance")
        inventory = metadata["inventory"]
        if (not isinstance(inventory, list) or not all(isinstance(key, str) and key for key in inventory)
                or inventory != sorted(set(inventory))):
            raise ValueError("Invalid table inventory")
        settled = set(inventory)
        digest_stages = {}
        for stage, rows in stages.items():
            digest_rows = digest_stages[stage] = {}
            for name, row in rows.items():
                try:
                    _validate_row(name, row, version, mode, prior_runs)
                except _INPUT_ERRORS as error:
                    raise ValueError(f"{stage} {name}: {error}") from error
                fit = row.get("fit")
                if fit and fit["since"] == version:
                    if stage not in settled:
                        raise ValueError(f"Table inventory omits fitted stage {stage}")
                    digest_rows[name] = {**row, "fit": {**fit, "since": ""}}
                else:
                    digest_rows[name] = row
        if _version(digest_stages, at) != version:
            raise ValueError("Table version does not match stages")
    except (KeyError, TypeError, AttributeError, OverflowError) as error:
        raise ValueError(f"Invalid drop table: {error}") from error
    if hand:
        validate_hand_sections(table)


def _row_differences(before, after):
    for stage in sorted(before.keys() | after.keys()):
        old, new = before.get(stage, {}), after.get(stage, {})
        for name in sorted(old.keys() | new.keys()):
            if old.get(name) != new.get(name):
                yield {"stage": stage, "row": name, "before": old.get(name), "after": new.get(name)}


def scope_violations(mode, current, candidate, allowed: dict[str, set[str]]) -> list[dict]:
    """Return every table change outside the allowed rows and metadata."""
    violations = [
        change for change in _row_differences(current["stages"], candidate["stages"])
        if change["row"] not in allowed.get(change["stage"], ())
    ]
    for field in sorted((current.keys() | candidate.keys()) - {"schema", "table", "stages"}):
        if current.get(field) != candidate.get(field) or (field in current) != (field in candidate):
            violations.append({"stage": None, "row": field, "before": current.get(field), "after": candidate.get(field)})
    return violations


def _read_client(root):
    return tuple(json.loads((root / name).read_bytes()) for name in (STAGE_TABLE, RETRO_TABLE, ITEM_TABLE, ZONE_TABLE))


def _released(client, at):
    stage_table, retro, item_table, zone_table = client
    names, windows, kinds, missing_windows = {}, {}, {}, []
    stages = {}
    for key, stage in stage_table["stages"].items():
        kind = stage["stageType"]
        if kind in ("MAIN", "SUB", "DAILY"):
            stages[key], kinds[key] = stage, "main"
        elif kind == "ACTIVITY":
            window = _stage_window(stage, stage_table["stageValidInfo"].get(key))
            if not window or window[0] < 0:
                missing_windows.append(key)
            elif window[0] <= at:
                stages[key], kinds[key], windows[key] = stage, "event", window

    acts = retro["retroActList"]
    zones = {zone for zone, act in retro["zoneToRetro"].items()
             if acts[act]["startTime"] <= at and acts[act]["customActType"] != "TYPE_MAINSS"}
    for key, stage in retro["stageList"].items():
        zone = stage["zoneId"]
        if zone in zones and stage["code"] != "IS-QT":
            key = f"{stage['stageId']}_perm" if zone.startswith("permanent_") else stage["stageId"]
            stages[key], kinds[key] = stage, "retro"

    for key, stage in stages.items():
        groups = _materializable_groups(stage, item_table["items"], zone_table["weeklyAdditionInfo"])
        if groups:
            names[key] = {f"{drops[0]['dropType'] if len(drops) == 1 else 'ITEM'}/{item}": drops
                          for item, drops in groups.items()}
    return names, windows, kinds, sorted(missing_windows)


def _mismatch(stage, name, row, names, windows):
    if stage not in names:
        return "stage"
    drops = names[stage].get(name)
    if not drops or any(row.get("type") != drop["type"] for drop in drops):
        return "row"
    if len(drops) == 1:
        matches = row.get("band") == drops[0]["occPercent"]
    else:
        matches = row.get("bands") == {drop["dropType"]: drop["occPercent"] for drop in drops}
    if not matches:
        return "row"
    if "stageWindow" in row and (stage not in windows or row["stageWindow"] != windows[stage]):
        return "stageWindow"
    return None


def _mismatches(stages, names, windows):
    return {(stage, name): reason for stage, rows in sorted(stages.items()) for name, row in sorted(rows.items())
            if (reason := _mismatch(stage, name, row, names, windows))}


def _new_versions(names, windows, previous_inventory, current, previous):
    new = names.keys() - previous_inventory
    for key in names.keys() & windows.keys():
        for table in (current, previous):
            if any(name in names[key] and "range" not in row and "stageWindow" in row
                   and row["stageWindow"] != windows[key] for name, row in table.get(key, {}).items()):
                new.add(key)
    return new


def _instant(iso):
    parsed = datetime.fromisoformat(iso)
    if parsed.utcoffset() is None:
        raise ValueError("A time zone is required")
    instant = parsed - _EPOCH
    seconds = instant.days * 86400 + instant.seconds
    if not -62135596800 <= seconds <= 253402300799:
        raise ValueError("Instant is outside the supported UTC date range")
    return seconds, seconds * 1000 + instant.microseconds // 1000


def _listed_keys(path, names):
    keys = set(path.read_text(encoding="utf-8").splitlines())
    if not keys or keys - names.keys():
        raise ValueError("Every --keys entry must name a released stage")
    return keys


def _schema(table):
    if "schema" not in table:
        return 1
    if type(table["schema"]) is int and table["schema"] == 2:
        return 2
    raise ValueError("The only supported explicit schema is 2")


def _correct_rows(stages, keys):
    for key, rows in stages.items():
        for name, row in rows.items():
            if "fit" in row or "basis" in row or name.startswith("ITEM/"):
                raise ValueError(f"Schema 1 includes fitted or ITEM row {key} {name}")
            if key in keys and "range" not in row and not _pair(row.get("sample")):
                raise ValueError(f"Invalid published sample for {key} {name}")


def _fit_candidates(mode, stages, keys, names, mismatched, evidence):
    updates, allowed, refusals = {}, {}, []
    for key in sorted(keys):
        current = stages.get(key, {})
        eligible = set()
        for name in names[key]:
            row = current.get(name)
            mismatch = (key, name) in mismatched
            if row is None or ("range" not in row and (mode != "correct" or
                               (not mismatch and row["band"] != "ALWAYS" and row["sample"][1] < RELEASE_THRESHOLD))):
                eligible.add(name)
        stage_evidence = replace(
            evidence, current={key: {name: current[name] for name in eligible & current.keys()
                                    if (key, name) not in mismatched}},
        )
        rows, _ = fit_stage(key, stage_evidence, since="")
        for name in sorted(eligible):
            fitted = rows[name]
            if mode == "release" and fitted["fit"]["runs"] >= RELEASE_THRESHOLD:
                if name not in current or (key, name) in mismatched:
                    refusals.append(f"{key} {name}: fit it in a development unit first")
                continue
            updates.setdefault(key, {})[name] = fitted
            allowed.setdefault(key, set()).add(name)
    return updates, allowed, refusals


def _fraction_text(value):
    return f"{value.numerator}/{value.denominator}"


def _item_channels(row, classes):
    channels = [channel for channel in CHANNELS if channel in row["bands"]]
    distribution = _own_shape(_value(row)[1], row.get("counts"))
    allocations = {total: item_allocations(row, total) for total in distribution}
    result = {}
    for index, (channel, cls) in enumerate(zip(channels, row["fit"]["class"].split("+"), strict=True)):
        chance = expected = forced = possible = Fraction(0)
        for total, share in distribution.items():
            outcomes = allocations[total]
            paid = sum(weight for units, weight in outcomes.items() if units[index])
            chance += share * paid
            expected += share * sum(units[index] * weight for units, weight in outcomes.items())
            if paid == 1:
                forced += share
            if paid > 0:
                possible += share
        interval = classes.get(cls, {}).get("interval")
        exception = None
        if interval is not None:
            lo, hi = (Fraction(*bound) for bound in interval)
            if not lo <= chance <= hi:
                exception = "caps" if forced > hi or possible < lo else "split"
            interval = [_fraction_text(lo), _fraction_text(hi)]
        result[channel] = {"class": cls, "chance": _fraction_text(chance), "expected": _fraction_text(expected),
                           "forced": _fraction_text(forced), "possible": _fraction_text(possible),
                           "interval": interval, "exception": exception}
    return result


def _report_value(row):
    if row is None:
        return None
    form, expected = _value(row)
    return {"form": form, "expected": _fraction_text(expected)}


def _change(change, why):
    before, after = change["before"], change["after"]
    row = after or before or {}
    return {
        **change, "before": _report_value(before), "after": _report_value(after),
        "runs": row.get("fit", {}).get("runs", row.get("sample", [0, 0])[1]),
        "basis": row.get("basis", "manual" if "range" in row else "published"), "why": why,
    }


def _summarize(changes, names, kinds, items):
    by_class, by_kind, by_basis = {}, {}, Counter()
    for change in changes:
        stage, name = change["stage"], change["row"]
        drops = names[stage][name]
        cls = "+".join(drop_class_key(drop, items) for drop in drops)
        totals = by_class.setdefault(cls, {"rows": 0, "expectedBefore": Fraction(0), "expectedAfter": Fraction(0)})
        totals["rows"] += 1
        for side, field in (("before", "expectedBefore"), ("after", "expectedAfter")):
            if change[side] is not None:
                totals[field] += Fraction(change[side]["expected"])
        kind = by_kind.setdefault(kinds[stage], {"stages": set(), "rows": 0})
        kind["stages"].add(stage)
        kind["rows"] += 1
        by_basis[change["basis"]] += 1
    for totals in by_class.values():
        for field in ("expectedBefore", "expectedAfter"):
            totals[field] = _fraction_text(totals[field])
    for kind in by_kind.values():
        kind["stages"] = len(kind["stages"])
    return {"byClass": by_class, "byKind": by_kind, "byBasis": dict(by_basis)}


def _report(mode):
    return {
        "mode": mode, "result": "error", "reason": None, "at": None, "previousAt": None,
        "table": {"before": None, "after": None, "version": None}, "inputs": [], "newVersions": [],
        "auto": [], "carried": [], "outOfScope": [], "mismatched": [], "itemChannels": [],
        "diagnostics": dict.fromkeys(_DIAGNOSTICS, 0),
        "summary": {"byClass": {}, "byKind": {}, "byBasis": {}}, "hand": [],
    }


def _hand_records(previous, current):
    records = []
    for name in HAND_SECTIONS:
        if name not in previous and name not in current:
            continue
        before, after = previous.get(name, {}), current.get(name, {})
        fields = sorted(key for key in before.keys() | after.keys()
                        if (key in before) != (key in after) or before[key] != after[key])
        if name not in previous:
            change = "added"
        elif name not in current:
            change = "removed"
        else:
            change = "changed" if fields else "same"
        old, new = before.get("stages"), after.get("stages")
        entries = None
        if isinstance(old, dict) or isinstance(new, dict):
            old, new = old if isinstance(old, dict) else {}, new if isinstance(new, dict) else {}
            entries = {"added": sorted(new.keys() - old.keys()), "removed": sorted(old.keys() - new.keys()),
                       "changed": sorted(key for key in old.keys() & new.keys() if old[key] != new[key])}
        records.append({"section": name, "change": change, "fields": fields, "entries": entries})
    return records


def _write_report(directory, report, missing_windows):
    lines = ["# Stage drop table", ""]

    def section(title, fields, rows):
        lines.extend([f"## {title}", "", "| " + " | ".join(fields) + " |",
                      "| " + " | ".join("---" for _ in fields) + " |"])
        for row in rows:
            cells = [json.dumps(cell, ensure_ascii=False) if not isinstance(cell, str) else cell for cell in row]
            lines.append("| " + " | ".join(cell.replace("|", r"\|").replace("\n", "<br>") for cell in cells) + " |")
        lines.append("")

    summary = report["summary"]
    section("By class", ("Class", "Rows", "Expected before", "Expected after"),
            ([key, *value.values()] for key, value in sorted(summary["byClass"].items())))
    section("By kind", ("Kind", "Stages", "Rows"),
            ([key, *value.values()] for key, value in sorted(summary["byKind"].items())))
    section("By basis", ("Basis", "Rows"), sorted(summary["byBasis"].items()))
    section("Run", ("Field", "Value"), ((key, report[key]) for key in ("mode", "result", "reason", "at", "previousAt")))
    section("Table", ("Field", "Value"), report["table"].items())
    section("Hand sections against the previous table", ("Section", "Change", "Fields", "Added", "Removed", "Changed"),
            ((record["section"], record["change"], ", ".join(record["fields"]),
              *(str(len(record["entries"][key])) if record["entries"] else "-" for key in ("added", "removed", "changed")))
             for record in report["hand"] if record["change"] != "same"))
    section("Inputs", ("Name", "URL", "SHA-256", "Retrieved at", "License"),
            (value.values() for value in report["inputs"]))
    section("New versions", ("Stage",), ((stage,) for stage in report["newVersions"]))
    for key in ("auto", "carried", "outOfScope"):
        fields = ("stage", "row", "before", "after", "runs", "basis", "why")
        section(key, fields, (tuple(change[field] for field in fields) for change in report[key]))
    automatic = {(change["stage"], change["row"]): change for change in report["auto"]}

    def item_exceptions():
        for item in report["itemChannels"]:
            stage, row = item["stage"], item["row"]
            change = automatic[stage, row]
            for channel, rates in item["channels"].items():
                if rates["exception"]:
                    percentages = [f"{100 * float(Fraction(rates[key])):.3f} %"
                                   for key in ("chance", "forced", "possible")]
                    yield (stage, row, channel, rates["class"], *percentages, rates["interval"],
                           rates["exception"], change["basis"], change["runs"])

    section("ITEM channels outside R3 intervals",
            ("Stage", "Row", "Channel", "Class", "Chance", "Forced", "Possible", "Interval", "Exception", "Basis", "Runs"),
            item_exceptions())
    section("Mismatched", ("Stage", "Row", "Reason"), (change.values() for change in report["mismatched"]))
    section("Diagnostics", ("Kind", "Count"), report["diagnostics"].items())
    if missing_windows:
        section("Activity stages without a valid start", ("Stage",), ((stage,) for stage in missing_windows))
    write_atomic(directory / "report.md", "\n".join(lines).encode("utf-8"))
    write_atomic(directory / "report.json", (json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


def _table_bytes(directory, candidate):
    directory.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=directory) as staging:
        path = Path(staging) / "table.json"
        write_table(path, {key: value for key, value in candidate.items() if key != "stages"}, candidate["stages"])
        return path.read_bytes()


def _build(args, report, missing_windows):
    current_path = args.root / OPENING_STAGE_DROP_CALIBRATION
    current_bytes = current_path.read_bytes()
    report["table"]["before"] = _hash(current_bytes)
    current = json.loads(current_bytes)
    previous_bytes = args.previous.read_bytes()
    previous = json.loads(previous_bytes)
    report["hand"] = _hand_records(previous, current)
    schema, previous_schema = _schema(current), _schema(previous)
    mode = args.mode
    for label, table, revision in (("Current", current, schema), ("Previous", previous, previous_schema)):
        if revision == 2:
            try:
                validate_table(table, hand=label == "Current")
            except ValueError as error:
                raise ValueError(f"{label} table: {error}") from error
    if mode == "correct" and schema != 1:
        raise ValueError("correct requires a schema-1 current table")
    if mode != "correct":
        if schema != 2:
            raise ValueError("The current table must be schema 2: run the one-time correction first")
        if previous_schema != 2:
            raise ValueError("The previous table must be schema 2: the one-time correction table until a schema-2 table has shipped")
    at, _ = _instant(args.at)
    report["at"] = at
    if mode != "correct" and current["table"]["at"] > at:
        raise ValueError("The current table instant is after --at")
    given_previous = _instant(args.previous_at)[0] if args.previous_at is not None else None
    if previous_schema == 2:
        previous_at = previous["table"]["at"]
        if given_previous is not None and given_previous != previous_at:
            raise ValueError("--previous-at must match the previous table instant")
    else:
        if given_previous is None:
            raise ValueError("--previous-at is required for a schema-1 previous table")
        previous_at = given_previous
    report["previousAt"] = previous_at
    if at < previous_at:
        raise ValueError("--at precedes the previous release")

    client = _read_client(args.root)
    names, windows, kinds, invalid_windows = _released(client, at)
    missing_windows.extend(invalid_windows)
    stages, previous_stages = current["stages"], previous["stages"]
    previous_inventory = (set(previous["table"]["inventory"]) if previous_schema == 2
                          else set(_released(client, previous_at)[0]))
    new = _new_versions(names, windows, previous_inventory, stages, previous_stages)
    report["newVersions"] = sorted(new)
    if mode == "release":
        if args.keys is not None:
            raise ValueError("release does not accept --keys")
        keys = new
    else:
        if args.keys is None:
            raise ValueError(f"{mode} requires --keys")
        keys = _listed_keys(args.keys, names)
    if mode == "correct":
        _correct_rows(stages, keys)
    if mode == "fit" and keys - new:
        raise ValueError("fit requires new stage keys")

    defaults_path = args.root / OPENING_STAGE_DROP_DEFAULTS
    defaults = load_defaults(defaults_path)
    _, snapshot_ms = _instant(args.snapshot_at)
    snapshots = []
    for name, url in SOURCE_FILES.items():
        contents = (args.snapshots / name).read_bytes()
        snapshots.append(json.loads(contents))
        report["inputs"].append({"name": name, "url": url, "sha256": _hash(contents), "retrievedAt": args.snapshot_at,
                                 "license": "https://creativecommons.org/licenses/by-nc/4.0/"})
    evidence = load_evidence(*snapshots, *client, current, defaults, snapshot_ms)
    for counts in evidence.diagnostics.values():
        for diagnostic, count in counts.items():
            report["diagnostics"][diagnostic] += count
    mismatched = _mismatches(stages, names, windows)
    updates, allowed, refusals = _fit_candidates(mode, stages, keys, names, mismatched, evidence)
    if mode == "release":
        report["carried"] = [_change(change, "Reviewed development change")
                             for change in _row_differences(previous_stages, stages)]
    if refusals:
        report.update(result="refused", reason="; ".join(refusals))
        return 1, None

    rows = {**stages, **{key: {**stages.get(key, {}), **updated} for key, updated in updates.items()}}
    prior_runs = defaults["prior"]["runs"]
    for updated in updates.values():
        for row in updated.values():
            row["fit"]["k"] = prior_runs if row["basis"] == "weighted" else None
    version = _version(rows, at)
    for updated in updates.values():
        for row in updated.values():
            row["fit"]["since"] = version
    report["mismatched"] = [{"stage": key, "row": name, "reason": reason}
                            for (key, name), reason in _mismatches(rows, names, windows).items()]
    automatic = [change for change in _row_differences(stages, rows)
                 if change["row"] in allowed.get(change["stage"], ())]
    report["auto"] = [_change(change, "Fitted from valid own runs" if change["after"]["fit"]["runs"]
                              else "No valid own runs") for change in automatic]
    report["summary"] = _summarize(report["auto"], names, kinds, evidence.items)
    inventory = previous_inventory | keys
    if mode == "fit":
        inventory.update(current["table"]["inventory"])
    metadata = {
        "version": version, "mode": mode, "at": at,
        "previous": {"version": previous.get("table", {}).get("version"), "sha256": _hash(previous_bytes)},
        "inputs": report["inputs"], "defaults": {"sha256": _hash(defaults_path.read_bytes())},
        "threshold": RELEASE_THRESHOLD, "priorRuns": prior_runs, "inventory": sorted(inventory),
        "changes": {"stages": len({change["stage"] for change in automatic}), "rows": len(automatic)},
    }
    candidate = {**current, "schema": 2, "table": metadata, "stages": rows}
    violations = scope_violations(mode, current, candidate, allowed)
    if violations:
        report["outOfScope"] = [
            _change(change, "Outside allowed rows") if change["stage"] is not None else
            {**change, "before": None, "after": None, "runs": 0, "basis": "published", "why": "Changed top-level field"}
            for change in violations
        ]
        report.update(result="refused", reason="Candidate exceeds the allowed scope")
        return 1, None
    if schema == 2 and rows == stages and metadata["inventory"] == current["table"]["inventory"]:
        report["table"].update(after=report["table"]["before"], version=current["table"]["version"])
        report["result"] = "reuse"
        return 0, None
    try:
        validate_table(candidate)
    except ValueError as error:
        report.update(result="refused", reason=str(error))
        return 1, None
    report["itemChannels"] = [
        {"stage": change["stage"], "row": change["row"], "channels": _item_channels(change["after"], defaults["classes"])}
        for change in automatic if change["row"].startswith("ITEM/")
    ]
    return 0, candidate


def _row(*cells):
    return "\t".join(" ".join(str(cell).split()) for cell in cells)


def _check_list(root, table):
    rows = [row for stage in table["stages"].values() for row in stage.values()]
    inputs = table["table"]["inputs"]
    defaults = json.loads((root / OPENING_STAGE_DROP_DEFAULTS).read_bytes())
    fetched = ",".join(sorted({source["retrievedAt"] for source in inputs if source["retrievedAt"]})) or "-"
    lines = [
        _row("stages", "; ".join(f"{source['name']} {source['sha256'][:12]}" for source in inputs), fetched,
             sum("range" not in row for row in rows)),
        _row("stages.range", table["community"]["provenance"], "-", sum("range" in row for row in rows)),
        _row("defaults", f"source.sha256 {defaults['source']['sha256'][:12]}", "-", len(defaults["classes"])),
    ]
    for name in HAND_SECTIONS:
        section = table[name]
        source = section["source"]
        if isinstance(source, dict):
            source = "; ".join(f"{key}: {text}" for key, text in source.items())
        lines.append(_row(name, source, section["retrievedAt"] or "-", len(section["stages"]) if "stages" in section else "-"))
    return ["CHECK LIST", *lines]


def _hand(root):
    """List the update check list, the conflicts and the review items of the tree at root."""
    try:
        if os.path.normcase(str(Path.cwd().resolve())) != os.path.normcase(str(root.resolve())):
            raise ValueError("run from the root: the listing reads the tables through the runtime loader")
        table = json.loads((root / OPENING_STAGE_DROP_CALIBRATION).read_bytes())
        if _schema(table) != 2:
            raise ValueError("The table must be schema 2")
        validate_hand_sections(table)
        from ..util.opening_drops import drop_calibration_overlay_items, hand_overrides, hand_review

        lines = _check_list(root, table)
        off = sorted((item for item in drop_calibration_overlay_items() if item["state"] == "off"), key=lambda item: item["id"])
        overrides = hand_overrides()
        lines.append(f"CONFLICTS {len(off)} off, {len(overrides)} override")
        lines.extend(_row(item["state"], item["id"], item["reason"]) for item in (*off, *overrides))
        review = hand_review()
        unconfirmed, stale = review["unconfirmed"], review["stale"]
        hand_only = sum(item["id"].startswith("hand-only:") for item in unconfirmed)
        lines.append(f"REVIEW {len(unconfirmed)} unconfirmed ({hand_only} hand-only, {len(unconfirmed) - hand_only} built-in-only), "
                     f"{review['confirmed']} confirmed, {len(stale)} stale")
        lines.extend(_row(kind, item["section"], item["id"], item["reason"])
                     for kind, items in (("unconfirmed", unconfirmed), ("stale", stale)) for item in items)
    except _INPUT_ERRORS as error:
        print(str(error) or repr(error), file=sys.stderr)
        return 2
    sys.stdout.reconfigure(encoding="utf-8")
    print("\n".join(lines))
    return 0


def main():
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    released = commands.add_parser("released")
    build = commands.add_parser("build")
    commands.add_parser("hand").add_argument("--root", required=True, type=Path)
    for command in (released, build):
        command.add_argument("--root", required=True, type=Path)
        command.add_argument("--at", required=True)
    build.add_argument("--mode", choices=("release", "fit", "correct"), required=True)
    build.add_argument("--previous", type=Path, required=True)
    build.add_argument("--snapshots", type=Path, required=True)
    build.add_argument("--snapshot-at", required=True)
    build.add_argument("--report", type=Path, required=True)
    build.add_argument("--previous-at")
    build.add_argument("--keys", type=Path)
    build.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.command == "hand":
        return _hand(args.root)
    if args.command == "released":
        try:
            names, _, _, _ = _released(_read_client(args.root), _instant(args.at)[0])
        except _INPUT_ERRORS as error:
            print(str(error), file=sys.stderr)
            return 2
        for key in sorted(names):
            print(key)
        return 0

    report, missing_windows = _report(args.mode), []
    output = args.output if args.output is not None else args.root / OPENING_STAGE_DROP_CALIBRATION
    try:
        if os.path.normcase(output.resolve()) in {
            os.path.normcase((args.report / name).resolve()) for name in ("report.json", "report.md")
        }:
            raise ValueError("--output must differ from the report paths")
    except (OSError, RuntimeError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 2
    try:
        code, candidate = _build(args, report, missing_windows)
    except _INPUT_ERRORS as error:
        report.update(result="error", reason=str(error))
        code, candidate = 2, None
    try:
        if candidate is not None:
            contents = _table_bytes(args.report, candidate)
            report["table"].update(after=_hash(contents), version=candidate["table"]["version"])
            report["result"] = "written"
        _write_report(args.report, report, missing_windows)
    except OSError as error:
        print(str(error), file=sys.stderr)
        return 2
    if candidate is not None:
        try:
            write_atomic(output, contents)
        except OSError as error:
            report.update(result="error", reason=str(error))
            report["table"].update(after=None, version=None)
            try:
                _write_report(args.report, report, missing_windows)
            except OSError as report_error:
                print(str(report_error), file=sys.stderr)
            code = 2
    if code:
        print(report["reason"], file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
