"""Medals at graduation."""
from .award import has_earned_medal
from ..const.filepath import MEDAL_TABLE
from ..graduation import Graduation, keep_unique
from ..util.const_json_loader import const_json_loader


def _medals(player_data, timestamp):
    medals = player_data["medal"]["medals"]
    for _, rule in const_json_loader[MEDAL_TABLE]["medalList"]:
        medal_id = rule["medalId"]
        if has_earned_medal(medals, medal_id):
            continue
        row = {"id": medal_id, "val": [], "fts": timestamp, "rts": timestamp}
        # Written as a claim leaves it, so that the reward of the medal is not offered again.
        for _, group in rule["medalRewardGroup"] or ():
            row["reward"] = group["groupId"]
            keep_unique(player_data, [item for _, item in group["itemList"]], timestamp)
        medals[medal_id] = row


ENTRY = Graduation(
    id="medals",
    name="蚀刻章",
    graduated=_medals,
)
