"""In-game hints: the client's own fading toast and its module mission push."""
import json
import logging
import re
from pathlib import Path


HINT_SETTINGS_PATH = Path("admin_data/hint_settings.json")
# Kind -> (line of one hint, line that stands for more than MAX_LINES of them).
LINES = {
    "mail": ("收到新邮件：{}", "收到 {} 封新邮件"),
    "WEEKLY": ("每周任务可领取：{}", "有 {} 个每周任务可领取"),
    "ACTIVITY": ("活动任务可领取：{}", "有 {} 个活动任务可领取"),
}
MAX_LINES = 3
MAX_NAME = 16
MODULE = "module"
# A toast shows the "<...>" of a name as it is; only the game's own markup is dropped.
MARKUP = re.compile(r"<(?:[@$/][^>]*|(?:color|size)=[^>]*|[bi])>")
logger = logging.getLogger(__name__)
# Profile path -> what one login has seen and what still waits; lost with the process.
_accounts = {}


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


def mission_claimable(player_data, kind, mission_id, description):
    account = _account(player_data)
    if account is not None:
        account.waiting[kind, mission_id] = description


def module_mission_reached(player_data, mission_id):
    account = _account(player_data)
    if account is not None:
        account.waiting[MODULE, mission_id] = None


def _line(template, name):
    name = " ".join(MARKUP.sub("", name).split())
    return template.format(name if len(name) <= MAX_NAME else name[:MAX_NAME - 1] + "…")


def push(player_data, response):
    """Move what waits for this account into the reply's push messages."""
    account = _account(player_data)
    if account is None or not account.waiting or "errorCode" in response:
        return
    waiting, account.waiting = account.waiting, {}
    messages = []
    modules = [key for kind, key in waiting if kind == MODULE]
    if modules:
        messages.append({"path": "equipmentMission", "payload": {"idList": modules}})
    alerts = []
    if load_hints_enabled():
        for kind, (single, counted) in LINES.items():
            names = [name for (waiting_kind, _), name in waiting.items() if waiting_kind == kind]
            lines = [counted.format(len(names))] if len(names) > MAX_LINES else [_line(single, name) for name in names]
            alerts.extend({"text": line, "param": []} for line in lines)
    if alerts:
        messages.append({"path": "buildingUnlockWorkshopFormula", "payload": {"alert": alerts}})
    if messages:
        response.setdefault("pushMessage", []).extend(messages)
