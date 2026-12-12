from collections import Counter

from .opening_reclamation_v3 import ReclamationExpeditionError, _current, _preparing, _require_no_pending_dispatch
from .opening_reclamation_v3_base import debit


def eat_food(player, request, theme, summary, config, metadata):
    current = _current(theme)
    _preparing(theme, daily=current["game"]["day"] > 1)
    run = metadata["run"]
    if run.get("expandedRest"):
        _require_no_pending_dispatch(run)
    constants = config["gameConst"]
    if current["nodeId"] in constants["hideCookEntryNodeIds"].copy():
        raise ReclamationExpeditionError("Cooking is not available in this expedition")
    char_id = request.get("charInstId")
    cookbook = request.get("cookbook")
    spice_catalog = config["cookSpiceData"]
    spices = request.get("sub")
    if spices is None:
        spices = []
    troop = current["troop"]
    if type(char_id) is not int or str(char_id) not in troop["chars"]:
        raise ReclamationExpeditionError("Cooking requires a recruited operator")
    recipes = config["cookbookData"]
    if (
        not isinstance(cookbook, str) or cookbook not in recipes
        or cookbook not in theme["inventory"]["cookbook"].copy()
    ):
        raise ReclamationExpeditionError("Cookbook is not unlocked")
    if not isinstance(spices, list) or len(spices) > 2 or any(
        not isinstance(item, str) or item not in spice_catalog for item in spices
    ):
        raise ReclamationExpeditionError("Invalid cooking ingredients")

    meals = troop["food"]
    char_key = str(char_id)
    if char_key in meals and meals[char_key]["id"] == cookbook and sorted(
        meals[char_key]["sub"].copy()
    ) == sorted(spices):
        return {}
    ingredients = Counter(recipes[cookbook]["mainMatList"].copy())
    ingredients.update([constants["essentialFoodMatItemId"], *spices])
    material = current["bag"]["material"].copy()
    for item_id, count in ingredients.items():
        debit(material, item_id, count)
    current["bag"]["material"] = material
    meals[char_key] = {"id": cookbook, "sub": spices}
    if run.get("expandedRest"):
        run["meals"] = run.get("meals", 0) + 1
    return {}
