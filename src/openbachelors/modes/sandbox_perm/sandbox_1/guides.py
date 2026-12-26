from ...run_economy import economy_values
from .rift import fixed_rifts_complete, hunt_rift_open


GAME_START_GUIDE = "trig_guide_game_start"
_NO_ENERGY = "trig_guide_no_energy"
_STORY_PREFIX = "Obt/Guide/SANDBOX_PERM/sandbox_1/"
_HOME, _TOWN = "nB32E", "n0446"


def offer_v2_guide(world, quest_id):
    """Queue a tip; the client replays a pending training quest each time the map opens."""
    quest = world.theme["quest"]
    quest["pending"] = [*quest["pending"].copy(), {"id": quest_id, "state": False, "progress": []}]


def complete_v2_guide(world, quest_id):
    quest = world.theme["quest"]
    pending = quest["pending"].copy()
    kept = [row for row in pending if row["id"] != quest_id]
    if len(kept) == len(pending):
        return False
    quest["pending"] = kept
    # Completed quests are kept by quest line, as for the story.
    line = world.detail["questData"][quest_id]["questLine"]
    quest["complete"] = list(dict.fromkeys([*quest["complete"].copy(), line]))
    return True


def _living_raids(main):
    raids = main["enemy"]["enemyRush"].copy().values()
    return {raid["groupKey"]: raid["path"] for raid in raids if any(row[0] for row in raid["enemy"])}


def _drinks_run_out(world):
    """Tell whether the home camp is under attack without drinks or food to make them for a squad."""
    if not any(path == [_HOME] for path in _living_raids(world.theme["main"]).values()):
        return False
    basic, energy, cook = world.detail["basicConst"], world.detail["drinkMatData"], world.theme["cook"]
    stock = [*world.theme["bag"]["material"].copy().items(), *((row["id"], row["count"]) for row in cook["food"].copy().values())]
    makeable = sum(energy[item]["count"] * count for item, count in stock if item in energy)
    if world.theme["status"]["mode"] != 0:
        makeable *= 2
    return cook["drink"] + (cook["extraDrink"] + makeable) // basic["drinkCostOnce"] < basic["normalSquadDrinkCost"]


def _town_is_held(world):
    from .missions import _town_day

    return world.theme["main"]["map"]["node"][_TOWN]["state"] >= 2 and _town_day(world.extra, _TOWN) is None


def _owns_rare_food(world):
    foods = world.detail["foodData"]
    return any(
        row["count"] > 0 and foods[row["id"]]["duration"] < 0 and not foods[row["id"]]["recipes"]
        for row in world.theme["cook"]["food"].copy().values()
    )


# When every tip is due; the texts of the tips name these moments.
_TIPS = {
    _NO_ENERGY: _drinks_run_out,
    "trig_guide_cat_rush_enemy": lambda world: "event_3" in _living_raids(world.theme["main"]),
    "trig_guide_crab_rush_enemy": lambda world: "crazy_crabs" in _living_raids(world.theme["main"]),
    "trig_guide_thief_rush_enemy": lambda world: "thief_group1" in _living_raids(world.theme["main"]),
    "trig_guide_guide_rush_enemy": lambda world: "normal_guide3" in _living_raids(world.theme["main"]),
    "trig_guide_challenge_rush_enemy": lambda world: "wilder_group" in _living_raids(world.theme["main"]),
    "trig_guide_got_craft_16": lambda world: "sandbox_1_craft_16" in world.theme["bag"]["craft"].copy(),
    "trig_guide_zone_unlock": lambda world: (
        world.theme["main"]["map"]["zone"]["z_1_3"]["state"] and "sandbox_1_craft_16" not in world.theme["bag"]["craft"].copy()
    ),
    "trig_guide_mine": _town_is_held,
    "trig_guide_save": lambda world: world._game()["day"] % world.game_const["daysBetweenAssessment"] == 0,
    "trig_guide_season": lambda world: world.theme["main"]["map"]["season"]["type"] in (1, 2),
    "trig_hunt_dungeon_line2b_1": lambda world: hunt_rift_open(world.theme, world.game_const),
    "trig_guide_fixed_rift_all_complete": lambda world: fixed_rifts_complete(world.theme),
    "trig_hunt_dungeon_superfood_1": _owns_rare_food,
}

# Tips that the client looks for on a page of its own; it shows them there and nowhere else, so they wait
# beside the tips of the map. The food page is also open in rifts.
_PAGE_TIPS = {
    # The support part of the settlement page.
    "trig_guide_supply": lambda world: world.theme["supply"]["unlock"],
    # The page where an operator eats; the tip points at the first food in stock.
    "trig_guide_food": lambda world: any(row["count"] > 0 for row in world.theme["cook"]["food"].copy().values()),
}


def _is_done(world, tip):
    if world.detail["questData"][tip]["questLine"] in world.theme["quest"]["complete"].copy():
        return True
    # The drinks are given once per run, every other tip is read once.
    flags, story = world.player_data["status"]["flags"], f"{_STORY_PREFIX}{tip}"
    return tip != _NO_ENERGY and story in flags and bool(flags[story])


def _drop_tips(world, tips, due):
    """Take back the tips that are over; a restored day can bring back one that has been read since."""
    quest = world.theme["quest"]
    pending = quest["pending"].copy()
    kept = [row for row in pending if row["id"] not in tips or not _is_done(world, row["id"]) and due(row["id"])]
    if len(kept) != len(pending):
        quest["pending"] = kept
    return [row["id"] for row in kept]


def offer_page_tips(world):
    waiting = _drop_tips(world, _PAGE_TIPS, lambda tip: True)
    for tip, due in _PAGE_TIPS.items():
        if tip not in waiting and not _is_done(world, tip) and due(world):
            offer_v2_guide(world, tip)


def refresh_v2_tips(world):
    """Offer one tip that is due; a tip whose moment has passed could not find its target on the map."""
    offer_page_tips(world)
    away = bool(world._require_main_world())
    waiting = _drop_tips(world, _TIPS, lambda tip: not away and _TIPS[tip](world))
    if away or any(tip.startswith("trig_") and tip not in _PAGE_TIPS for tip in waiting):
        return
    for tip, due in _TIPS.items():
        if not _is_done(world, tip) and due(world):
            offer_v2_guide(world, tip)
            return


def finish_reclamation_tip(player_data, story_id):
    """Close a tip that the player has read; the one about missing drinks brings some."""
    from .manager import OpeningReclamationV2

    tip = story_id.removeprefix(_STORY_PREFIX)
    if tip == story_id or tip not in _TIPS and tip not in _PAGE_TIPS:
        return
    world = OpeningReclamationV2(player_data, 0)
    if world._game() is not None and complete_v2_guide(world, tip) and tip == _NO_ENERGY:
        world.theme["cook"]["drink"] += economy_values("sandbox_perm", "sandbox_1")["guide.drinks"]
