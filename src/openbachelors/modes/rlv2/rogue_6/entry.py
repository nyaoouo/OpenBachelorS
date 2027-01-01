"""rogue_6 沉沦者的黑流树海: its record in THEMES."""
from ..base import Theme
from .archive import ARCHIVE, ENDING_LISTS
from .battle_pay import BATTLE_PAY
from .catalog import run_catalog
from .course import COURSE
from .squad_unlock import record_silver_seal
from . import grid_zone, scrap, weather
from .endings import end_zone, ending_paid
from .hunt import repair_hunt
from .init_support import INIT_SUPPORT
from .memory import memory_floors
from .monthly import MONTHLY
from .relic_pool import relic_pool
from .relic_unlocks import RELIC_UNLOCKS
from .residents import ROAMING_STAGES, STRONGHOLD_STAGES
from .routes import router
from .rules import BLACKFLOW_PORTAL
from .run import Rlv2Theme6BasicManager
from .score import score_counts
from .seeds import keep_failed_gift
from .shop import bank_closed
from .stages import stage_rollable


ENTRY = Theme(
    id="rogue_6",
    manager=Rlv2Theme6BasicManager,
    run_catalog=run_catalog,
    router=router,
    monthly=MONTHLY,
    battle_pay=BATTLE_PAY,
    init_support=INIT_SUPPORT,
    course=COURSE,
    archive=ARCHIVE,
    ending_lists=ENDING_LISTS,
    modules=(grid_zone.ENTRY, weather.ENTRY, scrap.ENTRY),
    boss_endings={"boss_cadejo": "ro6_ending_1"},
    first_floor_score=40,
    start_relics_scored=False,
    timed_endings=("ro6_ending_1", "ro6_ending_2", "ro6_ending_3", "ro6_ending_4"),
    later_costs=True,
    random_set_ticket="vip",
    relic_pool=relic_pool,
    relic_unlocks=RELIC_UNLOCKS,
    hope_rules=((13, ("TIER_5",), 1, "non_initial"), (15, ("TIER_6",), 1, "non_initial")),
    bank_per_shop=True,
    bank_closed=bank_closed,
    counts_nodes_on_entry=True,
    node_medal="Rlv2PassNodeStrict",
    medal_facts={"scrap_move": "Rlv2MoveByScrap", "weather_clear": "Rlv2KillWeather", "employ_hire": "Rlv2Recruit"},
    end_zone=end_zone,
    side_floors_passed=lambda progress: progress.get(BLACKFLOW_PORTAL, {}).get("passed", 0) + memory_floors(progress),
    resident_stages={"ROAMING": ROAMING_STAGES, "STRONGHOLD": STRONGHOLD_STAGES},
    parts_gained=scrap.parts_gained,
    ending_paid=ending_paid,
    run_settled=keep_failed_gift,
    score_counts=score_counts,
    stage_rollable=stage_rollable,
    band_conditions_met=record_silver_seal,
    refreshed=repair_hunt,
)
"""rogue_6 沉沦者的黑流树海."""
