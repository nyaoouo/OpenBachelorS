from .assistant_report import observe_assistants
from .rooms import building_available, sync_opening_factories, sync_opening_power
from .efficiency import BASE_EFFICIENCY_STATE, base_multiplier, load_base_efficiency
from .dormitory import sync_dormitories
from .facilities import sync_opening_facility_timers, sync_training_speed
from .hire import sync_opening_hire
from .meeting import sync_opening_meeting
from .recycle import sync_recycle_rooms
from .trading import sync_trading_rooms
from .workforce import sync_workforce
from .workshop import sync_opening_workshop


def sync_opening_producers(player_data, timestamp, *, previous_multiplier=None):
    stopped_at = (
        sync_opening_factories(player_data, timestamp)
        | sync_opening_hire(player_data, timestamp)
        | sync_opening_meeting(player_data, timestamp)
        | sync_trading_rooms(player_data, timestamp)
        | sync_recycle_rooms(player_data, timestamp, previous_multiplier=previous_multiplier)
    )
    sync_training_speed(player_data, timestamp)
    sync_dormitories(player_data, timestamp)
    return stopped_at


def sync_base_interval(player_data, timestamp, efficiency, previous_multiplier=None):
    stopped_at = sync_opening_producers(player_data, timestamp, previous_multiplier=previous_multiplier)
    stopped_at.update(sync_opening_facility_timers(player_data, timestamp, efficiency))
    sync_workforce(player_data, timestamp, stopped_at)
    # Refresh bonuses from current morale at the same timestamp.
    sync_opening_producers(player_data, timestamp)
    sync_opening_power(player_data, timestamp)
    sync_workforce(player_data, timestamp)
    sync_opening_workshop(player_data, timestamp)


def sync_opening_base_clock(player_data, timestamp):
    if not player_data.is_opening or not building_available(player_data):
        return
    observe_assistants(player_data, timestamp)
    efficiency = load_base_efficiency().effective_through(timestamp)
    extra = player_data.extra_save.save_obj
    applied = extra.get(BASE_EFFICIENCY_STATE)
    if applied is None:
        # New profiles should start at their own clock, even if a rate was set earlier.
        initial_clock = player_data["building"]["status"]["labor"]["lastUpdateTime"]
        cursor = min(timestamp, initial_clock)
        starting_rate = efficiency.multiplier_at(cursor)
        if starting_rate != 1:
            extra[BASE_EFFICIENCY_STATE] = {"timestamp": cursor, "multiplier": starting_rate}
            sync_base_interval(player_data, cursor, efficiency, previous_multiplier=1)
    else:
        cursor = applied["timestamp"]
        if cursor > timestamp:
            return

    for start, multiplier in efficiency.changes:
        if cursor < start <= timestamp:
            previous_multiplier = base_multiplier(player_data)
            extra[BASE_EFFICIENCY_STATE] = {"timestamp": start, "multiplier": multiplier}
            sync_base_interval(player_data, start, efficiency, previous_multiplier)

    previous_multiplier = base_multiplier(player_data)
    if previous_multiplier != efficiency.configured_multiplier:
        # A profile restored without its server's settings keeps its saved progress.
        extra[BASE_EFFICIENCY_STATE] = {"timestamp": timestamp, "multiplier": efficiency.configured_multiplier}
    sync_base_interval(player_data, timestamp, efficiency, previous_multiplier)
