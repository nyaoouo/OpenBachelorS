"""rogue_1 傀影与猩红孤钻: the scenes and stages of a floor on a run with theme routes."""
from ..route import THEME_ROUTES, has_route_relic
from .endings import PHANTOM_SILENCE, silence_floor
from .scene import DOLL_FLOOR, DOLL_SCENE, PHANTOM_FINALE, PHANTOM_FOLLOWERS_SCENE, PHANTOM_INVITATION_SCENE, STAND_IN


def floor_route(current, progress, floor, phantom_stage):
    unlocked = progress[THEME_ROUTES]
    stages = scene = extra_scene = None
    extra_floor = False
    if floor == 3 and unlocked:
        scene = PHANTOM_INVITATION_SCENE
    elif floor == progress.get(DOLL_FLOOR, 4) and progress.get(PHANTOM_FINALE):
        scene = DOLL_SCENE
    elif floor == 5:
        stages = (phantom_stage,)
        extra_floor = has_route_relic(current, STAND_IN)
        if extra_floor:
            scene = PHANTOM_FOLLOWERS_SCENE
    elif floor == 6:
        stages = ("ro1_b_8",)
    if progress.get(PHANTOM_SILENCE):
        relic_ids = (item["id"] for _, item in current["inventory"]["relic"])
        if silence := silence_floor(floor, relic_ids):
            stages = silence["stages"] or stages
            extra_floor = extra_floor or silence["extra_floor"]
            if scene is None:
                scene = silence["scene"]
            else:
                extra_scene = silence["scene"]
    route = {"stages": stages, "scene": scene, "extra_floor": extra_floor}
    if extra_scene is not None:
        route["extra_scene"] = extra_scene
    return route
