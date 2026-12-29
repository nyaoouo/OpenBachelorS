from ..registry import Registry
from . import (
    act17d7, act25side, deep_sea, explore, hidden_stages, main_16, main_17, mainline_clue, mission_archive, siracusa_map,
    special_story, zone_record_mission,
)


# In call order; explore stays before the mission archive, which reads its mission count.
REGISTRY = Registry("stages", lambda: (
    explore.ENTRY,
    mission_archive.ENTRY,
    mainline_clue.ENTRY,
    hidden_stages.ENTRY,
    deep_sea.ENTRY,
    siracusa_map.ENTRY,
    special_story.ENTRY,
    main_17.ENTRY,
    act17d7.ENTRY,
    act25side.ENTRY,
    zone_record_mission.ENTRY,
))
KEY_ITEMS = Registry("key-items", lambda: (*main_16.ENTRIES, *main_17.ENTRIES))
PASS_RULES = Registry("pass-rules", lambda: special_story.ENTRIES)
