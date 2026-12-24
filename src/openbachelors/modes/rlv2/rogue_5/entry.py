"""rogue_5 岁的界园志异: its record in THEMES."""
from ..base import Theme
from .battle_pay import BATTLE_PAY
from .challenge import INVESTIGATIONS
from . import candle, copper, sky, wrath
from .endings import end_zone
from .monthly import MONTHLY
from .nodes import NODES
from .routes import router
from .run import Rlv2Theme5BasicManager


ENTRY = Theme(
    id="rogue_5",
    manager=Rlv2Theme5BasicManager,
    investigations=INVESTIGATIONS,
    router=router,
    monthly=MONTHLY,
    battle_pay=BATTLE_PAY,
    nodes=NODES,
    modules=(copper.ENTRY, wrath.ENTRY, candle.ENTRY, sky.ENTRY),
    timed_endings=("ro5_ending_1", "ro5_ending_2", "ro5_ending_3", "ro5_ending_4", "ro5_ending_5"),
    later_costs=True,
    hope_rules=((8, ("TIER_5",), 1, None), (15, ("TIER_6",), 1, None)),
    node_medal="Rlv2PassNodeStrict",
    medal_facts={
        "yan_copper_draw": "Rlv2CopperDraw",
        "yan_copper_redraw": "Rlv2CopperDraw",
        "yan_sky_enter": "Rlv2SpecialZoneEnter",
    },
    end_zone=end_zone,
    resume_run=Rlv2Theme5BasicManager.yan_restore_pending,
)
"""rogue_5 岁的界园志异."""
