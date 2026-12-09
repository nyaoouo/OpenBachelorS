"""Fit stage-drop rows from packaged samples, offline observations and class defaults."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction
from math import ceil, floor, lcm

from .generate_stage_drop_calibration import (
    CHANNELS,
    MINIMUM_RUNS,
    OPEN_DELAY_LIMIT_MS,
    matches_window,
    matching_patterns,
    observed_item,
    pattern_counts,
    reduced_weights,
    reuse_stage_rows,
)
from .stage_drop_defaults import drop_class_key


_LEGACY_BANDS = {"ALMOST": "0.8", "USUAL": "0.5", "OFTEN": "0.15", "SOMETIMES": "0.1"}
_LEGACY_SOMETIMES = {"ADDITIONAL": "0.25", "SPECIAL": "0.05"}
_DIAGNOSTICS = ("otherWindow", "otherRegion", "duplicate", "unmatchedStage")
_ANNOTATIONS = ("window", "pattern", "stageWindow", "sourceStage")


@dataclass(frozen=True)
class FitEvidence:
    groups: dict
    windows: dict
    items: dict
    current: dict
    defaults: dict
    archive: dict
    item_bounds: dict
    diagnostics: dict


def _pair(value):
    return [value.numerator, value.denominator]


def _integer_weights(distribution):
    weights = {key: value for key, value in distribution.items() if value}
    denominator = lcm(*(value.denominator for value in weights.values()))
    return [list(pair) for pair in reduced_weights({key: int(value * denominator) for key, value in weights.items()})]


def _prior_shape(chances):
    distribution = {0: Fraction(1)}
    for chance in chances:
        next_distribution = defaultdict(Fraction)
        for units, weight in distribution.items():
            next_distribution[units] += weight * (1 - chance)
            next_distribution[units + 1] += weight * chance
        distribution = next_distribution
    return distribution


def _own_shape(mean, counts):
    if counts is not None:
        total = sum(weight for _, weight in counts)
        return {units: Fraction(weight, total) for units, weight in counts}
    if mean.denominator == 1:
        return {int(mean): Fraction(1)}
    return {floor(mean): ceil(mean) - mean, ceil(mean): mean - floor(mean)}


def item_allocations(row: dict, total: int) -> dict[tuple[int, ...], Fraction]:
    """Enumerate the exact channel allocations for an ITEM total in channel order."""
    if type(total) is not int or total < 0:
        raise ValueError("Invalid ITEM total")
    channels = [channel for channel in CHANNELS if channel in row["caps"]]
    caps = [row["caps"][channel] for channel in channels]
    floors = [row["floors"][channel] for channel in channels]
    allocated = [0] * len(channels)
    remaining = total
    for index, channel in enumerate(channels):
        if remaining and row["bands"][channel] == "ALWAYS":
            allocated[index] = 1
            remaining -= 1
    for index, minimum in enumerate(floors):
        units = min(remaining, minimum - allocated[index])
        allocated[index] += units
        remaining -= units

    split = [(channels.index(channel), weight) for channel, weight in row["split"]]
    overflow = max(range(len(channels)), key=caps.__getitem__)
    distribution = {tuple(allocated): Fraction(1)}
    complete = defaultdict(Fraction)
    for undistributed in range(remaining, 0, -1):
        next_distribution = defaultdict(Fraction)
        for allocation, chance in distribution.items():
            eligible = [(index, weight) for index, weight in split if allocation[index] < caps[index]]
            if not eligible:
                finished = list(allocation)
                finished[overflow] += undistributed
                complete[tuple(finished)] += chance
                continue
            weight_sum = sum(weight for _, weight in eligible)
            for index, weight in eligible:
                next_allocation = list(allocation)
                next_allocation[index] += 1
                next_distribution[tuple(next_allocation)] += chance * Fraction(weight, weight_sum)
        distribution = next_distribution
        if not distribution:
            break
    for allocation, chance in distribution.items():
        complete[allocation] += chance
    return dict(complete)


def fit_value(q: int, n: int, chances: dict[str, Fraction], always: set[str], k: int,
              counts: list | None = None) -> dict:
    """Write the exact value form and the sample, basis and prior fields for one row."""
    if type(q) is not int or type(n) is not int or q < 0 or n < 0 or (q and not n):
        raise ValueError("Invalid quantities or runs for fitted drop")
    probabilities = [Fraction(1) if channel in always else Fraction(chance) for channel, chance in chances.items()]
    prior = sum(probabilities, Fraction(0))
    if n == 0:
        mean, shape, basis = prior, _prior_shape(probabilities), "default"
    else:
        own = Fraction(q, n)
        shape = _own_shape(own, counts)
        if always:
            mean, prior, basis = own, None, "sample"
        else:
            total = n + k
            mean = (q + k * prior) / total
            mixture = defaultdict(Fraction, {units: weight * n / total for units, weight in shape.items()})
            for units, weight in _prior_shape(probabilities).items():
                mixture[units] += weight * k / total
            shape, basis = mixture, "weighted"
    support = {units for units, weight in shape.items() if weight}
    result = {"mean": _pair(mean)} if support <= {floor(mean), ceil(mean)} else {"counts": _integer_weights(shape)}
    result.update(basis=basis, fit={"runs": n, "prior": _pair(prior) if prior is not None else None})
    if n:
        result["sample"] = [q, n]
    return result


def _materializable_groups(stage, items, weekly):
    rewards = stage["stageDropInfo"]
    groups = defaultdict(list)
    if not rewards or rewards["completeRewards"] is not None:
        return groups
    is_chip_stage = weekly.get(stage["zoneId"], {}).get("type") == "EVOLVE"
    for drop in rewards["displayDetailRewards"] or ():
        item, channel, kind = drop["id"], drop["dropType"], drop["type"]
        if (channel in CHANNELS and kind in ("MATERIAL", "CARD_EXP") and items.get(item, {}).get("itemType") == kind
                and not (is_chip_stage and channel == "NORMAL" and drop["occPercent"] == "USUAL")):
            groups[item].append(drop)
    order = tuple(CHANNELS)
    return {item: sorted(drops, key=lambda drop: order.index(drop["dropType"])) for item, drops in groups.items()}


def _stage_window(stage, official):
    if stage["stageType"] == "ACTIVITY" and official:
        return [official["startTs"], official["endTs"]]
    return None


def _source_failure(source_id, key, stage, window, cn):
    if not cn.get("exist"):
        return "otherRegion"
    if stage is None:
        return "unmatchedStage"
    if window is None:
        return "otherWindow" if source_id != key else None
    start, end = window
    remote_start, remote_end = cn.get("openTime"), cn.get("closeTime")
    same_end = (remote_end is None if end == -1 else
                remote_end is not None and abs(end * 1000 - remote_end) <= 1000)
    if remote_start is None or not -1000 <= remote_start - start * 1000 <= OPEN_DELAY_LIMIT_MS or not same_end:
        return "otherWindow"
    return None


def _archive_patterns(rows, source, now_ms, diagnostics):
    matching = []
    seen = set()
    for row in rows:
        if not matches_window(source, row, now_ms):
            diagnostics["otherWindow"] += 1
            continue
        identity = (row["times"], row["start"], row["end"], row["quantity"],
                    tuple(sorted((drop["itemId"], drop["quantity"]) for drop in row["pattern"]["drops"])))
        if identity in seen:
            diagnostics["duplicate"] += 1
        else:
            seen.add(identity)
            matching.append(row)
    if matching and matching[0]["times"] < MINIMUM_RUNS:
        first = matching[0]
        window = first["times"], first["start"], first["end"]
        if (0 < first["times"] == sum(row["quantity"] for row in matching)
                and all((row["times"], row["start"], row["end"]) == window for row in matching)):
            return matching
        return ()
    return matching_patterns(matching, source, now_ms)


def _source_bounds(drops, source_drops, source_by_item):
    source_rows = source_by_item.get(drops[0]["id"], ())
    remote = {row["dropType"]: row.get("bounds") for row in source_rows}
    channels = [drop["dropType"] for drop in drops]
    if source_drops and (len(source_rows) != len(channels) or remote.keys() != {CHANNELS[c] for c in channels}):
        return None
    return [remote.get(CHANNELS[channel]) for channel in channels]


def _combined_bounds(drops, bounds, row, patterns):
    allowed = {0}
    for drop, limit in zip(drops, bounds, strict=True):
        limit = limit or {}
        lower = max(int(drop["occPercent"] == "ALWAYS"), limit.get("lower", 0))
        if "upper" not in limit:
            upper = max(lower, ceil(Fraction(row["quantity"], row["times"])), max(patterns, default=0))
        else:
            upper = limit["upper"]
        allowed = {units + count for units in allowed for count in range(lower, upper + 1)
                   if count not in limit.get("exceptions", ())}
    if not allowed:
        return {"lower": 1, "upper": 0}
    lower, upper = min(allowed), max(allowed)
    return {"lower": lower, "upper": upper, "exceptions": set(range(lower, upper + 1)) - allowed}


def _archive_entry(drops, bounds, row, patterns):
    if patterns and patterns[0]["times"] < MINIMUM_RUNS:
        first = patterns[0]
        if (first["times"], first["start"], first["end"]) != (row["times"], row["start"], row["end"]):
            patterns = ()
    if len(drops) == 1:
        return observed_item(row, bounds[0], patterns, drops[0])
    drop = {**drops[0], "occPercent": "ALWAYS" if any(d["occPercent"] == "ALWAYS" for d in drops) else ""}
    limits = _combined_bounds(drops, bounds, row, pattern_counts(patterns, drop["id"]))
    return observed_item(row, limits, patterns, drop)


def _load_archive(matrix, patterns, sources, stages, retro, groups, windows, now_ms):
    by_stage, by_pattern = defaultdict(list), defaultdict(list)
    for row in matrix:
        by_stage[row["stageId"]].append(row)
    for row in patterns:
        by_pattern[row["stageId"]].append(row)

    archive, item_bounds = {}, {}
    diagnostics = defaultdict(Counter)
    seen_sources, matched_sources = set(), set()
    for source in sources:
        source_id = source["stageId"]
        key = source_id.removesuffix("_rep")
        stage = retro.get(key.removesuffix("_perm")) if key.endswith("_perm") else stages.get(key)
        diag = diagnostics[key]
        observations = by_stage.get(source_id, ())
        pattern_rows = by_pattern.get(source_id, ())
        if source_id in seen_sources:
            diag["duplicate"] += max(1, len(observations) + len(pattern_rows))
            continue
        seen_sources.add(source_id)
        failure = _source_failure(source_id, key, stage if key in groups else None, windows.get(key),
                                  source["existence"].get("CN", {}))
        if failure:
            diag[failure] += max(1, len(observations) + len(pattern_rows))
            continue
        matched_sources.add(key)
        source_drops = source.get("dropInfos", ())
        source_by_item = defaultdict(list)
        for drop in source_drops:
            source_by_item[drop.get("itemId")].append(drop)
        for item, drops in groups[key].items():
            if len(drops) > 1:
                remote = {drop["dropType"]: drop.get("bounds") or {} for drop in source_by_item.get(item, ())}
                item_bounds.setdefault(key, {})[item] = {
                    channel: remote.get(CHANNELS[channel], {})
                    for channel in (drop["dropType"] for drop in drops)
                }
        stage_patterns = _archive_patterns(pattern_rows, source, now_ms, diag)
        seen_items = set()
        for row in observations:
            if not matches_window(source, row, now_ms):
                diag["otherWindow"] += 1
                continue
            item = row["itemId"]
            if item in seen_items:
                diag["duplicate"] += 1
                continue
            seen_items.add(item)
            drops = groups[key].get(item)
            if not drops or row["times"] <= 0:
                continue
            bounds = _source_bounds(drops, source_drops, source_by_item)
            if bounds is None:
                continue
            entry = _archive_entry(drops, bounds, row, stage_patterns)
            if entry is not None:
                if source_id != key:
                    entry["sourceStage"] = source_id
                if key in windows:
                    entry["stageWindow"] = windows[key]
                name = f"{drops[0]['dropType'] if len(drops) == 1 else 'ITEM'}/{item}"
                rows = archive.setdefault(key, {})
                if name in rows:
                    diag["duplicate"] += 1
                else:
                    if len(drops) > 1:
                        entry["itemBounds"] = {drop["dropType"]: limit or {}
                                               for drop, limit in zip(drops, bounds, strict=True)}
                    rows[name] = entry
    for source_id in (by_stage.keys() | by_pattern.keys()) - seen_sources:
        diagnostics[source_id.removesuffix("_rep")]["unmatchedStage"] += (
            len(by_stage.get(source_id, ())) + len(by_pattern.get(source_id, ()))
        )

    _reuse_archive(archive, item_bounds, stages, retro, matched_sources)
    return archive, item_bounds, {key: dict(counts) for key, counts in diagnostics.items()}


def _reuse_archive(archive, item_bounds, stages, retro, matched_sources):
    # Existing source keys with no usable rows are ineligible as reuse destinations.
    direct = set(archive)
    blocked = matched_sources - direct
    for key in blocked:
        archive[key] = {}
    reuse_stage_rows(archive, stages, retro, Counter())
    for key in blocked:
        del archive[key]
    for key in archive.keys() - direct:
        rows = archive[key]
        if rows:
            source = next(iter(rows.values()))["sourceStage"].removesuffix("_rep")
            if source in item_bounds:
                item_bounds[key] = item_bounds[source]


def load_evidence(matrix: dict, patterns: dict, penguin_stages: list, stage_table: dict, retro_table: dict,
                  item_table: dict, zone_table: dict, current: dict, defaults: dict, snapshot_at_ms: int) -> FitEvidence:
    """Index valid archive observations, packaged samples and class defaults from loaded JSON."""
    stages = stage_table["stages"]
    retro = {key: stage for key, stage in retro_table["stageList"].items()
             if stage["zoneId"].startswith("permanent_")}
    items = item_table["items"]
    weekly = zone_table["weeklyAdditionInfo"]
    all_stages = stages | {f"{key}_perm": stage for key, stage in retro.items()}
    groups = {key: _materializable_groups(stage, items, weekly) for key, stage in all_stages.items()}
    windows = {key: window for key, stage in stages.items()
               if (window := _stage_window(stage, stage_table["stageValidInfo"].get(key))) is not None}
    archive, item_bounds, diagnostics = _load_archive(matrix["matrix"], patterns["pattern_matrix"], penguin_stages,
                                                      stages, retro, groups, windows, snapshot_at_ms)
    return FitEvidence(groups, windows, items, current["stages"], defaults, archive, item_bounds, diagnostics)


def _channel_prior(drop, key, classes):
    band = drop["occPercent"]
    if band == "ALWAYS":
        return Fraction(1)
    if key in classes:
        return Fraction(*classes[key]["chance"])
    if band == "SOMETIMES" and drop["dropType"] in _LEGACY_SOMETIMES:
        return Fraction(_LEGACY_SOMETIMES[drop["dropType"]])
    return Fraction(_LEGACY_BANDS.get(band, 0))


def _fit_row(stage_key, drops, evidence, own, since):
    classes = {drop["dropType"]: drop_class_key(drop, evidence.items) for drop in drops}
    bands = {drop["dropType"]: drop["occPercent"] for drop in drops}
    chances = {drop["dropType"]: _channel_prior(drop, classes[drop["dropType"]], evidence.defaults["classes"])
               for drop in drops}
    always = {channel for channel, band in bands.items() if band == "ALWAYS"}
    q, n = own.get("sample", (0, 0))
    value = fit_value(q, n, chances, always, evidence.defaults["prior"]["runs"], own.get("counts"))
    value["fit"].update({"class": "+".join(classes.values()), "since": since})
    row = {"type": drops[0]["type"], **value}
    row.update({field: own[field] for field in _ANNOTATIONS if field in own})
    if stage_key in evidence.windows:
        row["stageWindow"] = evidence.windows[stage_key]
    if len(drops) == 1:
        row["band"] = drops[0]["occPercent"]
    else:
        item = drops[0]["id"]
        bounds = own.get("itemBounds", evidence.item_bounds.get(stage_key, {}).get(item, {}))
        floors = {channel: max(int(channel in always), bounds.get(channel, {}).get("lower", 0)) for channel in bands}
        caps = {channel: bounds.get(channel, {}).get("upper", max(1, minimum)) for channel, minimum in floors.items()}
        if n:
            for channel in CHANNELS:
                if channel in always and "upper" not in bounds.get(channel, {}):
                    maximum = (max(units for units, _ in row["counts"]) if "counts" in row
                               else ceil(Fraction(*row["mean"])))
                    caps[channel] = max(caps[channel], maximum - (sum(floors.values()) - floors[channel]))
                    break
        split = dict(_integer_weights(chances)) if any(chances.values()) else dict.fromkeys(chances, 1)
        row.update(bands=bands, caps=caps, floors=floors,
                   split=[[channel, split[channel]] for channel in bands if channel in split],
                   assumption="split by class defaults; Penguin does not attribute single drops to a channel")
    return row


def fit_stage(stage_key: str, evidence: FitEvidence, since: str) -> tuple[dict, dict[str, int]]:
    """Fit one stage's materializable rows and return its F5 diagnostic counts."""
    current = evidence.current.get(stage_key, {})
    archive = evidence.archive.get(stage_key, {})
    rows = {}
    for item, drops in evidence.groups.get(stage_key, {}).items():
        candidates = [(f"{drop['dropType']}/{item}", [drop]) for drop in drops]
        if len(drops) > 1:
            candidates = [(name, group) for name, group in candidates if name in current]
            candidates.append((f"ITEM/{item}", drops))
        for name, group in candidates:
            stored = current.get(name, {})
            if "range" in stored:
                rows[name] = stored.copy()
                continue
            window = evidence.windows.get(stage_key)
            published = "sample" in stored and "fit" not in stored
            own = stored if published and stored.get("stageWindow", window) == window else archive.get(name, {})
            rows[name] = _fit_row(stage_key, group, evidence, own, since)
    counts = evidence.diagnostics.get(stage_key, {})
    return rows, {key: counts.get(key, 0) for key in _DIAGNOSTICS}
