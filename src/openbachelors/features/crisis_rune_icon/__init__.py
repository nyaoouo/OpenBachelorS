"""crisis 经典合约图标."""
from ..base import Feature


def _resource_refresh_due(settings, timestamp):
    from ...crisis_v2 import rune_icon

    # None means no map, False means the optional icons were unavailable for this build.
    return (settings.get("classicIcons") is not None) != rune_icon.requested()


ENTRY = Feature(id="crisis_rune_icon", resource_refresh_due=_resource_refresh_due)
