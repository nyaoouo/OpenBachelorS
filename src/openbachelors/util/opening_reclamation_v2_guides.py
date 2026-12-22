GAME_START_GUIDE = "trig_guide_game_start"


def offer_v2_guide(world, quest_id):
    """Queue a tip; the client replays a pending training quest each time the map opens."""
    quest = world.theme["quest"]
    quest["pending"] = [*quest["pending"].copy(), {"id": quest_id, "state": False, "progress": []}]


def complete_v2_guide(world, quest_id):
    quest = world.theme["quest"]
    pending = quest["pending"].copy()
    kept = [row for row in pending if row["id"] != quest_id]
    if len(kept) == len(pending):
        return
    quest["pending"] = kept
    # Completed quests are kept by quest line, as for the story.
    line = world.detail["questData"][quest_id]["questLine"]
    quest["complete"] = list(dict.fromkeys([*quest["complete"].copy(), line]))
