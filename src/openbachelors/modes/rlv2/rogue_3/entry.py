"""rogue_3 探索者的银凇止境: its record in THEMES."""
from ..base import Theme
from ..merchant_battle import bank_closed
from ..month_mission import with_common_tasks
from .archive import ARCHIVE, ENDBOOK, ENDING_LISTS
from .battle_pay import BATTLE_PAY
from .challenge import INVESTIGATIONS
from .course import COURSE
from . import chaos, totem_buff, vision
from .endings import end_zone
from .explore import repair_own_floors
from .init_support import INIT_SUPPORT
from .monthly import MONTHLY
from .nodes import NODES
from .relic_unlocks import RELIC_UNLOCKS
from .portal import mazes_passed, relic_pool
from .relics import GIFT_POOLS
from .routes import router
from .run import Rlv2Theme3BasicManager
from .sight import refresh_sight


def resume_run(run):
    """Login: repair the floors of an older build and give its floor the sight."""
    repair_own_floors(run)
    refresh_sight(run)


ENTRY = Theme(
    id="rogue_3",
    manager=Rlv2Theme3BasicManager,
    router=router,
    investigations=INVESTIGATIONS,
    monthly=with_common_tasks(MONTHLY),
    battle_pay=BATTLE_PAY,
    nodes=NODES,
    init_support=INIT_SUPPORT,
    course=COURSE,
    bank_closed=bank_closed,
    archive=ARCHIVE,
    ending_lists=ENDING_LISTS,
    endbook=ENDBOOK,
    modules=(chaos.ENTRY, totem_buff.ENTRY, vision.ENTRY),
    node_types={"BATTLE": 1, "ELITE_BATTLE": 2, "BOSS_BATTLE": 4, "SHOP": 4096},
    timed_endings=("ro3_ending_1", "ro3_ending_2", "ro3_ending_3", "ro3_ending_4"),
    hope_rules=((6, ("TIER_4", "TIER_5", "TIER_6"), 1, None),),
    medal_facts={"totem_use": "Rlv2TotemResonance"},
    medal_fact_met=lambda fact: fact["kind"] != "totem_use" or fact.get("synergy") is True,
    end_zone=end_zone,
    relic_unlocks=RELIC_UNLOCKS,
    unlock_points=25,
    bank_per_shop=True,
    gift_pools=GIFT_POOLS,
    relic_pool=relic_pool,
    resume_run=resume_run,
    side_floors_passed=mazes_passed,
    most_floors_passed=7,
)
"""rogue_3 探索者的银凇止境."""
