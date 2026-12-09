from calendar import monthrange
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta


Span = tuple[int, int]


@dataclass(frozen=True)
class EverySeconds:
    seconds: int


@dataclass(frozen=True)
class EveryMonths:
    months: int


Cadence = EverySeconds | EveryMonths


@dataclass(frozen=True)
class Occurrence:
    start: int
    end: int
    item: int
    cycle: int


_WALL_EPOCH = datetime(1970, 1, 1, 8)
_SECOND = timedelta(seconds=1)
_MIN_SECOND = (datetime.min - _WALL_EPOCH) // _SECOND
_MAX_SECOND = (datetime.max - _WALL_EPOCH) // _SECOND


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _checked_spans(spans):
    for span in spans:
        if not isinstance(span, (tuple, list)) or len(span) != 2:
            raise ValueError("A span must be a pair of integer bounds")
        start, end = span
        if not _is_int(start) or not _is_int(end) or start > end:
            raise ValueError("A span must have ordered integer bounds")
        yield start, end


def anchor(spans: Iterable[Span]) -> int | None:
    return max((end for _, end in _checked_spans(spans)), default=None)


def _wall_time(timestamp):
    return _WALL_EPOCH + timedelta(seconds=timestamp)


def _month_index(value):
    return (value.year - 1) * 12 + value.month - 1


def _shift_months(value, months):
    year, month = divmod(_month_index(value) + months, 12)
    year, month = year + 1, month + 1
    return value.replace(year=year, month=month, day=min(value.day, monthrange(year, month)[1]))


def _month_occurrence(start, end, item, months, cutoff, upcoming):
    if not _MIN_SECOND <= start <= end + 1 <= _MAX_SECOND:
        return None

    wall_start = _wall_time(start)
    wall_end_exclusive = _wall_time(end + 1)
    within_month = _month_index(wall_start) == _month_index(wall_end_exclusive)
    last_cycle = (_month_index(datetime.max) - _month_index(wall_end_exclusive)) // months
    cycle = (_month_index(cutoff) - _month_index(wall_start)) // months
    if cycle >= 0 and _shift_months(wall_start, cycle * months) > cutoff:
        cycle -= 1

    if upcoming:
        cycle = max(1, cycle + 1)
    else:
        # An out-of-range exclusive end can hide an earlier overlapping cycle.
        cycle = min(cycle, last_cycle)
    if not 1 <= cycle <= last_cycle:
        return None

    shift = cycle * months
    shifted_start = (_shift_months(wall_start, shift) - _WALL_EPOCH) // _SECOND
    if within_month:
        shifted_end = shifted_start + (end - start)
    else:
        shifted_end = (_shift_months(wall_end_exclusive, shift) - _WALL_EPOCH) // _SECOND - 1
    return Occurrence(shifted_start, shifted_end, item, cycle)


def _candidates(template, cadence, timestamp, after, *, upcoming):
    if isinstance(cadence, EverySeconds):
        count = cadence.seconds
    elif isinstance(cadence, EveryMonths):
        count = cadence.months
    else:
        raise ValueError("Expected EverySeconds or EveryMonths")
    if not _is_int(count) or count <= 0:
        raise ValueError("A cadence must have a positive integer count")
    if not _is_int(timestamp) or not _is_int(after):
        raise ValueError("Timestamp and after must be integers")

    cutoff = max(timestamp, after) if upcoming else timestamp
    if isinstance(cadence, EveryMonths):
        wall_cutoff = _wall_time(min(_MAX_SECOND, max(_MIN_SECOND, cutoff)))
        for item, (start, end) in enumerate(_checked_spans(template)):
            occurrence = _month_occurrence(start, end, item, count, wall_cutoff, upcoming)
            if occurrence is not None:
                yield occurrence
    else:
        for item, (start, end) in enumerate(_checked_spans(template)):
            cycle = (cutoff - start) // count
            if upcoming:
                cycle = max(1, cycle + 1)
            if cycle >= 1:
                shift = cycle * count
                yield Occurrence(start + shift, end + shift, item, cycle)


def repeat(template: Sequence[Span], cadence: Cadence, timestamp: int, *, after: int) -> Occurrence | None:
    covering = (
        occurrence for occurrence in _candidates(template, cadence, timestamp, after, upcoming=False)
        if after < occurrence.start <= timestamp <= occurrence.end
    )
    return max(covering, key=lambda occurrence: (occurrence.start, occurrence.item), default=None)


def next_repeat(template: Sequence[Span], cadence: Cadence, timestamp: int, *, after: int) -> Occurrence | None:
    candidates = _candidates(template, cadence, timestamp, after, upcoming=True)
    return min(candidates, key=lambda occurrence: (occurrence.start, occurrence.item), default=None)


def occurrence_id(base: str, occurrence: Occurrence) -> str:
    if not base or "@" in base:
        raise ValueError("An occurrence base must be nonempty and contain no '@'")
    return f"{base}@{occurrence.start}"
