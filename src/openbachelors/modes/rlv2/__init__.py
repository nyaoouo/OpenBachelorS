"""rlv2 集成战略: code shared by its themes."""
from functools import cache

from ...registry import Registry
from .base import Theme
from .retained import restore_topics

# This file and the theme packages import no run code at module top: every module of the mode runs them first.


def _themes():
    from .act12d6 import entry as act12d6
    from .rogue_1 import entry as rogue_1
    from .rogue_2 import entry as rogue_2
    from .rogue_3 import entry as rogue_3
    from .rogue_4 import entry as rogue_4
    from .rogue_5 import entry as rogue_5
    from .rogue_6 import entry as rogue_6

    themes = (
        rogue_1.ENTRY, rogue_2.ENTRY, rogue_3.ENTRY, rogue_4.ENTRY, rogue_5.ENTRY, rogue_6.ENTRY, act12d6.ENTRY,
    )
    restore_topics(themes)
    return themes


THEMES: Registry[Theme] = Registry("rlv2-themes", _themes)


@cache
def _plain_theme():
    from .run import Rlv2BasicManager

    return Theme(id="", manager=Rlv2BasicManager)


def theme_of(theme_id) -> Theme:
    """The record of the theme; for an id without one, a record with every default."""
    theme = THEMES.get(theme_id)
    return _plain_theme() if theme is None else theme


def run_catalog(table, theme_id):
    catalog = theme_of(theme_id).run_catalog
    return catalog(table) if catalog else (table["details"][theme_id], ())


def get_rlv2_manager(player_data, request_json, response):
    """The run object of the theme of the game under way, of the base class for an id without a theme."""
    theme_id = player_data["rlv2"]["current"]["game"]["theme"]
    return theme_of(theme_id).manager(player_data, theme_id, request_json, response)


def overview_items() -> list[dict]:
    """Overview rows for the official modules, month squads, month tasks and relic effects that no code answers."""
    from ...const.filepath import ROGUELIKE_TOPIC_TABLE
    from ...util.const_json_loader import const_json_loader
    from .items import unsupported_relic_effects
    from .month_mission import uncounted_month_tasks
    from .month_team import month_team_relic
    from .relic_unlock import unread_conditions

    table = const_json_loader[ROGUELIKE_TOPIC_TABLE]
    modules, items = table["modules"], []
    for theme_id, _ in table["details"]:
        detail, omissions = run_catalog(table, theme_id)
        items.extend(omissions)
        built = {module.id: module for module in theme_of(theme_id).modules}
        listed = list(modules[theme_id]["moduleTypes"].copy()) if theme_id in modules else []
        for kind in listed + [kind for kind in built if kind not in listed]:
            module = built.get(kind)
            if module is None or module.missing is not None:
                reason = "没有本地代码。" if module is None else module.missing
                items.append({"id": f"rlv2-module:{theme_id}:{kind}", "state": "off", "reason": reason})
        items.extend(
            {"id": f"month-team-relic:{theme_id}:{team_id}", "state": "off",
             "reason": "本期月度小队的初始收藏品未知，开局不发放。"}
            for team_id, _ in detail["monthSquad"] if month_team_relic(theme_id, team_id) is None
        )
        if unread := unread_conditions(theme_id):
            listed = "、".join(unread)
            items.append({"id": f"relic-unlock:{theme_id}", "state": "off",
                          "reason": f"这些藏品的解锁条件本地无法读取，不会解锁：{listed}。"})
        for kind, uses, reason in (
            ("month-task", uncounted_month_tasks(theme_id, detail), "这些月度任务需要的玩法或战斗记录本地没有，不会抽到："),
            ("relic-effect", unsupported_relic_effects(theme_id, detail), "带这些效果的藏品不会随机掉落："),
        ):
            if uses:
                listed = "、".join(f"{key}（{len(uses[key])}）" for key in sorted(uses))
                items.append({"id": f"{kind}:{theme_id}", "state": "off", "reason": f"{reason}{listed}。"})
    return items
