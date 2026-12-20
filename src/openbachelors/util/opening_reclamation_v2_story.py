STORY_KEY = "opening_reclamation_v2_story"
STORY_ORIGIN_KEY = "opening_reclamation_v2_story_origin"
COOK_LINE_STAMP = "cookLine"

_INTRO_NODE = "n918E"
_INTRO_STAGE = "sandbox_1_33"
_INTRO_NPC = "npc_tzumama_main1_1"


def intro_npc(origin, *, day, step):
    if origin in ("ready", "started") and day == 1 and step == "intro":
        return _INTRO_NODE, _INTRO_NPC, "BEFORE"
    return None


def finish_intro(origin, step, battle, *, day):
    npc = intro_npc(origin, day=day, step=step)
    if npc is None or not battle or battle.get("stageId") != _INTRO_STAGE:
        return None
    if (battle.get("nodeId"), battle.get("npcId"), battle.get("phase")) != npc:
        return None
    if battle.get("won") is True or battle.get("retreat") is True:
        return {"step": "act1_liaison", "craft": ("sandbox_1_craft_1",)}
    return None


def story_raid_remaining(before, rows, *, won):
    if won is not True or not before or not isinstance(rows, list) or len(rows) != len(before):
        return before, False

    if all(type(count) is int for count in rows):
        rows = [{"enemyIndex": index, "count": count} for index, count in enumerate(rows)]
    counts = {}
    for row in rows:
        if not isinstance(row, dict):
            return before, False
        index, count = row.get("enemyIndex"), row.get("count")
        if (
            type(index) is not int or not 0 <= index < len(before) or index in counts
            or type(count) is not int or count < 0
        ):
            return before, False
        counts[index] = count

    remaining = tuple(counts[index] for index in range(len(before)))
    if any(count > previous for count, previous in zip(remaining, before)):
        raise ValueError("Reported story raid count exceeds current remaining enemies")
    return remaining, not any(remaining)
