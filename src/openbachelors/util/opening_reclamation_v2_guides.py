from .opening_reclamation_v2_rift import fixed_rifts_complete, hunt_rift_open


GAME_START_GUIDE = "trig_guide_game_start"
_NO_ENERGY = "trig_guide_no_energy"
_EMERGENCY_DRINKS = 4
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
    from .opening_reclamation_v2_missions import _town_day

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


def refresh_v2_tips(world):
    """Offer one tip that is due; a tip whose moment has passed could not find its target on the map."""
    quest = world.theme["quest"]
    pending = quest["pending"].copy()
    away = bool(world._require_main_world())
    kept = [row for row in pending if row["id"] not in _TIPS or not away and _TIPS[row["id"]](world)]
    if len(kept) != len(pending):
        quest["pending"] = kept
    if away or any(row["id"].startswith("trig_") for row in kept):
        return
    flags = world.player_data["status"]["flags"]
    complete = quest["complete"].copy()
    for tip, due in _TIPS.items():
        # The drinks are given once per run, every other tip is read once.
        seen = f"{_STORY_PREFIX}{tip}" in flags and flags[f"{_STORY_PREFIX}{tip}"] and tip != _NO_ENERGY
        if not seen and world.detail["questData"][tip]["questLine"] not in complete and due(world):
            offer_v2_guide(world, tip)
            return


def finish_reclamation_tip(player_data, story_id):
    """Close a tip that the player has read; the one about missing drinks brings four bottles."""
    from .opening_reclamation_v2 import OpeningReclamationV2

    tip = story_id.removeprefix(_STORY_PREFIX)
    if tip == story_id or tip not in _TIPS:
        return
    world = OpeningReclamationV2(player_data, 0)
    if world._game() is not None and complete_v2_guide(world, tip) and tip == _NO_ENERGY:
        world.theme["cook"]["drink"] += _EMERGENCY_DRINKS
