"""act1sandbox 沙中之火: what a battle on a block without a raid brings and leaves behind."""
from ...run_economy import economy
from ..sandbox_1.layout import record_block, record_leaders
from .goods import PREFIX, gain
from .map import reveal
from .parts import Part


COMPLETED = 2


def _created(world):
    world.run.update({"blocks": [], "gathered": {}})


def _battle_finished(world, attempt, output, outcome):
    if attempt["raids"] or attempt["visit"]:
        return
    node_id = attempt["node"]
    stage = world.main["stage"]["node"][node_id]
    # The leader of a 无主地 keeps the health it was left with.
    record_leaders(stage, output, settled=outcome["won"] or outcome["retreat"])
    if not (outcome["won"] or outcome["retreat"]):
        return
    drops = {key: count for key, count in (output.get("entityDroppedThisLevel") or {}).items() if key.startswith(PREFIX)}
    outcome["rewards"].extend(gain(world, drops, gathered=True))
    record_block(stage, output)
    if output.get("exploredMap"):
        stage["view"] = output["exploredMap"]
    stage["state"] = COMPLETED if outcome["won"] else max(1, stage["state"])
    if node_id not in world.run["blocks"]:
        world.run["blocks"].append(node_id)
    reveal(world, node_id)


def _score(world):
    nodes = world.main["map"]["node"]
    steps, prices, seasoning = economy("score.blocks"), economy("score.resources"), economy("score.seasoning")
    config = world.detail["foodMatData"]
    gathered = 0
    for item, count in world.run["gathered"].items():
        spice = item in config and config[item]["type"] == "SUB"
        gathered += count * (seasoning if spice else prices.get(item.removeprefix(PREFIX), 0))
    blocks = sum(steps[min(nodes[key]["relate"]["depth"], len(steps)) - 1] for key in world.run["blocks"])
    return {"blocks": blocks, "gathered": gathered}


ENTRY = Part(id="exploration", created=_created, battle_finished=_battle_finished, score=_score)
