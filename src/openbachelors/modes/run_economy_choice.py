"""run_economy_choice 档位: which tier of the run numbers was chosen for a mode, and what the admin page lists of them."""
import json
from pathlib import Path
from threading import RLock

from ..util.windows_sharing import retry_windows_sharing
from ..gacha.schedule import write_atomic
from ..resource.stock_base import log_off
from .run_economy import tier_choices


RUN_ECONOMY_CHOICE_PATH = Path("admin_data/run_economy.json")
MODES = ("rlv2", "sandbox_perm")
_lock = RLock()


def _read_settings():
    try:
        data = json.loads(retry_windows_sharing(RUN_ECONOMY_CHOICE_PATH.read_bytes))
    except FileNotFoundError:
        return {}
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        log_off("run-economy-choice", f"无法读取档位选择，使用默认档位：{error}")
        return {}
    if not isinstance(data, dict):
        log_off("run-economy-choice", "档位选择文件格式不对，使用默认档位。")
        return {}
    return data


def _choice(data, mode):
    value = data.get(mode)
    if value is None or isinstance(value, str) and value:
        return value
    log_off("run-economy-choice", f"档位选择 {mode} 的值无效，使用默认档位。")
    return None


def new_run_tier(mode) -> str | None:
    """The tier a run takes at its start: the chosen one, else the default; None for a mode without tiers."""
    tiers, choice = tier_choices(mode), _choice(_read_settings(), mode)
    if any(row["id"] == choice and row["available"] for row in tiers):
        return choice
    if choice is not None:
        log_off("run-economy-choice", f"所选档位 {choice} 不可用，新对局使用默认档位。")
    return tiers[0]["id"] if tiers else None


def tier_settings():
    """{mode: its stored choice and its tiers, the default first}."""
    data = _read_settings()
    return {mode: {"choice": _choice(data, mode), "tiers": tier_choices(mode)} for mode in MODES}


def choose_tiers(changes):
    """Save {mode: tier id or None}; an unknown or unavailable tier raises ValueError before any write."""
    for mode, tier in changes.items():
        row = next((row for row in tier_choices(mode) if row["id"] == tier), None)
        if tier is not None and row is None:
            raise ValueError("没有这个档位。")
        if row is not None and not row["available"]:
            raise ValueError("这个档位当前不可用：" + row["reason"])
    with _lock:
        data = _read_settings()
        settings = {mode: _choice(data, mode) for mode in MODES}
        text = json.dumps({**settings, **changes}).encode()
        retry_windows_sharing(write_atomic, RUN_ECONOMY_CHOICE_PATH, text)
