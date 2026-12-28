"""season_choice 赛季: stores and reads what was chosen of 危机合约, 保全派驻 and 剿灭."""
import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from threading import RLock

from ..util.faketime import faketime
from ..util.windows_sharing import retry_windows_sharing
from ..gacha.schedule import write_atomic
from ..registry import Entry, Registry
from ..resource.stock_base import log_off


SEASON_CHOICE_PATH = Path("admin_data/season_choice.json")
_lock = RLock()


@dataclass(frozen=True, kw_only=True)
class SeasonMode(Entry):
    # At admin listing or selection: () -> seasons and their availability.
    choices: Callable[[], list[dict]]


def _modes():
    from ..campaign_v2 import rotation
    from ..crisis_v2 import classic, season
    from ..tower import seasons

    yield SeasonMode(id="tower", choices=seasons.season_choices)
    yield SeasonMode(id="crisis_v2", choices=season.season_choices)
    yield SeasonMode(id="crisis", choices=classic.season_choices)
    yield SeasonMode(id="campaign_v2", choices=rotation.season_choices)
    yield SeasonMode(id="campaign_all", choices=rotation.training_choices)


MODES = Registry("season-modes", _modes)


def _read_settings():
    try:
        data = json.loads(retry_windows_sharing(SEASON_CHOICE_PATH.read_bytes))
    except FileNotFoundError:
        log_off("season-choice", "未设置赛季选择，跟随官方赛季。")
        return {}
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        log_off("season-choice", f"无法读取赛季选择，跟随官方赛季：{error}")
        return {}
    if not isinstance(data, dict):
        log_off("season-choice", "赛季选择文件格式不对，跟随官方赛季。")
        return {}
    return data


def _choice(data, mode):
    value = data.get(mode)
    if value is None or isinstance(value, str) and value:
        return value
    log_off("season-choice", f"赛季选择 {mode} 的值无效，跟随官方赛季。")
    return None


def _chosen_at(data, mode):
    times = data.get("chosenAt")
    value = times.get(mode) if isinstance(times, dict) else None
    return value if type(value) is int else 0


def season_selection(mode):
    """The choice and its change time from the same snapshot."""
    if MODES.get(mode) is None:
        raise ValueError(f"Unknown season mode: {mode}")
    data = _read_settings()
    return {"season": _choice(data, mode), "chosenAt": _chosen_at(data, mode)}


def season_choice(mode) -> str | None:
    return season_selection(mode)["season"]


def season_choices(changes=None):
    """Return one snapshot, applying validated changes together if supplied."""
    with _lock:
        data = _read_settings()
        settings = {mode.id: _choice(data, mode.id) for mode in MODES}
        if not changes or changes.items() <= settings.items():
            return settings
        times = {name: _chosen_at(data, name) for name in settings}
        # Callers tell two choices apart by this time, so it moves on even when the clock does not.
        now = int(faketime())
        for name, value in changes.items():
            if value != settings[name]:
                times[name] = max(now, times[name] + 1)
        settings.update(changes)
        text = json.dumps({**settings, "chosenAt": times}).encode()
        retry_windows_sharing(write_atomic, SEASON_CHOICE_PATH, text)
        return settings
