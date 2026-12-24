from ...registry import Registry
from . import act1r6sre, act24sre, act32side, act36side, act45side, act50side, act54side
from .base import Restoration


RESTORATIONS: Registry[Restoration] = Registry("side-story-restorations", lambda: (
    act45side.ENTRY, act54side.ENTRY, act32side.ENTRY, act1r6sre.ENTRY, act24sre.ENTRY, act50side.ENTRY, act36side.ENTRY,
))
