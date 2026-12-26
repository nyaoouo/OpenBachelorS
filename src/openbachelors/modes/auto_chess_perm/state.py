"""act3autochess 卫戍协议:规程: the season's synced state, its unlocks and its tables."""
from ...const.filepath import ACTIVITY_TABLE
from ...push_message import message
from ...quest.stage import has_cleared_opening_stage
from ...resource.stock_base import log_unsupported
from ...util.const_json_loader import const_json_loader
from ...util.faketime import faketime

SEASON = "act3autochess"
RULES_DATA = "data/auto_chess_perm.json"
SAVE_KEY = "auto_chess_perm"


def common_table():
    return const_json_loader[ACTIVITY_TABLE]["autoChessData"]


def current_version():
    """The season's version of this moment, None while the served tables do not run it."""
    if SEASON not in const_json_loader[ACTIVITY_TABLE]["basicInfo"]:
        return None
    now = int(faketime())
    for version_id, row in common_table()["versionInfoDict"]:
        if row["activityId"] == SEASON and row["startTime"] <= now <= row["endTime"]:
            return version_id
    return None


def served():
    """Whether the season runs in a version we have numbers for."""
    return current_version() in const_json_loader[RULES_DATA]


def season_table():
    return const_json_loader[ACTIVITY_TABLE]["activity"]["AUTOCHESS"][SEASON][current_version()]


def rules():
    return const_json_loader[RULES_DATA][current_version()]


def saved(player_data):
    """What is kept of the season and never sent."""
    return player_data.extra_save.save_obj.setdefault(SAVE_KEY, {})


def season_state(player_data):
    return player_data["autochessPerm"]["seasons"][SEASON]


def mode_open(player_data, mode_id):
    modes = season_state(player_data)["mode"]
    return mode_id in modes and bool(modes[mode_id]["open"] and modes[mode_id]["unlock"])


def _fill(node, defaults):
    """Write the keys that node lacks."""
    for key, value in defaults.items():
        if key not in node:
            node[key] = value
    return node


def refresh_state(player_data):
    """Make or complete autochessPerm, the operator slots apart; False while the season is not served."""
    version = current_version()
    if version is None:
        return False
    if version not in const_json_loader[RULES_DATA]:
        log_unsupported(f"auto-chess-version:{version}", "卫戍协议当前版本没有本地数值")
        return False
    common = common_table()
    skin = common["skinConsts"]["defaultAutoChessSkinId"]
    perm = _fill(player_data, {"autochessPerm": {}})["autochessPerm"]
    _fill(perm, {
        "trainingModeFin": {}, "band": {}, "latestVersion": version, "skinSelect": skin,
        "skins": {skin: {"unlockTs": 0, "voiceLan": "NONE"}}, "globalBan": False,
        "shop": {"permShop": {"coin": 0, "info": [], "progressInfo": {}}, "seasonShop": {}}, "seasons": {},
    })
    _fill(perm["shop"]["seasonShop"], {season_table()["seasonShop"]["shopId"]: {
        "coin": 0, "info": [], "progressInfo": {}, "coinUsed": 0, "mainRewardRecv": [],
    }})
    state = _fill(perm["seasons"], {SEASON: {}})[SEASON]
    _fill(state, {
        "versionId": version, "chessSquad": {}, "mode": {}, "band": {}, "protectTs": -1, "trophyNum": 0,
        "farmCoin": 0, "soldOut": False, "missionPoint": {"point": 0, "recv": []}, "scene": {"lastMate": []},
    })
    if perm["latestVersion"] != version:
        perm["latestVersion"] = version
    if state["versionId"] != version:
        state["versionId"] = version
    for band_id, _ in common["bandDataDict"]:
        _fill(state["band"], {band_id: {"progress": {"value": 0, "target": 0}, "passCnt": 0}})
    stickers = player_data["gallery"]["stickerMap"]
    for skin_id, sticker_id in rules()["skinWithSticker"]:
        if sticker_id in stickers:
            _fill(perm["skins"], {skin_id: {"unlockTs": 0, "voiceLan": "NONE"}})
    _fill(_fill(player_data["activity"], {"AUTOCHESS": {}})["AUTOCHESS"], {SEASON: {}})
    refresh_unlocks(player_data)
    return True


def unlock_messages(mode_ids):
    """The push messages that tell the client of opened modes."""
    return [message("autoChessSeasonUnlockMode", {"actId": SEASON, "modeId": mode_id}) for mode_id in mode_ids]


def refresh_unlocks(player_data):
    """Set the unlock flags the account has earned; returns the ids of the modes that opened now."""
    modes = season_state(player_data)["mode"]
    rows = sorted((row for _, row in season_table()["modeDataDict"]), key=lambda row: row["sortId"])
    finished = player_data["autochessPerm"]["trainingModeFin"]
    trained = any(row["modeType"] == "LOCAL" and row["modeId"] in finished for row in rows)
    entered = has_cleared_opening_stage(player_data, rules()["entryStageId"])
    opened, previous_level = [], None
    for row in rows:
        mode_id, kind = row["modeId"], row["modeType"]
        _fill(modes, {mode_id: {"open": kind != "MULTI", "unlock": False, "completeCnt": 0}})
        if kind == "LOCAL":
            earned = entered
        elif kind == "MULTI":
            earned = False
        elif row["modeDifficulty"] == "FAST":
            earned = trained
        else:
            earned = trained if previous_level is None else modes[previous_level]["completeCnt"] > 0
            previous_level = mode_id
        # Never taken back: settlement may open a level ahead of this chain.
        if earned and not modes[mode_id]["unlock"]:
            modes[mode_id]["unlock"] = True
            opened.append(mode_id)
    return opened
