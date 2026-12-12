import random
import re

from ..const.filepath import RLV2_DATA
from .const_json_loader import const_json_loader
from .opening_roguelike import opening_roguelike_boss_ending, opening_roguelike_theme
from .opening_roguelike_blackflow import BLACKFLOW_DEFAULT_STAGE
from .opening_roguelike_scene import (
    DOLL_SCENE,
    INCIDENT,
    PHANTOM_DEFAULT_STAGE,
    PHANTOM_DOLL_STAGE,
)


GRID_EMPTY = 268435456
EXTRA_SCENE_ROW = 3


def stage_choices(theme, *, blackflow_v2=False):
    floors = const_json_loader[RLV2_DATA]["stage_floor"]
    battles, middle, endings = {}, [], {}
    stages = opening_roguelike_theme(theme)["stages"]
    for stage_id, stage in stages:
        if blackflow_v2 and not stage["levelId"]:
            continue
        if re.fullmatch(r"ro\d+_b_\d+", stage_id) and stage["isBoss"]:
            ending = opening_roguelike_boss_ending(theme, stage_id, None)
            if ending is not None:
                endings[stage_id] = floors[stage_id] if stage_id in floors else 5
            elif stage_id not in floors or floors[stage_id] == 3:
                middle.append(stage_id)
        # Blackflow's same-name DLC1 stages carry the island explorer, not an extra ordinary roll.
        if match := re.fullmatch(r"ro\d+_([ne])_(\d+)_\d+", stage_id):
            kind, floor = match.groups()
            if blackflow_v2 and (stage["isBoss"] or bool(stage["isElite"]) != (kind == "e")):
                continue
            if blackflow_v2 and kind == "e":
                normal = stage["linkedStageId"]
                if (
                    normal != stage_id.replace("_e_", "_n_") or normal not in stages
                    or not stages[normal]["levelId"] or stages[normal]["isBoss"]
                ):
                    continue
            battles.setdefault((int(floor), kind), []).append(stage_id)
    return battles, middle, endings


def available_stages(battles, floor, kind):
    return next(battles[level, kind] for level in range(floor, 0, -1) if (level, kind) in battles)


def _blackflow_paths(add, rng, floor, battles, middle):
    # The central shop, passage and exits are anchors for vehicles, hunts and the ending scenes.
    entry = add(0, 0, "shop")
    lane = rng.choice((1, 2))
    regular = rng.sample(battles[floor, "n"], 2)
    near = add(1, 0, "battle", stage=regular[0])
    far = add(1, lane, "battle", stage=regular[1])
    shop = add(2, 0, "shop")
    elite = add(2, lane, "elite", stage=rng.choice(battles[floor, "e"]))
    passage = add(3, 0, "empty")
    entry["next"] = [near["pos"], far["pos"]]
    near["next"] = [shop["pos"]]
    far["next"] = [elite["pos"]]
    if rng.getrandbits(1):
        near["next"].append(elite["pos"])
    if rng.getrandbits(1):
        far["next"].append(shop["pos"])
    shop["next"] = [passage["pos"]]
    elite["next"] = [passage["pos"]]
    if floor == 3:
        end = add(4, 0, "boss", stage=rng.choice(middle))
        end["next"] = [add(5, 0, "shop", end=True)["pos"]]
    elif floor == 5:
        end = add(4, 0, "boss", stage=BLACKFLOW_DEFAULT_STAGE)
    else:
        end = add(4, 0, "shop", end=True)
    passage["next"] = [end["pos"]]
    if floor >= 2:
        # Optional detour fits the budget even after a hunt or a scout visit.
        choices = [stage for stage in battles[floor, "n"] if stage not in regular]
        detour = add(3, lane, "battle", stage=rng.choice(choices))
        rng.choice((shop, elite))["next"].append(detour["pos"])
        detour["next"] = [end["pos"]]


def build_opening_floor(
    theme, index, floor, seed, node_index, types, *, finale=None, doll_scene=False, route=None,
    blackflow_v2=False,
):
    blackflow_v2 = blackflow_v2 and theme == "rogue_6"
    battles, middle, endings = stage_choices(theme, blackflow_v2=blackflow_v2)
    rng = random.Random(f"{seed}:{floor}")
    nodes = {}
    node_types = {**types, "empty": GRID_EMPTY, "incident": INCIDENT}

    def add(x, y, kind, *, stage=None, end=False):
        key = node_index(x, y)
        entry = {"index": key, "pos": {"x": x, "y": y}, "next": [], "type": node_types[kind]}
        if stage is not None:
            entry["stage"] = stage
        if end:
            entry["zone_end"] = True
        nodes[key] = entry
        return entry

    if blackflow_v2 and 1 <= floor <= 5:
        _blackflow_paths(add, rng, floor, battles, middle)
        return {"id": f"zone_{floor}", "index": index, "nodes": nodes, "variation": []}

    entry = add(0, 0, "shop")
    second_lane = rng.choice((1, 2))
    regular = available_stages(battles, floor, "n")
    elite = available_stages(battles, floor, "e")
    first = [add(1, y, "battle", stage=stage) for y, stage in zip(
        (0, second_lane), rng.sample(regular, 2),
    )]
    second = [add(2, 0, "shop"), add(2, second_lane, "elite", stage=rng.choice(elite))]
    if rng.getrandbits(1):
        second.reverse()

    end_column = 4 if theme == "rogue_6" else 3
    last = []
    if floor == 3 and middle:
        boss = add(end_column, 0, "boss", stage=rng.choice(middle))
        boss["next"] = [add(end_column + 1, 0, "shop", end=True)["pos"]]
        last.append(boss)
    else:
        route_stages = route["stages"] if route is not None else None
        final_stages = (
            route_stages if route_stages is not None
            else [stage for stage, target in endings.items() if target == floor]
        )
        if route is None and finale is not None:
            final_stages = [
                stage for stage in final_stages
                if stage == finale or stage not in (PHANTOM_DEFAULT_STAGE, PHANTOM_DOLL_STAGE)
            ]
        last.extend(add(end_column, y, "boss", stage=stage) for y, stage in enumerate(final_stages))
        if route is not None and route["extra_floor"]:
            for boss in last:
                exit_node = add(end_column + 1, boss["pos"]["y"], "shop", end=True)
                boss["next"] = [exit_node["pos"]]
        elif route_stages is None and floor < max(endings.values()):
            last.append(add(end_column, len(last), "shop", end=True))
        if route is None and doll_scene and floor == 4:
            incident = add(end_column, len(last), "incident")
            incident["realContent"] = {"scene": DOLL_SCENE}
            exit_node = add(end_column + 1, incident["pos"]["y"], "shop", end=True)
            incident["next"] = [exit_node["pos"]]
            last.append(incident)

    scenes = (route["scene"],) if route is not None else ()
    for scene in filter(None, scenes):
        incident = add(end_column, len(last), "incident")
        incident["realContent"] = {"scene": scene}
        position = incident["pos"]
        target = last[0]
        if "stage" in target:
            following = add(end_column + 1, position["y"], "boss", stage=target["stage"])
            if target["next"]:
                exit_node = add(end_column + 2, position["y"], "shop", end=True)
                following["next"] = [exit_node["pos"]]
        else:
            following = add(end_column + 1, position["y"], "shop", end=True)
        incident["next"] = [following["pos"]]
        last.append(incident)

    side = None
    if route is not None and route.get("extra_scene"):
        side = add(end_column - 1, EXTRA_SCENE_ROW, "incident")
        side["realContent"] = {"scene": route["extra_scene"]}
        side["next"] = [last[0]["pos"], last[-1]["pos"]]

    if theme == "rogue_6":
        passage = add(3, 0, "empty")
        passage["next"] = [node["pos"] for node in last]
        last = [passage]

    entry["next"] = [node["pos"] for node in first]
    for source, target in zip(first, second):
        source["next"] = [target["pos"]] if side is None else [target["pos"], side["pos"]]
        target["next"] = [node["pos"] for node in last]
    return {"id": f"zone_{floor}", "index": index, "nodes": nodes, "variation": []}


def opening_grid_floor(node_ids):
    return {"nodes": {node_id: {"content": {}, "state": 0, "show": True} for node_id in node_ids}}
