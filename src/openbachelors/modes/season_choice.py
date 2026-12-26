"""season_choice 赛季: stores and reads what was chosen of 危机合约, 保全派驻 and 剿灭 (its rotating map)."""
import json
from pathlib import Path
from threading import RLock

from ..util.faketime import faketime
from ..util.windows_sharing import retry_windows_sharing
from ..gacha.schedule import write_atomic
from ..resource.stock_base import log_off


SEASON_CHOICE_PATH = Path("admin_data/season_choice.json")
MODES = ("crisis_v2", "tower", "campaign_v2")
_lock = RLock()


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


def season_choice(mode) -> str | None:
    """The season or map chosen for a mode of MODES, None to follow the official one."""
    if mode not in MODES:
        raise ValueError(f"Unknown season mode: {mode}")
    return _choice(_read_settings(), mode)


def season_chosen_at(mode) -> int:
    """When the choice of a mode last changed, 0 if never."""
    if mode not in MODES:
        raise ValueError(f"Unknown season mode: {mode}")
    return _chosen_at(_read_settings(), mode)


def save_season_choice(mode, season_id):
    """Write the choice of one mode; only a changed choice gets a new time."""
    if mode not in MODES or not (season_id is None or isinstance(season_id, str) and season_id):
        raise ValueError(f"Invalid season choice: {mode}={season_id!r}")
    with _lock:
        data = _read_settings()
        if _choice(data, mode) == season_id:
            return
        settings = {name: _choice(data, name) for name in MODES}
        times = {name: _chosen_at(data, name) for name in MODES}
        settings[mode] = season_id
        # Callers tell two choices apart by this time, so it moves on even when the clock does not.
        times[mode] = max(int(faketime()), times[mode] + 1)
        text = json.dumps({**settings, "chosenAt": times}).encode()
        retry_windows_sharing(write_atomic, SEASON_CHOICE_PATH, text)
