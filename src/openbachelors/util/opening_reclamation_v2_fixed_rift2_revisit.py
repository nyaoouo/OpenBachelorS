_REQUIRED_FIXED_RIFTS = frozenset(f"fixed_dungeon_{number}" for number in range(1, 6))


# order_rift_fixed has separate pages for booking and replacement. The tutorial has no revisit.
_PAGES = {
    1: {"1.1": 2, "1.2": 4, "1.3": 0},
    2: {"2.1": "fixed_dungeon_2", "2.2": "fixed_dungeon_3", "2.3": 3, "2.4": 0},
    3: {"3.1": "fixed_dungeon_4", "3.2": "fixed_dungeon_5", "3.3": 0},
    4: {"4.1": "fixed_dungeon_2", "4.2": "fixed_dungeon_3", "4.3": 5, "4.4": 0},
    5: {"5.1": "fixed_dungeon_4", "5.2": "fixed_dungeon_5", "5.3": 0},
}


def fixed_revisit_choice(completed, visit, choice, reservation_id):
    if visit.get("revisitClosed") or not _REQUIRED_FIXED_RIFTS.issubset(completed):
        return
    page = visit.get("revisitPage", 2 if visit.get("revisitMenuOpen") else 1)
    action = _PAGES[page].get(choice) if isinstance(choice, str) else None
    if action == 0:
        return action
    if page == 1:
        if (action == 4) != (reservation_id is not None):
            return
    elif visit.get("replaceId") != reservation_id:
        return
    return action
