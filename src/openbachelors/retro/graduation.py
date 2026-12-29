"""retro 别传与插曲: its graduation."""
from .. import content
from ..const.filepath import RETRO_TABLE
from ..graduation import Graduation, keep_unique
from ..quest.graduation import complete_stages
from ..quest.stage import unlock_opening_stages
from ..user.cosmetic_progress import refresh_opening_retro_backgrounds
from ..util.const_json_loader import const_json_loader
from .unlock import (
    MAINLINE_RETRO_TYPE,
    _open_retro_block,
    refresh_opening_retro_coins,
    retro_available,
    retro_opened,
    retro_reward_supported,
    retro_stars,
    retro_trail,
)


def _reached_rewards(player_data, retro_id, timestamp):
    """The rows of an open trail whose stars the account has."""
    trail = retro_trail(retro_id)
    if trail is None or timestamp < trail["trailStartTime"]:
        return []
    stars = retro_stars(player_data, trail)
    return [
        row for _, row in trail["trailRewardList"]
        if row["starCount"] <= stars and retro_reward_supported(retro_id, row)
    ]


def _retro(player_data, timestamp):
    table = const_json_loader[RETRO_TABLE]
    # Mainline retro chapters belong to the mainline entry.
    stories = [
        retro_id for retro_id, act in table["retroActList"]
        if act["customActType"] != MAINLINE_RETRO_TYPE and act["startTime"] <= timestamp
    ]
    claimable = {
        row["trailRewardId"]
        for retro_id in stories for row in _reached_rewards(player_data, retro_id, timestamp)
    }
    for retro_id in stories:
        if not retro_opened(player_data, retro_id, timestamp):
            _open_retro_block(player_data, retro_id)
    zones = table["zoneToRetro"]
    complete_stages(
        player_data,
        [(stage_id, stage) for stage_id, stage in table["stageList"] if zones[stage["zoneId"]] in stories],
        timestamp,
    )
    for retro_id in stories:
        for row in _reached_rewards(player_data, retro_id, timestamp):
            reward_id = row["trailRewardId"]
            claimed = player_data["retro"]["trail"][retro_id]
            if reward_id not in claimable and (reward_id not in claimed or not claimed[reward_id]):
                keep_unique(player_data, [row["rewardItem"]], timestamp)
                claimed[reward_id] = 1
        for hook in content.REGISTRY.hooks("retro_graduated"):
            hook(player_data, retro_id, timestamp)
    # What the next login would grant for this progress.
    refresh_opening_retro_coins(player_data, timestamp)
    refresh_opening_retro_backgrounds(player_data, timestamp)
    unlock_opening_stages(player_data, advance_main_progress=False)


ENTRY = Graduation(
    id="retro",
    name="别传与插曲",
    note="含愚人号和叙拉古人地图。关卡与常驻别传相同的复刻活动，重开时会显示已通关。",
    opened=retro_available,
    graduated=_retro,
)
