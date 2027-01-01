"""rogue_5 岁的界园志异: its record in THEMES."""
from ..base import Theme
from ..month_mission import with_common_tasks
from .archive import ARCHIVE, ENDBOOK, ENDING_LISTS
from .battle_pay import BATTLE_PAY
from .challenge import INVESTIGATIONS
from .course import COURSE
from .drop_pools import DROP_POOLS
from . import candle, copper, sky, wrath
from .endings import end_zone
from .init_support import INIT_SUPPORT
from .monthly import MONTHLY
from .nodes import NODES
from .routes import router
from .sky import sky_floors_passed
from .sky_effects import sky_relic_pool
from .sky_shop import bank_closed
from .relic_unlocks import RELIC_UNLOCKS
from .run import Rlv2Theme5BasicManager
from .talents import ending_paid


ENTRY = Theme(
    id="rogue_5",
    manager=Rlv2Theme5BasicManager,
    bank_closed=bank_closed,
    investigations=INVESTIGATIONS,
    router=router,
    monthly=with_common_tasks(MONTHLY),
    battle_pay=BATTLE_PAY,
    nodes=NODES,
    init_support=INIT_SUPPORT,
    course=COURSE,
    archive=ARCHIVE,
    ending_lists=ENDING_LISTS,
    endbook=ENDBOOK,
    modules=(copper.ENTRY, wrath.ENTRY, candle.ENTRY, sky.ENTRY),
    timed_endings=("ro5_ending_1", "ro5_ending_2", "ro5_ending_3", "ro5_ending_4", "ro5_ending_5"),
    later_costs=True,
    random_set_ticket="vip",
    hope_rules=((8, ("TIER_5",), 1, None), (15, ("TIER_6",), 1, None)),
    node_medal="Rlv2PassNodeStrict",
    medal_facts={
        "yan_copper_draw": "Rlv2CopperDraw",
        "yan_copper_redraw": "Rlv2CopperDraw",
        "yan_sky_enter": "Rlv2SpecialZoneEnter",
    },
    end_zone=end_zone,
    side_floors_passed=sky_floors_passed,
    most_floors_passed=7,
    ending_paid=ending_paid,
    resume_run=Rlv2Theme5BasicManager.restore_pending,
    relic_unlocks=RELIC_UNLOCKS,
    unlock_points=25,
    bank_per_shop=True,
    relic_pool=sky_relic_pool,
    drop_pools=DROP_POOLS,
    extra_pickup_items=("rogue_5_stash_recruit", "rogue_5_stash_recruit_limit"),
)
"""rogue_5 岁的界园志异."""
