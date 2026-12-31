"""The daily and weekly limits of the base: credit, clues, the message board and trust."""
from .clue import CLUE_RECEIVE_DAY
from .intimacy import TRUST_CLOCK
from .meeting import MEETING_CLOCK
from .visit import ASSIST_USE, BOARD_CLAIMS, CREDIT_DAY, PARTY_REWARDS, VISITS, week_start_day
from ..limit_reset import LimitReset, set_back
from ..mission.missions import DAY_SECONDS, mission_day
from ..social.friends import OPENING_SOCIAL_PATH, read_opening_social
from ..util.profile_store import profile_id, write_opening_profile


def _board_visits(player_data):
    """The shared state and in it the visits this player's board has received."""
    state = read_opening_social()
    uid = state["uids"].get(profile_id(player_data.opening_profile_path))
    return state, state.get(VISITS, {}).get(uid, [])


def _credit_day(player_data, timestamp):
    today = mission_day(timestamp)
    extra = player_data.extra_save.save_obj
    if extra.get(CREDIT_DAY, -1) >= today:
        extra[CREDIT_DAY] = today - 1
        # The assist clears move with the day, so the next credit sync offers them as yesterday's.
        if ASSIST_USE in extra:
            extra[ASSIST_USE]["day"] -= 1
    if PARTY_REWARDS in extra:
        set_back(extra[PARTY_REWARDS], "day", today)
    # Today's visitors become yesterday's and may count again, unless yesterday is in the last board week.
    if today != week_start_day(today):
        state, records = _board_visits(player_data)
        visited = [record for record in records if record["day"] == today]
        for record in visited:
            record["day"] -= 1
        if visited:
            write_opening_profile(OPENING_SOCIAL_PATH, state)


def _board_week(player_data, timestamp):
    week = week_start_day(mission_day(timestamp))
    extra = player_data.extra_save.save_obj
    claims = extra.get(BOARD_CLAIMS, {})
    state, records = _board_visits(player_data)
    # With nothing of this week, a second press would age last week's visits and their reward away.
    if str(week) not in claims and all(record["day"] < week for record in records):
        return
    for record in records:
        record["day"] -= 7
    if records:
        write_opening_profile(OPENING_SOCIAL_PATH, state)
    extra[BOARD_CLAIMS] = {str(int(start) - 7): amount for start, amount in claims.items()}


def _clues(player_data, timestamp):
    today = mission_day(timestamp)
    extra = player_data.extra_save.save_obj
    set_back(extra, CLUE_RECEIVE_DAY, today)
    if MEETING_CLOCK in extra:
        set_back(extra[MEETING_CLOCK], "day", today)


def _trust(player_data, timestamp):
    # Before the last 04:00, so the next sync fills every trust bubble again.
    set_back(player_data.extra_save.save_obj, TRUST_CLOCK, mission_day(timestamp) * DAY_SECONDS - 4 * 3600)


ENTRIES = (
    LimitReset(id="base_credit", name="信用领取、趴体与留言板", day=_credit_day, week=_board_week),
    LimitReset(id="meeting_clue", name="线索接收与每日线索", day=_clues),
    LimitReset(id="base_trust", name="基建信赖互动", day=_trust),
)
