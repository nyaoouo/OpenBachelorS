"""act12d6 刻俄柏的灰蕈迷境: hosted nodes."""
from ..base import NodeData
from .entertainment import ENTERTAINMENTS
from .incidents import INCIDENTS
from .rest import REST_CORNER
from .treasure import TREASURES


NODES = NodeData(incidents={**INCIDENTS, **ENTERTAINMENTS, **TREASURES}, rest=REST_CORNER)
