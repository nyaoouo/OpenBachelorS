"""act24sre 落叶逐火·复刻: how its archived resources are rebuilt."""
from .base import Restoration


ENTRY = Restoration(
    id="act24sre", level_bundle="anon/eeec28316d51334582a9825207cf37c5.bin", levels=19, stage_activity_id="act24side",
    routes=frozenset({"ZONE_MAP", "BATTLE_FINISH", "SQUAD_HOME_PLUGIN", "STAGE_PREVIEW_PLUGIN"}),
    background_bundle="avg/bg/avg_bkg_h1_36_0.ab",
)
