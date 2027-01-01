"""rogue_3 探索者的银凇止境: 变化, the event into which a 不期而遇 turns for a squad with the 视界邀约.

https://prts.wiki/w/探索者的银凇止境#变化
"""
from random import Random

from ...run_economy import economy
from ..game import RUN_PROGRESS
from ..nodes import NODE_HOSTS, host_kind
from .ending_4 import ETERNITY_CHANGE, ETERNITY_FLUID, ETERNITY_SPECIAL_STAGE, eternity_after_battle, eternity_meets


# Run progress: by zone and node id, the event which a surveyed 不期而遇 held before it became 变化, "" for one which stays.
JUDGED = "samiChangeJudged"


def invitation_stocked(run):
    """The draw of this shop for the 视界邀约; a shelf which already holds it sells it without one."""
    rng = Random(f"{run.procedural_seed()}:invitation:{run.node_record_key()}")
    return rng.random() < economy("ending.invitation_chance")


def _route(run):
    endings = run.current_endings()
    return endings.get("eternity") if endings is not None else None


def _held(current):
    return {item["id"] for _, item in current["inventory"]["relic"]}


def _open(run, current):
    route, zone = _route(run), current["player"]["cursor"]["zone"]
    return route is not None and eternity_meets(
        route, floor=run.logical_floor(zone), zone_id=current["map"]["zones"][str(zone)]["id"],
        relic_ids=_held(current),
    )


def _turns(run, node_id, sight):
    rng = Random(f"{run.procedural_seed()}:change:{run.node_record_key(node_id)}")
    return rng.random() < economy("ending.change_chance")[sight]


def survey_changes(run, current, surveyed):
    """Decide the surveyed nodes before the squad sees their event; 变化 which cannot be met any more goes back."""
    zone = str(current["player"]["cursor"]["zone"])
    nodes, progress = current["map"]["zones"][zone]["nodes"], run.player_data.extra_save.save_obj[RUN_PROGRESS]
    judged = progress[JUDGED][zone] if JUDGED in progress and zone in progress[JUDGED] else {}
    if not _open(run, current):
        for node_id, scene in judged.copy().items():
            _give_back(nodes[node_id], scene)
            del judged[node_id]
        return
    for node_id in surveyed:
        if node_id in judged or host_kind(progress, zone, node_id) != "INCIDENT":
            continue
        content, scene = nodes[node_id]["realContent"], ""
        if _turns(run, node_id, "surveyed"):
            scene, content["scene"] = content["scene"], ETERNITY_CHANGE
        progress.setdefault(JUDGED, {}).setdefault(zone, {})[node_id] = scene


def _give_back(node, scene):
    # A 密文板 may have made another node of it since.
    content = node["realContent"] if "realContent" in node else {}
    if scene and "scene" in content and content["scene"] == ETERNITY_CHANGE:
        content["scene"] = scene


def enter_change(run, current):
    """The squad enters a node for the first time: take the 变化 it was seen to hold, or draw for one not surveyed."""
    node, zone = run.get_current_node(), str(current["player"]["cursor"]["zone"])
    progress = run.player_data.extra_save.save_obj[RUN_PROGRESS]
    judged = progress[JUDGED][zone] if JUDGED in progress and zone in progress[JUDGED] else {}
    scene = judged.pop(node["index"], None)
    if run.hosted_kind(node) != "INCIDENT":
        return
    if not _open(run, current):
        _give_back(node, scene)
        return
    if scene is None and _turns(run, node["index"], "unseen"):
        node["realContent"]["scene"] = ETERNITY_CHANGE
    if node["realContent"]["scene"] == ETERNITY_CHANGE:
        # From here on it is the event of the ending and no hosted one.
        del progress[NODE_HOSTS][zone][node["index"]]


def battle_outcome(run, current, stage_id, won):
    """What a report of the battle of 变化 does to the ending, None when the run waits for no such battle."""
    node = run.get_current_node()
    fact = {
        "floor": run.logical_floor(current["player"]["cursor"]["zone"]), "nodeId": node["index"], "stageId": stage_id,
    }
    return eternity_after_battle(
        _route(run), floor=fact["floor"], node_id=fact["nodeId"], stage_id=stage_id,
        accepted_battle={**fact, "won": won}, relic_ids=_held(current),
    )


def waits_for_battle(run, stage_id):
    return stage_id == ETERNITY_SPECIAL_STAGE and bool(_route(run))


def battle_gift(run, stage_id):
    """The reward group of a won battle of 变化."""
    won = waits_for_battle(run, stage_id) and _route(run)["phase"] == "reward_pending"
    return ((ETERNITY_FLUID,),) if won else ()
