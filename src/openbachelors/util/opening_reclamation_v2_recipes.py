import re


_FOUNDRY_GROUP = "sandbox_1_building_2"
# Prey of the hunt rift and the recipe that its capture unlocks.
_PREY_RECIPES = {
    f"sandbox_1_tactical_{recipe}": f"sandbox_1_animal_{animal}"
    for recipe, animal in ((44, 24), (45, 34), (46, 21), (47, 31), (48, 22), (49, 32))
}


def _is_unlocked(theme, detail, recipe):
    item, rule, build = recipe["itemId"], recipe["buildingUnlockDesc"], theme["build"]
    if match := re.fullmatch(r"驻扎地升至(\d+)级解锁", rule):
        return theme["base"]["baseLv"] >= int(match[1])
    if rule == "获取<环廊源石虫庆典>所有冠军奖章后解锁":
        racers = theme["racing"]["bag"]["racer"].copy().values()
        return {medal for racer in racers for medal in racer["medal"]} >= {
            medal for medal, _ in detail["racingData"]["racerMedalInfo"]
        }
    if rule == "物品获得解锁":
        return item in build["building"]
    if item in _PREY_RECIPES:
        return _PREY_RECIPES[item] in build["animal"]
    return rule == "初始解锁"


def available_alchemy(theme, detail):
    """Recipes of the foundries that stand in the base."""
    main = theme["main"]
    stages = main["stage"]["node"]
    home = detail["mapData"][main["game"]["mapId"]]["centerNodeId"]
    if home not in stages:
        return []
    foundries = detail["craftGroupData"][_FOUNDRY_GROUP]["items"].copy()
    level = max((
        foundries.index(row["key"]) + 1 for _, row in stages[home]["building"]
        if row["hpRatio"] > 0 and row["key"] in foundries
    ), default=0)
    return [key for key, recipe in detail["alchemyRecipeData"] if recipe["recipeLevel"] <= level]


def refresh_v2_recipes(theme, detail):
    """The client opens only recipes that are listed in the two books."""
    book = theme["build"]["book"]
    for item, recipe in detail["craftItemData"]:
        if item not in book and _is_unlocked(theme, detail, recipe):
            book[item] = 0
    alchemy = available_alchemy(theme, detail)
    if theme["bank"]["book"].copy() != alchemy:
        theme["bank"]["book"] = alchemy
