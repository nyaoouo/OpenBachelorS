"""act50side 泡影苍霆: how its archived resources are rebuilt."""
from .base import Restoration


ENTRY = Restoration(
    id="act50side", level_bundle="anon/eeec28316d51334582a9825207cf37c5.bin", levels=19,
    routes=frozenset({"ZONE_MAP", "BATTLE_FINISH", "SQUAD_HOME_PLUGIN", "STAGE_PREVIEW_PLUGIN"}),
    audio_bundle="audio/custom_se/act50side.ab",
)
