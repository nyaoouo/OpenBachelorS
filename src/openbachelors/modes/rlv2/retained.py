"""Themes which are old events: their rows in the topic table of Integrated Strategies."""
from functools import partial

from ...const.filepath import ROGUELIKE_TOPIC_TABLE
from ...util.const_json_loader import AFTER_LOAD, const_json_loader


def merged_topics(table, rows):
    """The topic table with the rows of a retained theme."""
    return table | {section: table[section] | added for section, added in rows.items()}


def _with_themes(themes, table):
    for theme in themes:
        table = merged_topics(table, const_json_loader[theme.retained.rows].copy())
    return table


def restore_topics(themes):
    """Run when the themes are registered, so that every rule reads one table."""
    retained = [theme for theme in themes if theme.retained is not None]
    AFTER_LOAD[ROGUELIKE_TOPIC_TABLE.rpartition("/")[2]] = partial(_with_themes, retained)
    if ROGUELIKE_TOPIC_TABLE in const_json_loader and (table := const_json_loader[ROGUELIKE_TOPIC_TABLE]).loaded:
        table.json_obj = _with_themes(retained, table.json_obj)


def published(theme):
    """Whether the resources which the client loads hold this theme; an official one is always there."""
    from ...resource.state import active_resources

    if theme.retained is None:
        return True
    active, setting = active_resources(), theme.retained.setting
    return active is not None and active.settings.get(setting) is True and not active.settings.get(setting + "Missing")
