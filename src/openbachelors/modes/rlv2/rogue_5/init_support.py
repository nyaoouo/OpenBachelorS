"""rogue_5 岁的界园志异: its 行动奖励."""
from ..base import InitSupport
from ..incident_events import option


INIT_SUPPORT = InitSupport(
    scene="scene_ro5_startbuff_enter",
    options=(
        option("choice_ro5_startbuff_1", (("rogue_5_shield", 4),)),
        option("choice_ro5_startbuff_2", (("rogue_5_gold", 8),)),
        option("choice_ro5_startbuff_3", (("rogue_5_divinationkit", 2),)),
        option("choice_ro5_startbuff_4", (("pool_relic", 1),), (("rogue_5_population", 1),)),
        option("choice_ro5_startbuff_5", (("rogue_5_relic_legacy_12", 1),)),
        option("choice_ro5_startbuff_6", (("pool_relic", 1),), (("rogue_5_gold", 8),)),
    ),
)
