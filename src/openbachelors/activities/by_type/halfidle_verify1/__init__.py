"""HALFIDLE_VERIFY1 次生预案."""

from ...base import SideStoryPlay
from . import battle, depot, recruit, rewards, tech
from .state import ACTIVITY_IDS, ACTIVITY_TYPE, refresh, router


ENTRY = SideStoryPlay(
    id=ACTIVITY_TYPE, keys=ACTIVITY_IDS, refresh=refresh, router=router, coin_field=None,
    missions=rewards.MISSIONS, milestones=rewards.TRACK, medal_templates=rewards.MEDALS,
    battle_started=battle.started, battle_judged=battle.judge, battle_counted=battle.settle,
)
