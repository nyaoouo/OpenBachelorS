"""rogue_1 傀影与猩红孤钻: its record in THEMES."""
from ..base import Theme
from ..month_mission import with_common_tasks
from .archive import ARCHIVE, ENDING_LISTS
from .bank import bank_condition
from .battle_pay import BATTLE_PAY
from .challenge import INVESTIGATIONS
from .course import COURSE
from . import capsule
from .floors import floor_route
from .init_support import INIT_SUPPORT
from .monthly import MONTHLY
from .nodes import NODES
from .relic_unlocks import RELIC_UNLOCKS
from .run import Rlv2Theme1BasicManager
from .scene import SCENES
from .variation import detour_end_zone, floor_hope


ENTRY = Theme(
    id="rogue_1",
    manager=Rlv2Theme1BasicManager,
    scene_choices=SCENES,
    investigations=INVESTIGATIONS,
    monthly=with_common_tasks(MONTHLY),
    battle_pay=BATTLE_PAY,
    nodes=NODES,
    init_support=INIT_SUPPORT,
    course=COURSE,
    archive=ARCHIVE,
    ending_lists=ENDING_LISTS,
    modules=(capsule.ENTRY,),
    node_types={"BATTLE": 1, "ELITE_BATTLE": 2, "BOSS_BATTLE": 4, "SHOP": 8},
    boss_endings={"boss_csphtm": "ro_ending_1"},
    open_grade=3,
    floor_hope=floor_hope,
    end_zone=detour_end_zone,
    direct_recruit_cost_bands=("rogue_1_band_5", "rogue_1_band_6", "rogue_1_band_7", "rogue_1_band_8"),
    talents_from_level=True,
    month_team_talents=False,
    investigation_talents=False,
    floor_route=floor_route,
    relic_unlocks=RELIC_UNLOCKS,
    unlock_points=25,
    scored_items=("ACTIVE_TOOL", "CAPSULE"),
    bank_per_shop=True,
    bank_condition=bank_condition,
    medal_facts={"capsule_gain": "Rlv2GainCapsule"},
)
"""rogue_1 傀影与猩红孤钻."""
