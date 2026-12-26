"""In-game hints: the client's own fading toast and its module mission push."""
import json
import logging
import re
from dataclasses import dataclass
from pathlib import Path

from ..registry import Entry, Registry
from . import message, push


HINT_SETTINGS_PATH = Path("admin_data/hint_settings.json")
MAX_LINES = 3
MAX_NAME = 16
MODULE = "equipmentMission"
# A toast shows the "<...>" of a name as it is; only the game's own markup is dropped.
MARKUP = re.compile(r"<(?:[@$/][^>]*|(?:color|size)=[^>]*|[bi])>")
logger = logging.getLogger(__name__)
# Profile path -> what one login has seen and what still waits; lost with the process.
_accounts = {}


@dataclass(frozen=True, kw_only=True)
class Hint(Entry):
    """A queued toast. For a client-formatted toast the id is its push path and the lines are absent."""

    single: str | None = None
    counted: str | None = None
    switched: bool = True


# The client shows module missions before the free-text lines, then the lines in this order.
HINTS: Registry[Hint] = Registry("hints", lambda: (
    Hint(id=MODULE, switched=False),
    Hint(id="mail", single="收到新邮件：{}", counted="收到 {} 封新邮件"),
    Hint(id="WEEKLY", single="每周任务可领取：{}", counted="有 {} 个每周任务可领取"),
    Hint(id="ACTIVITY", single="活动任务可领取：{}", counted="有 {} 个活动任务可领取"),
))


class _Account:
    def __init__(self):
        self.mails = None
        self.waiting = {}


def _account(player_data):
    if not player_data.is_opening:
        return None
    return _accounts.setdefault(player_data.opening_profile_path, _Account())


def load_hints_enabled() -> bool:
    try:
        settings = json.loads(HINT_SETTINGS_PATH.read_bytes())
    except FileNotFoundError:
        return True
    except (OSError, ValueError) as error:
        logger.warning("Could not load hint settings: %s", error)
        return True
    if isinstance(settings, dict) and type(settings.get("enabled")) is bool:
        return settings["enabled"]
    logger.warning("Hint settings must include a boolean enabled field")
    return True


def forget(player_data):
    """Start over at a login: nothing that waits or already lies there is told."""
    _accounts.pop(player_data.opening_profile_path, None)


def mail_waiting(player_data, subjects):
    """Take the unclaimed mails as {id: subject}; the first call after a login only remembers them."""
    account = _account(player_data)
    if account is None:
        return
    if account.mails is None:
        account.mails = set(subjects)
        return
    for mail_id, subject in subjects.items():
        if mail_id not in account.mails:
            account.waiting["mail", mail_id] = subject
    account.mails.update(subjects)


def enqueue(player_data, kind, key, name=None):
    """Queue one hint per kind and object until the next successful reply."""
    account = _account(player_data)
    if account is not None:
        account.waiting[kind, key] = name


def _line(template, name):
    name = " ".join(MARKUP.sub("", name).split())
    return template.format(name if len(name) <= MAX_NAME else name[:MAX_NAME - 1] + "…")


def deliver(player_data, response):
    """Move what waits for this account into the reply's push messages."""
    account = _account(player_data)
    if account is None or not account.waiting:
        return
    waiting, account.waiting = account.waiting, {}
    enabled = load_hints_enabled()
    alerts = []
    for hint in HINTS:
        if hint.switched and not enabled:
            continue
        entries = {key: name for (kind, key), name in waiting.items() if kind == hint.id}
        if not entries:
            continue
        if hint.single is None:
            push(response, message(hint.id, {"idList": list(entries)}))
            continue
        if len(entries) > MAX_LINES:
            lines = [hint.counted.format(len(entries))]
        else:
            lines = [_line(hint.single, name) for name in entries.values()]
        alerts.extend({"text": line, "param": []} for line in lines)
    if alerts:
        push(response, message("buildingUnlockWorkshopFormula", {"alert": alerts}))
