import json
import logging
from dataclasses import dataclass
from math import ceil
from pathlib import Path


BASE_EFFICIENCY_PATH = Path("admin_data/base_efficiency.json")
ONE_SECOND_TRAINING_PATH = Path("admin_data/one_second_training.json")
BASE_EFFICIENCY_STATE = "opening_base_efficiency"
MAX_BASE_MULTIPLIER = 100
logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class BaseEfficiency:
    changes: tuple[tuple[int, float], ...] = ()

    def multiplier_at(self, timestamp):
        return next((rate for start, rate in reversed(self.changes) if start <= timestamp), 1)

    def effective_through(self, timestamp):
        if not self.changes or self.changes[-1][0] <= timestamp:
            return self
        return BaseEfficiency(tuple(change for change in self.changes if change[0] <= timestamp))

    @property
    def configured_multiplier(self):
        return self.changes[-1][1] if self.changes else 1

    def work_between(self, start_timestamp, end_timestamp):
        if end_timestamp <= start_timestamp:
            return 0
        cursor = start_timestamp
        multiplier = self.multiplier_at(cursor)
        work = 0
        for start, rate in self.changes:
            if cursor < start < end_timestamp:
                work += (start - cursor) * multiplier
                cursor, multiplier = start, rate
        return work + (end_timestamp - cursor) * multiplier

    def finish_at(self, start_timestamp, work_seconds):
        cursor = start_timestamp
        multiplier = self.multiplier_at(cursor)
        for start, rate in self.changes:
            if start <= cursor:
                continue
            available_work = (start - cursor) * multiplier
            if work_seconds <= available_work:
                break
            work_seconds -= available_work
            cursor, multiplier = start, rate
        return cursor + ceil(work_seconds / multiplier)

    def with_multiplier(self, timestamp, multiplier):
        if multiplier == self.configured_multiplier:
            return self
        # Apply a new rate at the next whole server second.
        start = max(timestamp + 1, self.changes[-1][0]) if self.changes else timestamp + 1
        changes = tuple(change for change in self.changes if change[0] < start)
        if multiplier != (changes[-1][1] if changes else 1):
            changes += ((start, multiplier),)
        return BaseEfficiency(changes)


def load_base_efficiency():
    try:
        settings = json.loads(BASE_EFFICIENCY_PATH.read_bytes())
    except FileNotFoundError:
        return BaseEfficiency()
    return BaseEfficiency(tuple((start, rate) for start, rate in settings["changes"]))


def load_one_second_training() -> bool:
    try:
        settings = json.loads(ONE_SECOND_TRAINING_PATH.read_bytes())
    except FileNotFoundError:
        return False
    except (OSError, ValueError) as error:
        logger.warning("Could not load one-second training setting: %s", error)
        return False
    return isinstance(settings, dict) and settings.get("enabled") is True


def base_multiplier(player_data):
    state = player_data.extra_save.save_obj.get(BASE_EFFICIENCY_STATE)
    return state["multiplier"] if state else 1
