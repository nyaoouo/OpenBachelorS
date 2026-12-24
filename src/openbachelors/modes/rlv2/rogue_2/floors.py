"""rogue_2 水月与深蓝之树: the scenes and stages of a floor on a run with theme routes."""
from ..route import THEME_ROUTES, has_route_relic
from .ending_4 import BISHOP, mizuki_ascension_state
from .ending_2 import GRACE83, MIZUKI_KNIGHT, mizuki_knight_floor
from .ending_4 import mizuki_ascension_floor
from .scene import WATER_HEART_SCENE, WATER_RESEARCH_SCENE


def floor_route(current, progress, floor, phantom_stage):
    if knight := progress.get(MIZUKI_KNIGHT):
        if plan := mizuki_knight_floor(knight, floor=floor, has_relic=has_route_relic(current, GRACE83)):
            return plan
    if plan := mizuki_ascension_floor(mizuki_ascension_state(current, progress), floor):
        return plan
    stages = scene = None
    extra_floor = False
    if floor == 3 and progress[THEME_ROUTES]:
        scene = WATER_RESEARCH_SCENE
    elif floor == 5:
        stages = ("ro2_b_4",)
        extra_floor = has_route_relic(current, BISHOP)
        if extra_floor and current["module"]["san"]["sanity"] >= 20:
            scene = WATER_HEART_SCENE
    elif floor == 6:
        stages = ("ro2_b_6",)
    return {"stages": stages, "scene": scene, "extra_floor": extra_floor}
