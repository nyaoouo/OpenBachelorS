"""特勤培训 at graduation."""
from ..graduation import Graduation
from .nodes import finish_training


def _trained(player_data, timestamp):
    finish_training(player_data)


ENTRY = Graduation(id="special_operator", name="特勤培训", graduated=_trained)
