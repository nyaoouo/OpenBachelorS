from ....util.opening_deep_sea import GROUP_ID as DEEP_SEA_GROUP_ID
from ....util.opening_siracusa_map import GROUP_ID as SIRACUSA_GROUP_ID
from ..availability import available_suite
from . import deepsea, dossoles, ideal_city, lone_trail, siracusa


ADAPTERS = {
    DEEP_SEA_GROUP_ID: deepsea,
    SIRACUSA_GROUP_ID: siracusa,
    "permanent_sub_5_Lone_Trail": lone_trail,
    "permanent_sidestory_9_Dossoles_Holiday": dossoles,
    "permanent_sidestory_16_Summer_Carnival_City": ideal_city,
}
TEMPLATES = frozenset().union(*(adapter.TEMPLATES for adapter in ADAPTERS.values()))


def qualifying_medals(player_data, suite):
    adapter = ADAPTERS.get(suite.retro_id)
    return adapter.qualifying_medals(player_data, suite) if adapter is not None else set()


def record_story_finish(player_data, retro_id, stage_id, timestamp):
    if ADAPTERS.get(retro_id) is lone_trail and available_suite(retro_id, timestamp) is not None:
        lone_trail.record_story_finish(player_data, retro_id, stage_id, timestamp)
