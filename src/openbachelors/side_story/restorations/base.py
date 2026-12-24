from dataclasses import dataclass

from ...registry import Entry


@dataclass(frozen=True, kw_only=True)
class Restoration(Entry):
    """What the archived resources of one event need besides the common rebuild; the id is the activity id."""

    # Bundle that holds the recompiled levels
    level_bundle: str
    # Number of levels to recompile into it; None when the prepared input already is the finished bundle
    levels: int | None = None
    # The archive is a Unity 2017 one, read through a prepared projection of its index
    unity_2017: bool = False
    # Event the stage files are named after, when a rerun keeps those of the first run
    stage_activity_id: str | None = None
    # Kinds of activity route the archive must hold
    routes: frozenset[str] = frozenset({"ZONE_MAP", "TEMPLATE_SHOP", "TEMPLATE_MISSION"})
    # Lighting bundle kept apart from the current one of the same name
    lighting_bundle: str | None = None
    # Sound bundle whose CAB collides with a current one
    audio_bundle: str | None = None
    # Story backgrounds the current bundle with the same CAB lacks
    background_bundle: str | None = None
