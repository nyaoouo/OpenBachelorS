"""被歌颂的影子: its last gift depends on the 植浆 held before the event."""
from .incidents import SAP
from ..route import has_route_relic


_DANCE_SAP = "blackflowDanceSap"


def note_dance(progress, current, family):
    if family == "normal4":
        progress[_DANCE_SAP] = has_route_relic(current, SAP)


def danced_with_sap(progress):
    return progress.get(_DANCE_SAP, False)
