from . import agreement_focus, permanent_side_story_medals, stage_cutoff
from .base import Feature, check_features


FEATURES: tuple[Feature, ...] = (agreement_focus.FEATURE, stage_cutoff.FEATURE, permanent_side_story_medals.FEATURE)
check_features(FEATURES)


def notify_retro_progress(player_data, retro_id, timestamp):
    for feature in FEATURES:
        if feature.retro_progressed is not None:
            feature.retro_progressed(player_data, retro_id, timestamp)
