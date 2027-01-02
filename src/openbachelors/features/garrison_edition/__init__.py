"""act3autochess 卫戍协议: the title pictures, the goals and the medals of a chosen older edition."""
from ..base import Feature


def _resource_refresh_due(settings, timestamp):
    from ...modes.auto_chess_perm.editions import MODE
    from ...modes.season_choice import season_choice

    choice = season_choice(MODE)
    # An edition that is not installed yet waits for its own build.
    return choice in (None, *settings.get("garrisonInstalled", ())) and settings.get("garrisonChosen") != choice


ENTRY = Feature(id="garrison_edition", resource_refresh_due=_resource_refresh_due)
