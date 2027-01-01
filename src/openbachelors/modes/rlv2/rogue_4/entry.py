"""rogue_4 萨卡兹的无终奇语: its record in THEMES."""
from ..base import Theme
from ..merchant_battle import bank_closed
from ..month_mission import with_common_tasks
from .archive import ARCHIVE, ENDBOOK, ENDING_LISTS
from .battle_pay import BATTLE_PAY
from .challenge import INVESTIGATIONS
from .course import COURSE
from .drop_pools import DROP_POOLS, GIFT_POOLS
from . import disaster, fragment, node_upgrade
from .endings import end_zone
from .init_support import INIT_SUPPORT
from .monthly import MONTHLY
from .nodes import NODES
from .portal import portals_passed
from .routes import router
from .relic_unlocks import RELIC_UNLOCKS
from .run import Rlv2Theme4BasicManager
from .shop import bank_terms


ENTRY = Theme(
    id="rogue_4",
    manager=Rlv2Theme4BasicManager,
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
    modules=(fragment.ENTRY, disaster.ENTRY, node_upgrade.ENTRY),
    timed_endings=None,
    later_costs=True,
    random_set_ticket="vip",
    # PRTS: they play on the lowest difficulty without its weaker enemies.
    investigation_difficulty=False,
    extra_pickup_items=("rogue_4_max_weight",),
    hope_rules=((13, ("TIER_5",), 1, None), (15, ("TIER_6",), 1, None)),
    # difficulties.rogue_4 ruleDesc: every key edge costs one more idea from this grade.
    key_edge_grade=16,
    medal_facts={"alchemy_complete": "UseAlchemy", "perm_upgrade": "PermUpgrade"},
    end_zone=end_zone,
    side_floors_passed=portals_passed,
    most_floors_passed=7,
    resume_run=Rlv2Theme4BasicManager.restore_modules,
    relic_unlocks=RELIC_UNLOCKS,
    unlock_points=25,
    drop_pools=DROP_POOLS,
    gift_pools=GIFT_POOLS,
    bank_per_shop=True,
    bank_terms=bank_terms,
)
"""rogue_4 萨卡兹的无终奇语."""
