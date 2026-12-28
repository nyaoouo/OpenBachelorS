"""rogue_4 萨卡兹的无终奇语: its 行动奖励."""
from ..base import InitSupport
from ..incident_events import ALL, option


INIT_SUPPORT = InitSupport(
    scene="scene_ro4_startbuff_enter",
    options=(
        option("choice_ro4_startbuff_1", (("rogue_4_shield", 3),)),
        option("choice_ro4_startbuff_2", (("rogue_4_population", 2),)),
        option("choice_ro4_startbuff_3", (("rogue_4_gold", 5),)),
        option("choice_ro4_startbuff_4", (("pool_relic", 1),), (("rogue_4_gold", ALL),)),
        option("choice_ro4_startbuff_5", (("pool_relic", 1),), (("rogue_4_population", 1),)),
        option("choice_ro4_startbuff_6", (("rogue_4_relic_legacy_29", 1),)),
        option("choice_ro4_startbuff_7", (("rogue_4_fragment_I_1", 2),)),
    ),
)
