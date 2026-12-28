"""campaign_v2 剿灭: rotating map and historical training choices for the admin page."""
from ..const.filepath import CAMPAIGN_TABLE, STAGE_TABLE
from ..modes.season_choice import season_choices as season_settings
from ..resource.stock_base import log_off
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime


# The map this account plays, a stage id; absent or None follows the calendar.
CAMPAIGN_CHOICE = "opening_campaign_choice"
CAMPAIGN_ALL = "opening_campaign_all"


def training_choices():
    return [{"id": "all", "name": "常开历期剿灭训练", "available": True, "reason": None}]


def season_choices(timestamp=None):
    """Every rotating map of the table for the admin page, newest first, with why one cannot be chosen."""
    if timestamp is None:
        timestamp = int(faketime())
    table = const_json_loader[CAMPAIGN_TABLE]
    stages = const_json_loader[STAGE_TABLE]["stages"]
    rows = sorted(
        (row for _, row in table["campaignRotateStageOpenTimes"]), key=lambda row: row["startTs"], reverse=True,
    )
    choices = {}
    # A map that rotates twice is listed once, open from its first window.
    for row in rows:
        stage_id = row["stageId"]
        name, reason = stage_id, None
        if stage_id not in table["campaigns"] or stage_id not in stages:
            reason = "数据表缺少这张地图。"
        else:
            name = f"{stages[stage_id]['name'].strip()}（{stages[stage_id]['code']}）"
            if row["startTs"] > timestamp:
                reason = "尚未开放。"
        choices[stage_id] = {"id": stage_id, "name": name, "available": reason is None, "reason": reason}
    return list(choices.values())


def adopt_campaign_choice(player_data):
    """At login: take the map chosen in the admin page, so an open page never meets another one."""
    if not player_data.is_opening:
        return
    settings = season_settings()
    choice = settings["campaign_v2"]
    extra = player_data.extra_save.save_obj
    if extra.get(CAMPAIGN_CHOICE) != choice:
        extra[CAMPAIGN_CHOICE] = choice
    if settings["campaign_all"] == "all":
        extra[CAMPAIGN_ALL] = True
    else:
        extra.pop(CAMPAIGN_ALL, None)


def campaign_all_enabled(player_data):
    return player_data.extra_save.save_obj.get(CAMPAIGN_ALL, False)


def chosen_campaign_map(player_data, timestamp):
    """The stage id which takes the place of the calendar's rotating map, or None."""
    stage_id = player_data.extra_save.save_obj.get(CAMPAIGN_CHOICE)
    if stage_id is None:
        return None
    if any(row["id"] == stage_id and row["available"] for row in season_choices(timestamp)):
        return stage_id
    log_off(f"campaign-choice:{stage_id}", "所选剿灭地图不可用，改为跟随官方轮换。")
    return None
