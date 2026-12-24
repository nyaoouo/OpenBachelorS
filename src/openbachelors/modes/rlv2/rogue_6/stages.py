"""rogue_6 沉沦者的黑流树海: which stage rows a floor may draw."""
import re


def stage_rollable(stage_id, stage, stages):
    if not stage["levelId"]:
        return False
    # Its same-name DLC1 stages carry the island explorer, not an extra ordinary roll.
    if match := re.fullmatch(r"ro\d+_([ne])_(\d+)_\d+", stage_id):
        elite = match.group(1) == "e"
        if stage["isBoss"] or bool(stage["isElite"]) != elite:
            return False
        if elite:
            normal = stage["linkedStageId"]
            return (
                normal == stage_id.replace("_e_", "_n_") and normal in stages
                and bool(stages[normal]["levelId"]) and not stages[normal]["isBoss"]
            )
    return True
