"""What an account login does for crisis_v2."""
from ..medals.crisis_v2 import judge_crisis_medals
from .season import switch_crisis_season


def log_in_crisis(player_data, timestamp):
    """Move the account to the open season, then award what its save there has earned."""
    switch_crisis_season(player_data)
    judge_crisis_medals(player_data, timestamp)
