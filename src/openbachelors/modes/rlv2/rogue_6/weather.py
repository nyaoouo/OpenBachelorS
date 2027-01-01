import random
from collections.abc import Callable
from dataclasses import dataclass

from ....const.filepath import ROGUELIKE_TOPIC_TABLE
from ....registry import Entry, Registry
from ....util.const_json_loader import const_json_loader
from ..base import ThemeModule
from .goods_scrap import GOODS
from .rules import BLACKFLOW_DOOR
from .scrap import (
    PIONEER_ZONE_POOL,
    add_scrap,
    scrap_progress,
    current_scrap,
    pioneer_scrap_draw,
    scrap_catalogue,
)
from .fog import VISIBLE, fog_visibility
from ...run_economy import economy
from ..items import apply_run_resource
from ..map import GRID_EMPTY
from ..relic_draw import draw_relics


BLACKFLOW_WEATHER = "blackflowWeather"
WEATHER_MIN_GRADE = 2
WEATHER_HOUNDS = "rogue_6_weather_1"
WEATHER_STORM = "rogue_6_weather_2"
WEATHER_COLD = "rogue_6_weather_3"
WEATHER_CAPSULE = "rogue_6_weather_4"
WEATHER_STORAGE = "rogue_6_weather_5"
WEATHER_FRAGILE = "rogue_6_weather_6"
WEATHER_STILL = "rogue_6_weather_7"
WEATHER_FERTILE = "rogue_6_weather_8"
WEATHER_FOG = "rogue_6_weather_9"
WEATHER_NEW_LAND = "rogue_6_weather_10"
WEATHER_POLICY_GRADE = 6
WEATHER_COSTS = {
    "rogue_6_subweather_1": ("GOLD", 2),
    "rogue_6_subweather_2": ("SHIELD", 1),
    "rogue_6_subweather_3": ("HP", 1),
}
WEATHER_APPRAISAL = "rogue_6_subweather_4"
WEATHER_CHANCES = (
    (12, {1: 10, 2: 20, 3: 40, 4: 40, 5: 40, 6: 30}),
    (6, {1: 10, 2: 20, 3: 30, 4: 30, 5: 30, 6: 30}),
    (WEATHER_MIN_GRADE, {1: 0, 2: 10, 3: 15, 4: 20, 5: 20, 6: 0}),
)
WEATHER_RANGE_GRADE = 12
# Storage tier: (removed shop slots, sale percent).
WEATHER_STORAGE_TIERS = {"a": (1, 90), "b": (2, 70), "c": (3, 50)}
# Battle values of the tiers a, b and c.
WEATHER_ENEMY_RATES = {"a": 1.1, "b": 1.2, "c": 1.3}
WEATHER_HOUND_GROUPS = {"a": ("shsdgo",), "b": ("shsdgo",), "c": ("shsdgo", "shsdgo2")}
WEATHER_STORM_ATTACK = {"a": -0.2, "b": -0.35, "c": -0.5}
# Seconds of the freeze on deployment and between two waves of cold.
WEATHER_COLD_TIMES = {"a": (5, 60), "b": (10, 45), "c": (15, 30)}
WEATHER_PHYSICAL_DAMAGE = {"a": 1.25, "b": 1.4, "c": 1.7}
WEATHER_DEPLOY_LOSS = {"a": 0.3, "b": 0.5, "c": 0.7}
WEATHER_COST_RECOVERY = {"a": 0.8, "b": 0.75, "c": 0.6}
WEATHER_FERTILE_RATES = {"a": (0.1, 0.1), "b": (0.15, 0.2), "c": (0.2, 0.3)}
WEATHER_ALLIES = "WARRIOR|SNIPER|TANK|MEDIC|SUPPORT|CASTER|SPECIAL|PIONEER|TOKEN"
WEATHER_CLEAR_RELICS = {"rogue_6_band_15": 1, "rogue_6_band_16": 2, "rogue_6_band_25": 4}
WEATHER_CLEAR_STEPS = 2


def weather_grade(game):
    """The difficulty whose weather a run has; leftWeatherDesc gives month squads that of the first one with any."""
    return WEATHER_MIN_GRADE if game["mode"] == "MONTH_TEAM" else game["modeGrade"]


def weather_chance(grade, floor):
    for minimum, chances in WEATHER_CHANCES:
        if grade >= minimum:
            return chances.get(floor, 0)
    return 0


def weather_tier(grade):
    return "a" if grade < 6 else "b" if grade < 12 else "c"


def weather_area(nodes, eye_id, grade):
    range_id = "r-5" if grade >= WEATHER_RANGE_GRADE else "r-3"
    centre = nodes[eye_id]["pos"]
    offsets = {
        (offset["col"], offset["row"])
        for _, offset in scrap_catalogue()["moveScrapRangeData"][range_id]["grids"]
    }
    return sorted(
        node_id for node_id, node in nodes.items()
        if (node["pos"]["x"] - centre["x"], node["pos"]["y"] - centre["y"]) in offsets
    )


def weather_roll(map_seed, floor, grade):
    return random.Random(f"{map_seed}:{floor}:weather").random() * 100 < weather_chance(grade, floor)


def _weather_choice(grade, floor, map_seed, band, hunted, force_id, *, has_eyes, only=None):
    # 呼吸的红苔 grows its 实托邦 also on grades without natural ones.
    if grade < WEATHER_MIN_GRADE and force_id != WEATHER_FERTILE:
        return None
    catalogue = const_json_loader[ROGUELIKE_TOPIC_TABLE]["modules"]["rogue_6"]["weather"]
    # The red moss event is the sole source of fertile weather. The syrinx's
    # weather_prob_up_once has prob=1 after a successful pursuit departure.
    fertile = force_id == WEATHER_FERTILE
    forced_new_land = has_eyes and force_id == WEATHER_NEW_LAND
    guaranteed = hunted and band == "rogue_6_band_25"
    natural = (
        not (fertile or forced_new_land) and (has_eyes or not guaranteed)
        and weather_roll(map_seed, floor, grade)
    )
    if not (fertile or forced_new_land or guaranteed or natural):
        return None
    rng = random.Random(f"{map_seed}:{floor}:weather:effects")
    families = tuple(weather.id for weather in WEATHERS if weather.natural)
    if fertile:
        families = (WEATHER_FERTILE,)
    elif forced_new_land:
        families = (WEATHER_NEW_LAND,)
    elif only is not None and not guaranteed:
        families = only
    elif floor == 1:
        # The first of them, the hounds, never comes on floor I.
        families = families[1:]
    tier = weather_tier(grade)
    mains = [f"{family}_{tier}" for family in families if f"{family}_{tier}" in catalogue["mainWeatherData"]]
    if not mains:
        return None
    main_id = rng.choice(mains)
    new_land = f"{WEATHER_NEW_LAND}_{tier}"
    # A separate roll, so selecting this family cannot change the existing policy draw.
    if (
        has_eyes and natural and new_land in catalogue["mainWeatherData"]
        and random.Random(f"{map_seed}:{floor}:weather:beautiful-new-land").randrange(
            economy("weather.new_land_one_in"),
        ) == 0
    ):
        main_id = new_land
    sub_id = ""
    if grade >= WEATHER_POLICY_GRADE:
        allowed = (WEATHER_APPRAISAL,) if main_id == f"{WEATHER_FERTILE}_{tier}" else WEATHER_COSTS
        subs = [key for key in allowed if key in catalogue["subWeatherData"]]
        if subs:
            sub_id = rng.choice(subs)
    return main_id, sub_id


def weather_plan(
    zone, *, grade, floor, map_seed, elite_type, start, island, band=None, hunted=False, force_id=None, only=None,
):
    """The weather of a new floor or None; `only` names the weathers that may come to it by themselves."""
    nodes = zone["nodes"]
    eyes = [
        key for key, node in nodes.items()
        if node["type"] == elite_type and "zone_end" not in node and not island(node["pos"])
    ]
    choice = _weather_choice(grade, floor, map_seed, band, hunted, force_id, has_eyes=bool(eyes), only=only)
    if choice is None:
        return None
    main_id, sub_id = choice
    family = main_id.rsplit("_", 1)[0]
    if family == WEATHER_FERTILE:
        eyes = [
            key for key, node in nodes.items()
            if (node.get("stage") or "").startswith("ro6_n_") and "zone_end" not in node and not island(node["pos"])
        ]
    if not eyes:
        return None
    eye = random.Random(f"{map_seed}:{floor}:weather:eye").choice(sorted(eyes))
    area = [
        key for key in weather_area(nodes, eye, grade)
        if "zone_end" not in nodes[key] and not island(nodes[key]["pos"])
    ]
    state = {
        "zoneIndex": zone["index"], "zoneId": zone["id"], "mainId": main_id, "subId": sub_id,
        "eye": eye, "area": area, "state": "active",
    }
    if sub_id in WEATHER_COSTS and band in ("rogue_6_band_16", "rogue_6_band_25"):
        state["ignoreCosts"] = True
    # A fogged floor hides the area already; only the eye, which the map marks, is shown.
    if "visibility" in nodes[eye]:
        nodes[eye]["visibility"] = VISIBLE
    elif family == WEATHER_FOG:
        hidden = []
        for key in area:
            node = nodes[key]
            if node["type"] not in (GRID_EMPTY, BLACKFLOW_DOOR) and node["pos"] != start:
                node["visibility"] = fog_visibility(node)
                hidden.append(key)
        state["hidden"] = hidden
    return state


def weather_module(state, step=0):
    active = state is not None and state["state"] == "active"
    return {
        "currentMain": state["mainId"] if active else "", "currentSub": state["subId"] if active else "",
        "eye": state["eye"] if active else "",
        "effectArea": dict.fromkeys(state["area"], 1) if active else {},
        "weatherStep": step,
    }


def write_weather(module, value):
    """Store the weather module of a run."""
    if "weather" not in module:
        module["weather"] = value
        return
    # Assigning a dict only merges into the stored one, so stale area keys go explicitly.
    stored = module["weather"]
    area = stored["effectArea"]
    for node_id in [node_id for node_id, _ in area if node_id not in value["effectArea"]]:
        del area[node_id]
    for key, item in value.items():
        stored[key] = item


def weather_reveal(current, revealed):
    """Suppress only natural reveals. Explicit reveals and arriving at a node still work."""
    module = current["module"]
    if "weather" not in module or not module["weather"]["currentMain"].startswith(WEATHER_FOG + "_"):
        return revealed
    area = module["weather"]["effectArea"]
    return [key for key in revealed if key not in area]


def restore_weather_visibility(current, state):
    zone_index = current["player"]["cursor"]["zone"]
    if state["state"] != "cleared" or state["zoneIndex"] != zone_index or not state.get("hidden"):
        return 0
    nodes = current["map"]["zones"][str(zone_index)]["nodes"]
    revealed = 0
    for key in state["hidden"]:
        if key in nodes and nodes[key]["visibility"] != VISIBLE:
            nodes[key]["visibility"] = VISIBLE
            revealed += 1
    return revealed


def apply_weather_step(current, weather, path):
    """Apply an accepted path without its origin, or the landing alone for a vehicle."""
    if not weather or not path:
        return 0
    player = current["player"]
    zone_key = str(player["cursor"]["zone"])
    state = weather["floors"].get(zone_key)
    trace_length = len(player["trace"])
    if state is None or state["state"] != "active" or state.get("lastTrace") == trace_length:
        return 0
    count = sum(key in state["area"] for key in path)
    if not count:
        return 0
    module = current["module"]
    if state["mainId"].startswith(WEATHER_FOG + "_") and path[-1] in state["area"]:
        node = current["map"]["zones"][zone_key]["nodes"][path[-1]]
        if "visibility" in node and node["visibility"] != VISIBLE:
            node["visibility"] = VISIBLE
            for _, item in module["scrap"]["inventory"]:
                good = GOODS.get(item["id"])
                if good is not None and (gain := good.gains.get("reveal", 0)):
                    item["value"] += gain
    sub_id = state["subId"]
    if sub_id in WEATHER_COSTS and not state.get("ignoreCosts"):
        kind, cost = WEATHER_COSTS[sub_id]
        apply_run_resource(player["property"], kind, -cost * count)
    elif sub_id == WEATHER_APPRAISAL and "scrap" in module:
        kinds = scrap_catalogue()["scrapItemToType"]
        for _, item in module["scrap"]["inventory"]:
            if item["id"] in kinds and kinds[item["id"]] == "GOODS":
                item["value"] += 2 * count
    module["weather"]["weatherStep"] += count
    state["lastTrace"] = trace_length
    return count


def weather_victory(*, player_data, state, node, result, map_seed):
    if (
        state is None or state["state"] != "active" or not state["mainId"].startswith(WEATHER_FERTILE + "_")
        or not result[0] or not result[3] or node["index"] not in state["area"] or "zone_end" in node
        or "stage" not in node or result[3] in state.get("wins", {})
    ):
        return None
    scrap = current_scrap(player_data)
    if scrap is None or player_data["rlv2"]["current"]["player"]["cursor"]["zone"] != state["zoneIndex"]:
        return None
    # No dedicated pool is listed. Reuse the supported random parts.
    item_id = pioneer_scrap_draw(
        PIONEER_ZONE_POOL, f"{map_seed}:{state['zoneIndex']}:{result[3]}:weather",
        start=player_data["rlv2"]["current"]["game"]["start"],
    )
    instance = add_scrap(scrap, scrap_progress(player_data), item_id)
    state.setdefault("wins", {})[result[3]] = instance
    return instance


def weather_effect(state, *, zone_index, node_id, zone_end):
    if (
        state is None or state["state"] != "active" or state["zoneIndex"] != zone_index
        or zone_end or node_id not in state["area"] or not state["mainId"].startswith(WEATHER_STORAGE + "_")
    ):
        return None
    removed_slots, sale_percent = WEATHER_STORAGE_TIERS[state["mainId"][-1]]
    return {"removedSlots": removed_slots, "salePercent": sale_percent}


def _weather_buff(key, *values):
    return {"key": key, "blackboard": [
        {"key": name, "value": 0.0, "valueStr": value} if isinstance(value, str)
        else {"key": name, "value": value, "valueStr": None}
        for name, value in values
    ]}


@dataclass(frozen=True, kw_only=True)
class Weather(Entry):
    """One weather family; the id is what its ids in `mainWeatherData` carry before the tier."""

    # drawn by chance; the others only come when an event forces them
    natural: bool = True
    # a battle on a node of its area: (tier a, b or c, whether it is a duel) -> the battle buffs
    battle_buffs: Callable | None = None


def _hounds(tier, duel):
    rate = WEATHER_ENEMY_RATES[tier]
    return [
        *(_weather_buff("level_hidden_group_enable", ("key", group)) for group in WEATHER_HOUND_GROUPS[tier]),
        _weather_buff("global_buff_normal", ("key", "enemy_atk_down"), ("atk", rate)),
        _weather_buff("global_buff_normal", ("key", "enemy_max_hp_down"), ("max_hp", rate)),
    ]


def _storm(tier, duel):
    return [
        _weather_buff(
            "misc_add_env_system", ("key", "env_047_rogue6_storm"), ("atk", WEATHER_STORM_ATTACK[tier]),
            ("level", 1),
        ),
        _weather_buff("global_buff_normal", ("key", "enemy_move_speed_down"), ("move_speed", -0.15)),
    ]


def _cold(tier, duel):
    freeze, interval = WEATHER_COLD_TIMES[tier]
    return [
        _weather_buff(
            "global_buff_normal", ("key", "rogue_6_weather_3"), ("interval", interval), ("cold_duration", 15),
        ),
        _weather_buff(
            "char_ability_new", ("key", "rogue_6_frozen[limited][once]"), ("freeze", freeze),
            ("selector.profession", WEATHER_ALLIES),
        ),
    ]


def _capsule(tier, duel):
    return [_weather_buff(
        "global_buff_normal", ("key", "damage_scale[in][phy]"), ("damage_scale", WEATHER_PHYSICAL_DAMAGE[tier]),
    )]


def _new_land(tier, duel):
    # Turns our units into black shapes. The name of the client's prefab is spelled like this.
    return [_weather_buff("char_ability_new", ("key", "rogue_3_SetSpineColorBalck"))]


def _fragile(tier, duel):
    return [_weather_buff(
        "global_buff_normal", ("key", "rogue_6_char_loss_hp"), ("hp_ratio", WEATHER_DEPLOY_LOSS[tier]),
        ("selector.profession", WEATHER_ALLIES),
    )]


def _still(tier, duel):
    if duel:
        return []
    return [_weather_buff("level_cost_increase_time_mul", ("scale", 1 / WEATHER_COST_RECOVERY[tier]))]


def _fertile(tier, duel):
    attack, health = WEATHER_FERTILE_RATES[tier]
    return [_weather_buff("char_attribute_mul", ("atk", attack), ("max_hp", health))]


# The order of the natural ones is the order of the draw. 仓储 and fog act on the shop and the map, not in battle.
_ENTRIES = (
    Weather(id=WEATHER_HOUNDS, battle_buffs=_hounds),
    Weather(id=WEATHER_STORM, battle_buffs=_storm),
    Weather(id=WEATHER_COLD, battle_buffs=_cold),
    Weather(id=WEATHER_CAPSULE, battle_buffs=_capsule),
    Weather(id=WEATHER_STORAGE),
    Weather(id=WEATHER_FRAGILE, battle_buffs=_fragile),
    Weather(id=WEATHER_STILL, battle_buffs=_still),
    Weather(id=WEATHER_FOG),
    Weather(id=WEATHER_FERTILE, natural=False, battle_buffs=_fertile),
    Weather(id=WEATHER_NEW_LAND, natural=False, battle_buffs=_new_land),
)
WEATHERS: Registry[Weather] = Registry("rlv2-weathers", lambda: _ENTRIES)


def weather_buffs(state, *, zone_index, node_id, duel):
    """Battle effects of the active weather on a node in its area."""
    if (
        state is None or state["state"] != "active" or state["zoneIndex"] != zone_index
        or node_id not in state["area"]
    ):
        return []
    family, tier = state["mainId"].rsplit("_", 1)
    weather = WEATHERS.get(family)
    if weather is None or weather.battle_buffs is None:
        return []
    return weather.battle_buffs(tier, duel)


def weather_sale_site(state, *, zone_index, node_id, zone_end):
    """Whether the shop sits in this floor's weather area, active or already cleared."""
    return (
        state is not None and state["state"] in ("active", "cleared") and state["zoneIndex"] == zone_index
        and not zone_end and node_id in state["area"] and state["mainId"].startswith(WEATHER_STORAGE + "_")
    )


def weather_clear(state, *, zone_index, node_id, won):
    return (
        won and state is not None and state["state"] == "active"
        and state["zoneIndex"] == zone_index and state["eye"] == node_id
        and not state["mainId"].startswith(WEATHER_FERTILE + "_")
    )


def weather_relics(candidates, count, map_seed, zone_index):
    """Ids of the relics of a cleared weather; `candidates` holds (id, rarity) pairs."""
    rng = random.Random(f"{map_seed}:{zone_index}:treasure")
    picked = draw_relics(rng, sorted(candidates), count, economy("free.relic_rarity"))
    return [item_id for item_id, _ in picked]


def warehouse_shop_stock(goods, ordinary_relic_ids, ordinary_ticket_ids, removed):
    stock = [good.copy() for good in goods]
    for _ in range(removed):
        for removable_ids in (ordinary_relic_ids, ordinary_ticket_ids):
            for index in range(len(stock) - 1, -1, -1):
                good = stock[index]
                if good["itemId"] in removable_ids and good["count"] > 0 and not good.get("_sold"):
                    del stock[index]
                    break
            else:
                continue
            break
    return stock


def warehouse_sale_quote(quote, sale_percent):
    items = [{**item, "gold": item["gold"] * sale_percent // 100} for item in quote["items"]]
    return {**quote, "items": items, "gold": sum(item["gold"] for item in items)}


ENTRY = ThemeModule(id="WEATHER")
