from . import agreement_focus, stage_cutoff
from .base import Feature, check_features


FEATURES: tuple[Feature, ...] = (agreement_focus.FEATURE, stage_cutoff.FEATURE)
check_features(FEATURES)
