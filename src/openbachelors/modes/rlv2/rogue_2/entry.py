"""rogue_2 水月与深蓝之树: its record in THEMES."""
from ..base import Theme
from ..merchant_battle import bank_closed
from ..month_mission import with_common_tasks
from .archive import ARCHIVE, ENDBOOK, ENDING_LISTS
from .battle_pay import BATTLE_PAY
from .challenge import INVESTIGATIONS
from .course import COURSE
from . import dice, san_check
from .endings import end_zone
from .floors import floor_route
from .init_support import INIT_SUPPORT
from .monthly import MONTHLY
from .nodes import NODES
from .portal import cradles_passed
from .routes import router
from .relic_unlocks import RELIC_UNLOCKS
from .run import Rlv2Theme2BasicManager
from .scene import SCENES
from .variation import TICKET_POOL, draw_ticket
from .virtue import repair_run


ENTRY = Theme(
    id="rogue_2",
    manager=Rlv2Theme2BasicManager,
    scene_choices=SCENES,
    investigations=INVESTIGATIONS,
    router=router,
    monthly=with_common_tasks(MONTHLY),
    battle_pay=BATTLE_PAY,
    nodes=NODES,
    init_support=INIT_SUPPORT,
    course=COURSE,
    bank_closed=bank_closed,
    archive=ARCHIVE,
    ending_lists=ENDING_LISTS,
    endbook=ENDBOOK,
    modules=(san_check.ENTRY, dice.ENTRY),
    node_types={"BATTLE": 1, "ELITE_BATTLE": 2, "BOSS_BATTLE": 4, "SHOP": 4096},
    hope_rules=((4, ("TIER_3", "TIER_4", "TIER_5", "TIER_6"), 1, None),),
    run_medals={"Rlv2CompleteNodeMission": lambda run: run.get("nodeMission", {}).get("phase") == "claimed"},
    # PRTS 深入探索: the commissions of an investigation count for 郁金香的谢礼.
    investigation_medals=frozenset({"Rlv2CompleteNodeMission"}),
    end_zone=end_zone,
    side_floors_passed=cradles_passed,
    # The score table of PRTS goes beyond the six floors of the season.
    most_floors_passed=7,
    floor_route=floor_route,
    relic_unlocks=RELIC_UNLOCKS,
    unlock_points=25,
    drop_pools={TICKET_POOL: draw_ticket},
    resume_run=repair_run,
)
"""rogue_2 水月与深蓝之树."""
