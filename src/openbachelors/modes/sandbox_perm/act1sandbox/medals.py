"""act1sandbox 沙中之火: its four medals, which belong to no medal group of the mode."""
from ....const.filepath import MEDAL_TABLE
from ....medals.award import award_opening_medal, has_earned_medal, set_opening_medal_progress
from ....user.skin_reward import player_owns_skin
from ....util.const_json_loader import const_json_loader
from ....util.faketime import faketime
from ..medals import reclamation_medal_progress
from .goods import kind_of
from .table import TOPIC


_MEDALS = tuple(f"medal_activity_1sandbox_{number:02}" for number in range(1, 5))
_PURCHASE, _CREATE, _ENDING = "GotItemBeforeTime", "ActivitySandboxCreateItem", "ActivitySandboxAchieveEnding"
# Where the run counts what was made of a kind.
_BOOKS = {"FOOD": "cook", "BUILDING": "build"}
_ACTIVE = 1


def _made(theme, kind):
    """Items of a kind made in the run of this theme."""
    part = _BOOKS[kind]
    if part not in theme or "book" not in theme[part]:
        return 0
    return sum(count for key, count in theme[part]["book"].copy().items() if kind_of(key) == kind)


def run_ended(world, result):
    """Keep what the medals count of a run that is over."""
    total = reclamation_medal_progress(world.player_data, TOPIC)
    for kind in _BOOKS:
        total[kind] = total.get(kind, 0) + _made(world.theme, kind)
    if result == "success":
        total["VICTORY"] = total.get("VICTORY", 0) + 1


def refresh(player_data, topic_id, theme):
    timestamp = int(faketime())
    total = reclamation_medal_progress(player_data, topic_id)
    medals = player_data["medal"]["medals"]
    running = "status" in theme and theme["status"]["state"] == _ACTIVE
    for _, rule in const_json_loader[MEDAL_TABLE]["medalList"]:
        medal_id, template = rule["medalId"], rule["template"]
        if medal_id not in _MEDALS or has_earned_medal(medals, medal_id):
            continue
        args = rule["unlockParam"].copy()
        if template == _PURCHASE:
            # The table asks for the skin before a day of 2023; a local run only asks for the skin.
            if player_owns_skin(player_data, args[1]):
                award_opening_medal(player_data, rule, timestamp, allow_outside_window=True)
            continue
        kind, target = args[2], int(args[1])
        count = total.get(kind, 0) + (_made(theme, kind) if template == _CREATE and running else 0)
        if count >= target:
            # The event is over for the table; a local run of it keeps the original condition.
            award_opening_medal(player_data, rule, timestamp, allow_outside_window=True)
        else:
            set_opening_medal_progress(player_data, medal_id, count, target)
