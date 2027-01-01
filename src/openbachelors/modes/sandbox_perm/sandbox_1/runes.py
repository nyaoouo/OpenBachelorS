from ....const.filepath import CHAR_PATCH_TABLE, CHARACTER_TABLE
from ....util.const_json_loader import const_json_loader


OUTPOST = 2
# The texts of technologies and runes differ, so the table cannot link them.
_TECH_RUNES = {
    "sandbox_1_tech_1": "sandbox_1_tech_factory_max_hp_lv1",
    "sandbox_1_tech_2": "sandbox_1_tech_factory_def_lv1",
    "sandbox_1_tech_3": "sandbox_1_tech_factory_max_hp_lv2",
    "sandbox_1_tech_4": "sandbox_1_tech_factory_def_lv2",
    "sandbox_1_tech_5": "sandbox_1_tech_factory_max_hp_lv3",
    "sandbox_1_tech_6": "sandbox_1_tech_factory_damage_resistance",
    "sandbox_1_tech_7": "sandbox_1_tech_battle_factory_def",
    "sandbox_1_tech_8": "sandbox_1_tech_battle_factory_magic_resist",
    "sandbox_1_tech_9": "sandbox_1_tech_battle_factory_def_ability_lv1",
    "sandbox_1_tech_10": "sandbox_1_tech_battle_factory_def_ability_lv2",
    "sandbox_1_tech_20": "sandbox_1_tech_wrkwrk_speed_lv1",
    "sandbox_1_tech_21": "sandbox_1_tech_wrkwrk_atkwood_lv1",
    "sandbox_1_tech_22": "sandbox_1_tech_wrkwrk_speed_lv2",
    "sandbox_1_tech_23": "sandbox_1_tech_wrkwrk_atkstone_lv1",
    "sandbox_1_tech_24": "sandbox_1_tech_wrkwrk_atkspeed",
    "sandbox_1_tech_25": "sandbox_1_tech_wrkwrk_atkiron_lv1",
    "sandbox_1_tech_26": "sandbox_1_tech_wrkwrk_atkiron_lv2",
    "sandbox_1_tech_27": "sandbox_1_tech_wrkwrk_atkwood_lv2",
    "sandbox_1_tech_28": "sandbox_1_tech_wrkwrk_atkstone_lv2",
    "sandbox_1_tech_29": "sandbox_1_tech_wfato_live_lv1",
    "sandbox_1_tech_30": "sandbox_1_tech_wfato_live_lv2",
    "sandbox_1_tech_31": "sandbox_1_tech_wfato_live_lv3",
    "sandbox_1_tech_39": "sandbox_1_tech_rain_lv1",
    "sandbox_1_tech_40": "sandbox_1_tech_rain_lv2",
    "sandbox_1_tech_41": "sandbox_1_tech_hot_lv1",
    "sandbox_1_tech_42": "sandbox_1_tech_hot_lv2",
    "sandbox_1_tech_43": "sandbox_1_tech_wind_lv1",
    "sandbox_1_tech_44": "sandbox_1_tech_wind_lv2",
    "sandbox_1_tech_45": "sandbox_1_tech_finish_view_lv1",
    "sandbox_1_tech_46": "sandbox_1_tech_finish_view_lv2",
    "sandbox_1_tech_47": "sandbox_1_tech_view_around",
    "sandbox_1_tech_48": "sandbox_1_tech_finish_view_lv3",
    "sandbox_1_tech_49": "sandbox_1_tech_show_enemy",
}
_OUTPOST_RUNES = {
    "sandbox_1_tech_11": "sandbox_1_tech_atkspeed_down",
    "sandbox_1_tech_12": "sandbox_1_tech_speed_down",
}


def season_rune(detail, item):
    """The rune of a seasoning, the one with the effect text of its row; None when it has no effect in battle."""
    text = detail["foodMatData"][item]["buffDesc"]
    return next(
        (key for key, row in detail["runeDatas"] if key.startswith("battle_sub_") and row["description"] == text), None,
    )


def supply_runes(player_data, theme, detail):
    """The runes of 后勤支援 for a battle on the main map, by the points which the operators give their class."""
    supply = theme["supply"] if "supply" in theme else None
    if not supply or not supply["enable"]:
        return []
    roster = player_data["troop"]["chars"]
    characters, forms = const_json_loader[CHARACTER_TABLE], const_json_loader[CHAR_PATCH_TABLE]["patchChars"]
    points = {}
    for inst_id in supply["char"].copy():
        if str(inst_id) not in roster:
            continue
        char = roster[str(inst_id)]
        row = characters[char["charId"]]
        kind = forms[char["currentTmpl"]] if "currentTmpl" in char and char["currentTmpl"] in forms else row
        levels = detail["logisticsCharMapping"][str(int(row["rarity"][-1]) - 1)][str(char["evolvePhase"])]
        worth = next(step["charUpperLimit"] for _, step in levels if char["level"] <= step["levelUpperLimit"])
        points[kind["profession"]] = points.get(kind["profession"], 0) + worth
    return [
        f"entry_{row['id'].removeprefix('entry').lower()}_{min(points[row['profession']], len(row['levelParams']))}"
        for _, row in detail["logisticsData"] if row["profession"] in points
    ]


def _store(rows, key, owned, prefixes):
    previous = rows[key].copy() if key in rows else []
    kept = [rune for rune in previous if not rune.startswith(prefixes)]
    if {rune for rune in previous if rune.startswith(prefixes)} != set(owned):
        rows[key] = kept + owned


def refresh_v2_runes(world):
    """Store the battle runes of the owned technologies and special items."""
    from ..topics import _fill_missing

    theme = world.theme
    _fill_missing(theme, {"buff": {"rune": {"global": [], "node": {}, "char": {}}}})
    runes = theme["buff"]["rune"]
    techs = theme["tech"]["unlock"].copy() if "tech" in theme and theme["tech"] else []
    crafts = theme["bag"]["craft"].copy() if "bag" in theme and "craft" in theme["bag"] else []
    owned = [_TECH_RUNES[tech] for tech in techs if tech in _TECH_RUNES]
    owned.extend(craft for craft in crafts if craft in world.detail["runeDatas"])
    _store(runes, "global", owned, ("sandbox_1_tech_", "sandbox_1_craft_"))
    outpost = [_OUTPOST_RUNES[tech] for tech in techs if tech in _OUTPOST_RUNES]
    for node_id, node in theme["main"]["map"]["node"]:
        if node["type"] == OUTPOST:
            _store(runes["node"], node_id, outpost, tuple(_OUTPOST_RUNES.values()))


def refresh_event_runes(theme, detail):
    """Store the battle runes of the encounter effects; these rest during a rift."""
    event, status = theme["main"]["event"], theme["status"]
    resting = "isRift" in status and status["isRift"]
    rows = event["effect"].copy() if "effect" in event and not resting else []
    runes = [detail["eventEffectData"][row["id"]]["buffId"] for row in rows]
    _store(theme["buff"]["rune"], "global", [rune for rune in runes if rune in detail["runeDatas"]], ("sandbox_1_event_",))
