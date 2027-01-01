"""rogue_4 萨卡兹的无终奇语: 原初异途 of 失与得, where 一个方盒 and 一片莲瓣 open a further ending."""
from ..game import RUN_PROGRESS
from ..nodes import node_scene, register_season_content
from ..sacrifice import SacrificeNodes
from .ending_4 import lotus_petal
from .rules import SACRIFICE_COMMIT, THEME


ENTER = "scene_ro4_sacrifice1_enter"
BOX, PETAL_STORY = "choice_ro4_sacrifice1_2", "choice_ro4_sacrifice1_11"


def open_options(run):
    """{option: ending} of the first page; a run takes one of the two once."""
    if run.player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get(SACRIFICE_COMMIT):
        return {}
    options = ((BOX, "angel", run.current_angel_route()), (PETAL_STORY, "lotus", run.current_lotus_route()))
    return {choice: ending for choice, ending, route in options if route and route["phase"] == "offered"}


class SarkazSacrifice(SacrificeNodes):
    """SACRIFICE content of a rogue_4 run."""

    def scene(self, route, scene_id, record):
        if scene_id != ENTER:
            return super().scene(route, scene_id, record)
        event = self.event(route, scene_id)
        return node_scene(route.theme_id, scene_id, [event["pay"], *open_options(route), *event["enter"]])

    def chosen(self, route, record, scene_id, choice_id):
        ending = open_options(route).get(choice_id) if scene_id == ENTER else None
        if ending is None:
            return super().chosen(route, record, scene_id, choice_id)
        if ending == "lotus":
            plan = lotus_petal(
                route.current_lotus_route(), scene_id=scene_id, choice=choice_id, committed=None, gold=0,
            )
            route.save_lotus_route(plan["state"])
        route.player_data.extra_save.save_obj[RUN_PROGRESS][SACRIFICE_COMMIT] = ending
        return None


register_season_content(THEME, "SACRIFICE", SarkazSacrifice())
