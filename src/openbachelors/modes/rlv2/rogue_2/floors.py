"""rogue_2 水月与深蓝之树: the scenes and stages of a floor on a run with theme routes."""
from ..route import THEME_ROUTES, has_route_relic
from .ending_2 import GRACE83, MIZUKI_KNIGHT, mizuki_knight_floor
from .ending_4 import BISHOP, mizuki_ascension_floor, mizuki_ascension_state
from .scene import WATER_HEART_SCENE, WATER_RESEARCH_SCENE


def floor_route(current, progress, floor, phantom_stage):
    knight = progress.get(MIZUKI_KNIGHT)
    escort = mizuki_knight_floor(knight, floor=floor, has_relic=has_route_relic(current, GRACE83)) if knight else None
    ascension = mizuki_ascension_floor(mizuki_ascension_state(current, progress), floor)
    if floor == 3:
        # LOCAL: 狂徒妄念 and 开端 stand side by side when both are open.
        scenes = [escort["scene"]] if escort else []
        if progress[THEME_ROUTES] or ascension:
            scenes.append(WATER_RESEARCH_SCENE)
        first, second = (*scenes, None, None)[:2]
        return {"stages": None, "scene": first, "extra_scene": second, "extra_floor": False}
    if floor == 5:
        # LOCAL: the escorted knight keeps his boss when ending 3 or 4 goes on from floor V.
        stages = escort["stages"] if escort else ("ro2_b_4",)
        if ascension:
            return {**ascension, "stages": stages}
        extra_floor = has_route_relic(current, BISHOP)
        lit = extra_floor and current["module"]["san"]["sanity"] >= 20
        return {"stages": stages, "scene": WATER_HEART_SCENE if lit else None, "extra_floor": extra_floor}
    if ascension:
        return ascension
    return {"stages": ("ro2_b_6",) if floor == 6 else None, "scene": None, "extra_floor": False}
