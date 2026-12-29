"""生息演算 at graduation: every version finishes its own account progress."""
from ...graduation import Graduation
from . import TOPICS
from .topics import reclamation_available, reclamation_topics, refresh_opening_reclamation


def _graduate(player_data, timestamp):
    refresh_opening_reclamation(player_data, timestamp)
    for topic_id in reclamation_topics():
        graduated = TOPICS.get(topic_id).graduated
        if graduated is not None:
            graduated(player_data, timestamp)
    # Derived state follows the new progress, so that the next login has nothing left to change.
    refresh_opening_reclamation(player_data, timestamp)


ENTRY = Graduation(
    id="sandbox_perm",
    name="生息演算",
    note="「沙洲遗闻」的地图和建筑、进行中的演算不变。",
    opened=reclamation_available,
    graduated=_graduate,
)
