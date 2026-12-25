"""rogue_1 傀影与猩红孤钻: 无主的财富, how many of them a battle places and how many are left at its end."""

# Ingots of one left at the end, by the text of its skill sktok_vultres.
CHEST_GOLD = 1
DROP_SOURCE = "TREASURE"


def chest_places(stage):
    """How many 无主的财富 a battle can have; the levels hold one random group for each chance of the table."""
    return len(stage["vutresProb"])


def kept_chests(theme, placed, events):
    """How many of the placed ones no enemy touched; `events` are those of battle_report.report_events."""
    # The client logs a touch by the buff template vultres_t, for the unit which was touched.
    touched = events.get(f"SIMPLE,{theme['gameConst']['goldChestTrapId']},killed", 0)
    return max(0, placed - touched)


def chest_groups(theme, kept, gold, first_index):
    """One reward group of the client for each one kept."""
    return [
        {
            "index": index, "done": False, "exDrop": True, "exDropSrc": DROP_SOURCE,
            "items": [{"sub": 0, "id": theme["gameConst"]["goldItemId"], "count": gold}],
        }
        for index in range(first_index, first_index + kept)
    ]
