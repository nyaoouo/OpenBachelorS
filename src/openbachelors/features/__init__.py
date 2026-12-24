from ..registry import Registry
from . import agreement_focus, permanent_side_story_medals, stage_cutoff
from .base import Feature, check_features


FEATURES: Registry[Feature] = Registry(
    "features", lambda: (agreement_focus.ENTRY, stage_cutoff.ENTRY, permanent_side_story_medals.ENTRY),
)
check_features(FEATURES)


def notify_retro_progress(player_data, retro_id, timestamp):
    for hook in FEATURES.hooks("retro_progressed"):
        hook(player_data, retro_id, timestamp)
