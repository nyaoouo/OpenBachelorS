"""Overview rows for obtainable medals that no path awards."""
from collections import defaultdict

from ..const.filepath import ACTIVITY_TABLE, MEDAL_TABLE
from ..modes.rlv2 import medals as roguelike_medals
from ..modes.sandbox_perm.medals import awards_reclamation_medal, reclamation_theme_medals
from ..modes.sandbox_perm.topics import opening_reclamation_topics
from . import building
from ..campaign_v2 import battle as campaign_v2_battle
from ..char_build import handbook
from ..recal_rune import battle as recal_rune_battle
from ..tower import records as tower_records
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from .award import medal_in_window, refresh_can_award
from ..resource.stock_base import log_unsupported, unsupported_rows


# Paths that judge every row of their templates; the refresh and reclamation judge row by row.
PATH_TEMPLATES = frozenset().union(
    building.MEDAL_TEMPLATES, campaign_v2_battle.MEDAL_TEMPLATES, handbook.MEDAL_TEMPLATES,
    recal_rune_battle.MEDAL_TEMPLATES, tower_records.MEDAL_TEMPLATES, roguelike_medals.medal_templates(),
)


def overview_items() -> list[dict]:
    """One row per template; set medals follow their parts, and medals of an activity's group are left out."""
    timestamp = int(faketime())
    theme_medals = reclamation_theme_medals(opening_reclamation_topics())
    activities = const_json_loader[ACTIVITY_TABLE]["basicInfo"]
    owned = {row["medalGroupId"] for _, row in activities if "medalGroupId" in row}
    activity_medals = {
        medal_id for _, group in const_json_loader[MEDAL_TABLE]["medalTypeData"]["activityMedal"]["groupData"]
        if "groupId" in group and group["groupId"] in owned and "medalId" in group for _, medal_id in group["medalId"]
    }
    missing = defaultdict(list)
    for index, rule in const_json_loader[MEDAL_TABLE]["medalList"]:
        try:
            template = rule["template"]
            if template is None or not medal_in_window(rule, timestamp):
                continue
            if not activity_medals.isdisjoint((rule["medalId"], rule["originMedal"])):
                continue
            if not (
                template in PATH_TEMPLATES or refresh_can_award(rule) or awards_reclamation_medal(rule, theme_medals)
            ):
                missing[template].append(rule["medalName"])
        except (KeyError, TypeError, ValueError, IndexError):
            log_unsupported(f"medal:{index}", "蚀刻章表中有一行无法读取。")
    return unsupported_rows(
        "medal-template", missing, "{count} 枚可获得的蚀刻章用条件模板 {key}（如「{first}」），本地没有发放途径。",
    )
