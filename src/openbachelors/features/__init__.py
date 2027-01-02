from ..registry import Registry
from . import (
    act12d6, act1sandbox, agreement_focus, ap_recovery, crisis_rune_icon, deep_sea, event_cards, garrison_edition,
    halfidle_verify1, permanent_side_story_medals, siracusa_map, stage_cutoff,
)
from .base import Feature, check_features


FEATURES: Registry[Feature] = Registry(
    "features", lambda: (
        agreement_focus.ENTRY, stage_cutoff.ENTRY, permanent_side_story_medals.ENTRY, siracusa_map.ENTRY, deep_sea.ENTRY,
        crisis_rune_icon.ENTRY, halfidle_verify1.ENTRY, act12d6.ENTRY, act1sandbox.ENTRY,
        ap_recovery.ENTRY, garrison_edition.ENTRY, event_cards.ENTRY,
    ),
)
check_features(FEATURES)


def notify_retro_progress(player_data, retro_id, timestamp):
    for hook in FEATURES.hooks("retro_progressed"):
        hook(player_data, retro_id, timestamp)
