"""act36side 泰拉饭: how its archived resources are rebuilt."""
from .base import Restoration


ENTRY = Restoration(
    id="act36side", level_bundle="gamedata/levels/activities.ab", unity_2017=True,
    routes=frozenset({"ZONE_MAP", "TEMPLATE_SHOP"}),
)
