"""rogue_3 探索者的银凇止境: 探索者的一小步, the 命运所指 between 重构 and the last battle of 永恒之尘.

Results from PRTS 事件一览; the odds are ours, as `ending.small_step_weights`.
"""
from random import Random

from ...run_economy import economy
from ..incident_events import DrawnResults, option
from ..map import available_stages, stage_choices
from ..nodes import register_host
from ..route import STORY
from .ending_4 import ETERNITY_RECONSTRUCTION


ENTER = "scene_ro3_ex3_enter"
_WAIT = "choice_ro3_ex3_1"
_COLLAPSE = (("rogue_3_chaos", 2),)


# Row for the engine of 不期而遇, which the content of the 命运所指 plays.
SMALL_STEP = {
    ENTER: {
        "floors": (),
        "scenes": {
            ENTER: (option(_WAIT),),
            "scene_ro3_ex3_1": (option("choice_ro3_ex3_2", (("rogue_3_shield", 5),)),),
            "scene_ro3_ex3_2": (option("choice_ro3_ex3_3", (("rogue_3_upgrade_ticket_all", 2),), _COLLAPSE),),
            "scene_ro3_ex3_3": (option("choice_ro3_ex3_4", (("rogue_3_recruit_ticket_all", 1),), _COLLAPSE),),
            "scene_ro3_ex3_4": (option("choice_ro3_ex3_5", (("pool_relic", 1),)),),
            "scene_ro3_ex3_5": (option("choice_ro3_ex3_6"),),
        },
        "outcomes": {_WAIT: DrawnResults(lambda: economy("ending.small_step_weights"))},
        "battle": {"choice_ro3_ex3_6": "ro3_ev_9"},
    },
}


def lay_last_zone(run, zone, progress, types, boss_stage):
    """永恒之尘 of a run which goes on to its ending: one line of five nodes, its battle one of floor VI (PRTS)."""
    battles, _, _ = stage_choices(run.theme_id)
    battle = Random(f"{run.procedural_seed()}:last-zone").choice(available_stages(battles, 6, "n"))
    line = (
        (types["shop"], {}),
        (STORY, {"realContent": {"scene": ETERNITY_RECONSTRUCTION}}),
        (types["battle"], {"stage": battle}),
        (STORY, {"realContent": {"scene": ENTER}}),
        (types["boss"], {"stage": boss_stage}),
    )
    nodes = zone["nodes"] = {}
    for x, (node_type, content) in enumerate(line):
        index = run.get_node_idx(x, 0)
        following = [{"x": x + 1, "y": 0}] if x + 1 < len(line) else []
        nodes[index] = {"index": index, "pos": {"x": x, "y": 0}, "next": following, "type": node_type, **content}
        if content == {"realContent": {"scene": ENTER}}:
            register_host(progress, zone["index"], index, "STORY")
