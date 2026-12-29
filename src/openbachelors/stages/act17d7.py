"""The 2021 April page plays LTTB through the ordinary quest routes."""

from ..content.base import Content
from ..util.faketime import faketime


STAGE = "act17d7_01"


def _playable(player_data, stage_id):
    if stage_id == STAGE:
        from ..activities.by_type.april_fool import collection_open

        return collection_open(int(faketime()))


def _sync(player_data, timestamp):
    stages = player_data["dungeon"]["stages"]
    if STAGE not in stages and _playable(player_data, STAGE):
        from ..quest.stage import _new_opening_stage_record

        stages[STAGE] = _new_opening_stage_record(STAGE)


ENTRY = Content(id="act17d7", synced=_sync, stage_unlockable=_playable, stage_playable=_playable)
