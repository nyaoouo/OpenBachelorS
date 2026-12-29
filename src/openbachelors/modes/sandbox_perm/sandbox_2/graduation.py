"""SANDBOX_V3 重启锚点 (sandbox_2) at graduation: account progress; buildings and expedition stay."""
from ....const.filepath import SANDBOX_PERM_TABLE, SANDBOX_TMPL_JSON
from ....graduation import keep_unique
from ....util.const_json_loader import const_json_loader
from ..topics import add_missing, raise_amounts
from .base import CLEARED_KEY, CLEARED_VERSION, _all_debris
from .dispatch import EXPEDITION_KEY
from .progress import project_bands, project_difficulties


TOPIC_ID = "sandbox_2"


def graduated(player_data, timestamp):
    sandbox = player_data["sandboxPerm"]
    theme = sandbox["template"]["SANDBOX_V3"][TOPIC_ID]
    config = const_json_loader[SANDBOX_PERM_TABLE]["detail"]["SANDBOX_V3"][TOPIC_ID]
    extra = player_data.extra_save.save_obj
    metadata = extra.setdefault(EXPEDITION_KEY, {})

    base = theme["base"]
    upgrades = [row for _, row in config["basementUpdateDatas"]]
    level = max(row["baseLevel"] for row in upgrades)
    if base["level"] < level:
        rewards = [
            reward.copy() for row in upgrades if row["baseLevel"] > base["level"] for _, reward in row["rewards"]
        ]
        keep_unique(player_data, rewards, timestamp)
        base["level"] = sandbox["summary"]["SANDBOX_V3"][TOPIC_ID]["baseLv"] = level
    add_missing(base, "wonder", [key for key, _ in config["wonderDatas"]])
    add_missing(base, "debris", _all_debris(TOPIC_ID))
    extra[CLEARED_KEY] = CLEARED_VERSION

    # Cleared nodes open the regions, the residents and goods of the base shop.
    nodes = theme["map"]["node"]
    for node_id, node in config["mainMapData"]["nodes"]:
        if node["stageId"] and (node_id not in nodes or nodes[node_id]["state"] < 2):
            nodes[node_id] = {"state": 2}

    add_missing(theme["tech"], "unlock", [key for key, _ in config["developmentData"]])
    quests = [*(key for key, _ in config["questData"]), *(key for key, _ in config["questLineData"])]
    add_missing(theme["quest"], "complete", quests)
    add_missing(theme["inventory"], "cookbook", [key for key, _ in config["cookbookData"]])
    collected = theme["collect"]["complete"]
    add_missing(collected, "achievement", [key for key, _ in config["achievementData"]])
    add_missing(collected, "quest", [key for key, _ in config["archiveQuestData"]])

    add_missing(metadata, "difficultyWins", [key for key, _ in config["exploreStageDifficultyData"]])
    project_difficulties(theme, config, metadata)
    add_missing(metadata, "earnedBands", [key for key, _ in config["bandDataMap"]])
    project_bands(theme, config, metadata)

    floors = const_json_loader[SANDBOX_TMPL_JSON]["template"]["SANDBOX_V3"][TOPIC_ID]["inventory"]
    for kind in ("coin", "trap"):
        raise_amounts(theme["inventory"][kind], floors[kind].copy())
