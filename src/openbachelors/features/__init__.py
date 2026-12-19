from . import stage_cutoff
from .base import Feature, check_features


FEATURES: tuple[Feature, ...] = (stage_cutoff.FEATURE,)
check_features(FEATURES)
