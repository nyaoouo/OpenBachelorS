from re import match

from ..const.filepath import CHARACTER_TABLE, CONFIG_JSON, ROGUELIKE_TOPIC_TABLE
from .const_json_loader import const_json_loader
from .helper import get_char_num_id
from .opening_roguelike_blackflow import BLACKFLOW_RULES, BLACKFLOW_SILVER_SEAL, BLACKFLOW_SILVER_SEAL_UNLOCKED
from .opening_roguelike_progress import ORDINARY_MODES, opening_roguelike_init


BAND_PROGRESS = "bandProgress"
PROFESSIONS = {
    "先锋": "PIONEER", "近卫": "WARRIOR", "重装": "TANK", "辅助": "SUPPORT",
    "医疗": "MEDIC", "狙击": "SNIPER", "特种": "SPECIAL", "术师": "CASTER",
}
TALENT_SOURCES = "认知塑造|文化比较|历史重构|古今学识|生命游戏"


def band_lock_enforced():
    config = const_json_loader[CONFIG_JSON]
    return "opening_band_lock" not in config or bool(config["opening_band_lock"])


def _text(detail, band_id):
    desc = detail["items"][band_id]["unlockCondDesc"]
    return (desc or "").replace("\n", "")


def _talent_ids(theme_id, name):
    config = const_json_loader[ROGUELIKE_TOPIC_TABLE]["customizeData"][theme_id]
    config = config["commonDevelopment"] if "commonDevelopment" in config else config
    return [key for key, talent in config["developments"] if talent["buffName"] == name]


def _operator_ids(name):
    return [key for key, char in const_json_loader[CHARACTER_TABLE] if char["name"] == name]


RUN_CONDITIONS = (
    r"^剩余(\d+)点以上目标生命时完成游戏结局",
    r"^拥有合计至少(\d+)名(.+?)干员完成游戏结局",
    r"^拥有不小于(\d+)名干员时完成游戏结局",
    r"^通过第三层",
    r"^通关结局1次$",
    r"^【内容拓展 · .】后，完成一次游戏结局$",
)


SILVER_SEAL_CONDITION = r"^在任意时刻拥有不小于(\d+)个可携带干员数$"


def _silver_seal_desc(detail):
    desc = detail["items"][BLACKFLOW_SILVER_SEAL]["unlockCondDesc"]
    return desc if desc and match(SILVER_SEAL_CONDITION, desc) else None


def silver_seal_recorded(extra, detail):
    """Whether an earlier settled run recorded the silver seal's capacity condition."""
    desc = _silver_seal_desc(detail)
    stored = extra[BAND_PROGRESS]["rogue_6"] if BAND_PROGRESS in extra and "rogue_6" in extra[BAND_PROGRESS] else {}
    return desc is not None and desc in stored.get("met", ())


def _record_silver_seal(extra, detail, current, met):
    from .opening_roguelike import RUN_PROGRESS

    desc = _silver_seal_desc(detail)
    run = extra.get(RUN_PROGRESS, {})
    if desc is None or desc in met or BLACKFLOW_SILVER_SEAL_UNLOCKED not in run.get(BLACKFLOW_RULES, {}):
        return
    if current["player"]["property"]["capacity"] >= int(match(SILVER_SEAL_CONDITION, desc).group(1)):
        met.append(desc)


def is_run_condition(desc):
    return any(match(pattern, desc) for pattern in RUN_CONDITIONS)


def band_run_condition(desc, brief, record):
    """Whether a finished run meets a run-based unlock condition."""
    success = bool(brief["success"])
    if found := match(RUN_CONDITIONS[0], desc):
        return success and brief["endProperty"]["hp"] >= int(found.group(1))
    if found := match(RUN_CONDITIONS[1], desc):
        wanted = {PROFESSIONS[name] for name in PROFESSIONS if name in found.group(2)}
        characters = const_json_loader[CHARACTER_TABLE]
        owned = sum(characters[char["charId"]]["profession"] in wanted for char in record["troopChars"])
        return success and owned >= int(found.group(1))
    if found := match(RUN_CONDITIONS[2], desc):
        return success and len(record["troopChars"]) >= int(found.group(1))
    if match(RUN_CONDITIONS[3], desc):
        return brief["level"] >= 4 or (success and brief["level"] >= 3)
    return success


def _cumulative(desc):
    """(counter name, needed amount) for cumulative conditions, else None."""
    for pattern, key in (
        (r"^(?:【内容拓展 · .】后，)?在多局游戏中累计获得(\d+)源石锭", "gold"),
        (r"^(?:【内容拓展 · .】后，)?在多局游戏中累计获得(\d+)指挥经验", "exp"),
        (r"^(?:【内容拓展 · .】后，)?在多局游戏中累计在诡意行商消费(\d+)源石锭", "spent"),
        (r"^(?:【内容拓展 · .】后，)?在多局游戏中累计获得收藏品(\d+)次", "relics"),
    ):
        found = match(pattern, desc)
        if found:
            return key, int(found.group(1))
    return None


def _evaluate(player_data, theme_id, detail, progress, counters, desc):
    """(met, have, need); met is None when OBS cannot observe the condition."""
    if not desc:
        return True, 0, 0
    if desc in counters.get("met", ()):
        return True, 1, 1
    if is_run_condition(desc):
        return False, 0, 1
    if cumulative := _cumulative(desc):
        key, need = cumulative
        have = counters.get(key, 0)
        return have >= need, have, need
    found = match(rf"^(?:{TALENT_SOURCES})中(?:解锁|激活)[【《“](.+?)[】》”]$", desc)
    if found:
        ids = _talent_ids(theme_id, found.group(1))
        unlocked = progress["buff"]["unlocked"] if "buff" in progress else {}
        if not ids:
            return None, 0, 1
        return any(key in unlocked and unlocked[key] for key in ids), 0, 1
    found = match(r"^(.+)提升至精英二阶段$", desc)
    if found and _operator_ids(found.group(1)):
        roster = player_data["troop"]["chars"]
        reached = any(
            str(get_char_num_id(char_id)) in roster and roster[str(get_char_num_id(char_id))]["evolvePhase"] >= 2
            for char_id in _operator_ids(found.group(1))
        )
        return reached, 0, 1
    return None, 0, 1


def _squad_lists(detail):
    """Every squad any ordinary difficulty offers, in the order the init rows list them."""
    seen = {}
    for _, row in detail["init"]:
        if row["modeId"] in ORDINARY_MODES and not row["predefinedId"]:
            for band_id in row["initialBandRelic"].copy():
                seen[band_id] = True
    return list(seen)


def _band_key(detail, squads, band_id):
    """The squad whose unlock state governs `band_id`; remix variants follow their parent."""
    if band_id in squads or band_id not in detail["bandRef"]:
        return band_id
    return detail["bandRef"][band_id]["normalBandId"]


def opening_roguelike_medal_band_count(player_data, theme_id, detail, progress):
    stored = player_data.extra_save.save_obj.get(BAND_PROGRESS, {}).get(theme_id, {})
    variants = detail["bandRef"]
    defaults = set()
    verified = set()
    for band_id in _squad_lists(detail):
        desc = _text(detail, band_id)
        if not desc:
            if band_id not in variants:
                defaults.add(band_id)
            continue
        if _evaluate(player_data, theme_id, detail, progress, stored, desc)[0] is True:
            verified.add(variants[band_id]["normalBandId"] if band_id in variants else band_id)
    # Selectable variant defaults and compatibility unlocks alone do not prove an earned squad.
    if len(defaults) == 1:
        verified.update(defaults)
    return len(verified)


def refresh_opening_roguelike_bands(player_data, theme_id, detail):
    """Keep the server-side unlock record and project it into `collect.band`; an unlocked squad never relocks."""
    outer = player_data["rlv2"]["outer"]
    if theme_id not in outer or "collect" not in outer[theme_id]:
        return
    progress = outer[theme_id]
    squads = _squad_lists(detail)
    extra = player_data.extra_save.save_obj
    stored = extra[BAND_PROGRESS][theme_id] if BAND_PROGRESS in extra and theme_id in extra[BAND_PROGRESS] else {}
    unlocked = list(stored["unlocked"]) if "unlocked" in stored else None
    played = "record" in progress and "modeCnt" in progress["record"] and len(progress["record"]["modeCnt"]) > 0
    game = player_data["rlv2"]["current"]["game"] if "current" in player_data["rlv2"] else None
    grandfather = unlocked is None and (played or (bool(game) and game["theme"] == theme_id))
    known = set(unlocked or ())
    shown = {}
    for band_id in squads:
        if band_id in known:
            continue
        desc = _text(detail, band_id)
        if grandfather:
            known.add(band_id)
            continue
        met, have, need = _evaluate(player_data, theme_id, detail, progress, stored, desc)
        if met is not False:
            known.add(band_id)
        elif need and _cumulative(desc):
            shown[band_id] = [min(have, need), need]
    if unlocked is None or len(known) != len(unlocked):
        extra.setdefault(BAND_PROGRESS, {}).setdefault(theme_id, {})["unlocked"] = [
            band_id for band_id in squads if band_id in known
        ]
    enforced = band_lock_enforced()
    collect = progress["collect"]
    if "band" not in collect:
        collect["band"] = {}
    bands = collect["band"]
    for band_id in [*squads, *(
        variant for variant, ref in detail["bandRef"]
        if variant not in squads and ref["normalBandId"] in squads
    )]:
        key = _band_key(detail, squads, band_id)
        state = int(key in known or not enforced)
        wanted = {"state": state, "progress": None if state else shown.get(key)}
        if band_id in bands:
            row = bands[band_id]
            if row["state"] == state and (row["progress"].copy() if row["progress"] is not None else None) == wanted["progress"]:
                continue
        bands[band_id] = wanted


def opening_roguelike_band_unlocked(player_data, theme_id, detail, band_id):
    if not band_lock_enforced():
        return True
    extra = player_data.extra_save.save_obj
    if BAND_PROGRESS not in extra or theme_id not in extra[BAND_PROGRESS] or "unlocked" not in extra[BAND_PROGRESS][theme_id]:
        return True
    squads = _squad_lists(detail)
    key = _band_key(detail, squads, band_id)
    return key not in squads or key in extra[BAND_PROGRESS][theme_id]["unlocked"].copy()


def settle_opening_roguelike_bands(player_data, theme_id, detail, brief, record, current, *, started):
    """Count a finished ordinary run toward the squad unlock conditions, then refresh them."""
    if brief["mode"] in ORDINARY_MODES and not brief["predefined"] and started:
        extra = player_data.extra_save.save_obj
        counters = extra.setdefault(BAND_PROGRESS, {}).setdefault(theme_id, {})
        met = counters.setdefault("met", [])
        for band_id in opening_roguelike_init(detail, "NORMAL", 0)["initialBandRelic"].copy():
            desc = _text(detail, band_id)
            if desc not in met and is_run_condition(desc) and band_run_condition(desc, brief, record):
                met.append(desc)
        if theme_id == "rogue_6":
            _record_silver_seal(extra, detail, current, met)
        for key, value in band_run_totals(player_data, detail, current).items():
            counters[key] = counters.get(key, 0) + value
    refresh_opening_roguelike_bands(player_data, theme_id, detail)


def band_run_totals(player_data, detail, current):
    from .opening_roguelike import RUN_PROGRESS

    gold_id = detail["gameConst"]["goldItemId"]
    facts = player_data.extra_save.save_obj.get(RUN_PROGRESS, {}).get("facts", ())
    levels = detail["detailConst"]["playerLevelTable"]
    prop = current["player"]["property"]
    return {
        "gold": sum(fact["count"] for fact in facts if fact["kind"] == "item_gain" and fact["itemId"] == gold_id),
        "spent": sum(fact.get("goldCost", 0) for fact in facts if fact["kind"] == "shop_purchase"),
        "exp": levels[str(prop["level"])]["exp"] + prop["exp"],
        "relics": max(0, len(current["inventory"]["relic"]) - 1),
    }
