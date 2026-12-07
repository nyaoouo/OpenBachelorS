import json
import logging
import time
from math import isfinite
from pathlib import Path
from urllib.parse import parse_qsl


ASSIST_PATH = Path("admin_data/assist.json")
ASSIST_KEYS = (
    "auto_win", "eat_enemy", "speed_3x", "zero_cost", "zero_deploy_cnt", "deploy_everywhere",
    "zero_cooldown", "unlimited_token", "no_sp", "withdraw_everything", "heal_everyone",
    "unlimited_ammo", "global_range", "anti_air", "true_aoe", "no_ban_card", "cloner_assist",
    "allow_dup_char", "auto_skill",
)
STATUS_KEYS = (
    "v", "stage", "il2cpp", "hooks", "bad", "battle", "wins", "last_win", "rev", "rva", "err", "up",
)
STATUS_VALUE_LIMIT = 512
DEFAULT_WIN_DELAY = 3.0
MAX_WIN_DELAY = 600
logger = logging.getLogger(__name__)
state_cache = None
last_client = None
poll_count = 0


def default_state():
    return {
        "schema": 1, "rev": 0, "win_delay_s": DEFAULT_WIN_DELAY,
        **{key: False for key in ASSIST_KEYS},
    }


def clean_state(raw):
    state = default_state()
    if not isinstance(raw, dict):
        return state
    rev = raw.get("rev")
    if isinstance(rev, int) and not isinstance(rev, bool) and rev >= 0:
        state["rev"] = rev
    delay = raw.get("win_delay_s")
    if (
        isinstance(delay, (int, float)) and not isinstance(delay, bool)
        and isfinite(delay) and 0 <= delay <= MAX_WIN_DELAY
    ):
        state["win_delay_s"] = float(delay)
    for key in ASSIST_KEYS:
        if isinstance(raw.get(key), bool):
            state[key] = raw[key]
    return state


def load_state():
    global state_cache
    if state_cache is None:
        try:
            raw = json.loads(ASSIST_PATH.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                raise ValueError("not a JSON object")
        except FileNotFoundError:
            raw = None
        except (OSError, ValueError, RecursionError) as error:
            logger.warning("Could not load the battle assist settings: %s", error)
            raw = None
        state_cache = clean_state(raw)
    return dict(state_cache)


def merged_state(updates):
    state = load_state()
    state.update(updates)
    state["rev"] += 1
    if "win_delay_s" in updates:
        state["win_delay_s"] = float(updates["win_delay_s"])
    return state


def accept_state(state):
    global state_cache
    state_cache = dict(state)


def encode_state(state):
    return json.dumps(state, ensure_ascii=False).encode()


def record_poll(peer, query_string):
    global last_client, poll_count
    status = {}
    query = query_string.decode("utf-8", errors="replace")
    for name, value in parse_qsl(query, keep_blank_values=True, errors="replace"):
        if name in STATUS_KEYS:
            status[name] = value[:STATUS_VALUE_LIMIT]
    last_client = {"peer": peer, "ts": time.time(), "status": status}
    poll_count += 1


def admin_view():
    client = None
    if last_client is not None:
        client = {
            **last_client, "age_s": round(max(0.0, time.time() - last_client["ts"]), 1),
        }
    return {"state": load_state(), "client": client, "polls": poll_count}
