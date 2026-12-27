"""SEED_MODE 预设模式: a typed text gives an ordinary run its seed."""
from re import compile as pattern

from ...const.filepath import ROGUELIKE_TOPIC_TABLE
from ...user.guide import mapping_items
from ...util.const_json_loader import const_json_loader
from ...util.run_random import SEED_CHARS, SEED_LENGTH


KIND = "SEED_MODE"
LOCKED, UNLOCKED, PLAYED = 0, 1, 2
# RoguelikeTopicSetSeedResponse.ResultCode of the client
SUCCESS, INVALID_LENGTH, INVALID_CHARSET, FUNCTION_CLOSE, FAIL = 0, 1, 2, 4, 6
CODE = pattern(f"[{SEED_CHARS}]{{{SEED_LENGTH}}}")
HISTORY_ROWS = 6


def seed_modes(theme):
    """{activity id: its basic row} of the theme's preset modes; the ended windows of the table do not count."""
    if "activity" not in theme:
        return {}
    basics, table = theme["activity"]["basicDatas"], theme["activity"]["activityTable"]
    return {key: basics[key] for key, _ in table[KIND] if key in basics} if KIND in table else {}


def has_seed_mode(theme_id, activity_id):
    details = const_json_loader[ROGUELIKE_TOPIC_TABLE]["details"]
    return theme_id in details and activity_id in seed_modes(details[theme_id])


def typed_seed(game):
    """Whether a run, or the brief of its settlement, plays a typed seed: it earns no ending records, grades or medals (PRTS)."""
    return "activity" in game and bool(game["activity"])


def refresh_seed_modes(theme, progress):
    """One saved entry per preset mode of the table; a first settled ordinary run unlocks it."""
    rows = seed_modes(theme)
    if not rows and "activity" not in progress:
        return
    if "activity" not in progress:
        progress["activity"] = {}
    if KIND not in progress["activity"]:
        progress["activity"][KIND] = {}
    saved = progress["activity"][KIND]
    for activity_id in [key for key, _ in mapping_items(saved) if key not in rows]:
        del saved[activity_id]
    counts = progress["record"]["modeCnt"]
    for activity_id, row in rows.items():
        mode = row["validMode"]
        explored = mode in counts and counts[mode] > 0
        if activity_id not in saved:
            saved[activity_id] = {"unlockState": {"state": LOCKED, "progress": [0, 1]}, "seed": ""}
        if explored and saved[activity_id]["unlockState"]["state"] == LOCKED:
            saved[activity_id]["unlockState"] = {"state": UNLOCKED, "progress": None}


def _saved(player_data, theme_id, activity_id):
    return player_data["rlv2"]["outer"][theme_id]["activity"][KIND][activity_id]


def _text_problem(theme_id, theme, mode, text):
    parts = text.split(",")
    if len(parts) != 3 or parts[1] != theme_id:
        return FAIL
    if len(parts[0]) != SEED_LENGTH:
        return INVALID_LENGTH
    if not CODE.fullmatch(parts[0]):
        return INVALID_CHARSET
    grades = {str(row["grade"]) for _, row in theme["difficulties"] if row["modeDifficulty"] == mode}
    return SUCCESS if parts[2] in grades else FAIL


def set_seed(player_data, theme_id, activity_id, text):
    """Store the text for the next runs, or clear it with an empty one; returns the result code."""
    if not has_seed_mode(theme_id, activity_id):
        return FUNCTION_CLOSE
    saved = _saved(player_data, theme_id, activity_id)
    if saved["unlockState"]["state"] == LOCKED:
        return FUNCTION_CLOSE
    game = player_data["rlv2"]["current"]["game"]
    if game is not None and game["theme"]:
        return FAIL
    if text:
        theme = const_json_loader[ROGUELIKE_TOPIC_TABLE]["details"][theme_id]
        # A locked difficulty is no problem of the text: the client says so, and createGame refuses it.
        if problem := _text_problem(theme_id, theme, seed_modes(theme)[activity_id]["validMode"], text):
            return problem
    saved["seed"] = text or ""
    return SUCCESS


def can_start(player_data, theme_id, activity_id, mode, predefined_id):
    """Whether a run may start with the seed that is stored for this preset mode."""
    if not has_seed_mode(theme_id, activity_id) or predefined_id:
        return False
    row = seed_modes(const_json_loader[ROGUELIKE_TOPIC_TABLE]["details"][theme_id])[activity_id]
    return row["validMode"] == mode and bool(_saved(player_data, theme_id, activity_id)["seed"])


def start_typed_run(player_data, theme_id, activity_id):
    """The seed of a new run from the stored text."""
    from ...mission.missions import add_mission_totals

    saved = _saved(player_data, theme_id, activity_id)
    if saved["unlockState"]["state"] != PLAYED:
        saved["unlockState"]["state"] = PLAYED
    add_mission_totals(player_data, **{f"Rlv2CreateWithAct:{activity_id}": 1})
    return saved["seed"].split(",")[0]


def seed_text(game, map_seed):
    """The text that plays this run again, empty where the client offers none."""
    theme = const_json_loader[ROGUELIKE_TOPIC_TABLE]["details"][game["theme"]]
    modes = {row["validMode"] for row in seed_modes(theme).values()}
    if game["mode"] not in modes or game["predefined"] or not CODE.fullmatch(map_seed or ""):
        return ""
    return f"{map_seed},{game['theme']},{game['modeGrade']}"


def settle_seed(player_data, progress, brief, *, started):
    """List a settled run among the last ones, and leave the preset mode after a run which played a typed seed."""
    from ...mission.missions import add_mission_totals

    if brief["seed"]:
        record = progress["record"]
        history = record["history"].copy() if "history" in record else []
        history.append({
            "seed": brief["seed"], "bandId": brief["band"], "mode": brief["mode"], "modeGrade": brief["modeGrade"],
            "ending": brief["ending"], "failEnding": "", "result": brief["success"], "endTs": brief["endTs"],
        })
        record["history"] = history[-HISTORY_ROWS:]
    if not typed_seed(brief) or not started:
        return
    activity_id = brief["activity"]
    add_mission_totals(player_data, **{f"Rlv2SettleWithAct:{activity_id}": 1})
    if has_seed_mode(brief["theme"], activity_id):
        _saved(player_data, brief["theme"], activity_id)["seed"] = ""
