from collections import Counter, defaultdict

from ..const.filepath import BUILDING_DATA, MEDAL_TABLE
from ..util.const_json_loader import const_json_loader
from .award import award_opening_medal, has_earned_medal, medal_in_window, set_opening_medal_progress


BUILDING_MEDAL_PROGRESS = "opening_building_medal_progress"
FURNITURE = "BuildingGotFurnitureThemeCount"
MANUFACTURE = "BuildingManufactureProductTimes"
WORKSHOP = "BuildingWorkshopSynthesisGroupByID"
RECYCLE = "BuildingRecycleProductCount"
MEDAL_TEMPLATES = frozenset({FURNITURE, MANUFACTURE, WORKSHOP, RECYCLE})


def opening_furniture_stock_increases(player_data):
    if not player_data.is_opening:
        return {}
    modified = player_data.sav_pending_delta_json.modified_dict.get("building", {}).get("furniture", {})
    if not modified:
        return {}
    saved = player_data.json_with_delta["building"]["furniture"]
    return {
        item_id: row["count"] for item_id, row in modified.items()
        if "count" in row and row["count"] > (saved[item_id]["count"] if item_id in saved else 0)
    }


def _owned_furniture_themes(player_data, custom, previous_counts=None):
    owned = player_data["building"]["furniture"]
    definitions = custom["furnitures"]
    previous_counts = previous_counts or {}
    return {
        theme_id for theme_id, theme in custom["themes"]
        if theme["furnitures"] and all(
            item_id in definitions and item_id in owned
            and 0 < definitions[item_id]["quantity"] <= previous_counts.get(item_id, owned[item_id]["count"])
            for _, item_id in theme["furnitures"]
        )
    }


def _record_furniture_themes(player_data, completed):
    extra = player_data.extra_save.save_obj
    progress = extra.get(BUILDING_MEDAL_PROGRESS, {})
    previous = set(progress.get("furnitureThemes", ()))
    combined = previous | completed
    if combined != previous:
        extra.setdefault(BUILDING_MEDAL_PROGRESS, {})["furnitureThemes"] = sorted(combined)
    return len(combined)


def refresh_opening_furniture_acquisition_medals(player_data, timestamp, previous_pending):
    increases = opening_furniture_stock_increases(player_data)
    if not increases:
        return
    saved = player_data.json_with_delta["building"]["furniture"]
    before = {
        item_id: previous_pending.get(item_id, saved[item_id]["count"] if item_id in saved else 0)
        for item_id in increases
    }
    changed = {item_id: count for item_id, count in before.items() if increases[item_id] > count}
    if not changed:
        return
    custom = const_json_loader[BUILDING_DATA]["customData"]
    progress = player_data.extra_save.save_obj.get(BUILDING_MEDAL_PROGRESS, {})
    recorded = set(progress.get("furnitureThemes", ()))
    previous = recorded | _owned_furniture_themes(player_data, custom, changed)
    complete = _owned_furniture_themes(player_data, custom)
    current = _record_furniture_themes(player_data, complete)
    if current > len(previous):
        _evaluate_building_medals(player_data, timestamp, {FURNITURE: current}, furniture_before=len(previous))


def _lifetime_mission_totals(player_data):
    from ..mission.missions import OPENING_COUNTERS

    return player_data.extra_save.save_obj.get(OPENING_COUNTERS, {}).get("total", {})


def _legacy_manufacture_runs(totals, formulas):
    max_yield = {}
    for _, formula in formulas:
        item_id = formula["itemId"]
        max_yield[item_id] = max(max_yield.get(item_id, 0), formula["count"])
    # These counters are only written on a successful collection, in output units.
    # Divide by the largest recipe yield when multiple recipes make the same item.
    runs = sum(
        totals.get(f"ManufactureItem:{item_id}", 0) // quantity
        for item_id, quantity in max_yield.items() if quantity > 0
    )
    return max(runs, totals.get("ManufactureItem", 0))


def _workshop_groups(totals, formulas, recorded):
    formula_ids_by_item = defaultdict(list)
    for formula_id, rule in formulas:
        formula_ids_by_item[rule["itemId"]].append(formula_id)
    completed = dict(recorded)
    for item_id, formula_ids in formula_ids_by_item.items():
        if len(formula_ids) == 1 and totals.get(f"WorkshopSynthesis:{item_id}", 0) > 0:
            formula_id = formula_ids[0]
            completed.setdefault(formula_id, formulas[formula_id]["formulaType"])
    return Counter(completed.values())


def _evaluate_building_medals(
    player_data, timestamp, counts, workshop_groups=None, *, include_progress=False, furniture_before=0,
):
    medals = player_data["medal"]["medals"]
    for _, rule in const_json_loader[MEDAL_TABLE]["medalList"]:
        template = rule["template"]
        if template == WORKSHOP and workshop_groups is not None:
            current = workshop_groups[rule["unlockParam"][1]]
        else:
            current = counts.get(template, 0)
        medal_id = rule["medalId"]
        if not current or has_earned_medal(medals, medal_id):
            continue
        target = int(rule["unlockParam"][0])
        if template == FURNITURE and target <= furniture_before:
            continue
        if current >= target:
            award_opening_medal(player_data, rule, timestamp)
        elif include_progress and medal_in_window(rule, timestamp):
            set_opening_medal_progress(player_data, medal_id, current, target)


def refresh_opening_building_medals(player_data, timestamp, *, furniture=True, include_progress=False):
    if not player_data.is_opening:
        return
    extra = player_data.extra_save.save_obj
    progress = extra.get(BUILDING_MEDAL_PROGRESS, {})
    config = const_json_loader[BUILDING_DATA]
    totals = _lifetime_mission_totals(player_data)
    manufacture_runs = progress.get("manufactureRuns")
    if manufacture_runs is None:
        manufacture_runs = _legacy_manufacture_runs(totals, config["manufactFormulas"])
    counts = {MANUFACTURE: manufacture_runs, RECYCLE: progress.get("recycleRuns", 0)}
    if furniture:
        completed = _owned_furniture_themes(player_data, config["customData"])
        counts[FURNITURE] = _record_furniture_themes(player_data, completed)
    groups = _workshop_groups(totals, config["workshopFormulas"], progress.get("workshopFormulas", ()))
    _evaluate_building_medals(player_data, timestamp, counts, groups, include_progress=include_progress)


def record_opening_manufacture_medals(player_data, runs, timestamp):
    progress = player_data.extra_save.save_obj.setdefault(BUILDING_MEDAL_PROGRESS, {})
    previous = progress.get("manufactureRuns")
    if previous is None:
        previous = _legacy_manufacture_runs(
            _lifetime_mission_totals(player_data), const_json_loader[BUILDING_DATA]["manufactFormulas"],
        )
    progress["manufactureRuns"] = previous + runs
    _evaluate_building_medals(player_data, timestamp, {MANUFACTURE: progress["manufactureRuns"]})


def record_opening_workshop_medals(player_data, formula_id, formula_type, timestamp):
    progress = player_data.extra_save.save_obj.setdefault(BUILDING_MEDAL_PROGRESS, {})
    completed = progress.setdefault("workshopFormulas", {})
    completed.setdefault(formula_id, formula_type)
    groups = _workshop_groups(
        _lifetime_mission_totals(player_data), const_json_loader[BUILDING_DATA]["workshopFormulas"], completed,
    )
    _evaluate_building_medals(player_data, timestamp, {}, groups)


def record_opening_recycle_medals(player_data, runs, timestamp):
    progress = player_data.extra_save.save_obj.setdefault(BUILDING_MEDAL_PROGRESS, {})
    progress["recycleRuns"] = progress.get("recycleRuns", 0) + runs
    _evaluate_building_medals(player_data, timestamp, {RECYCLE: progress["recycleRuns"]})
