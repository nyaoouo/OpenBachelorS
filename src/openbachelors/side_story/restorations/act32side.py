"""act32side 水晶箭行动: how its archived resources are rebuilt."""
from .base import Restoration


ENTRY = Restoration(
    id="act32side", level_bundle="gamedata/levels/activities.ab", unity_2017=True,
    routes=frozenset({"ZONE_MAP", "TEMPLATE_SHOP"}),
)
