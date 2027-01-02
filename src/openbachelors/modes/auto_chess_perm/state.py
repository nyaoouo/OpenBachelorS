"""act3autochess 卫戍协议:规程: the season's synced state, its unlocks and its tables."""
from contextvars import ContextVar
from functools import lru_cache

from ...const.filepath import ACTIVITY_TABLE
from ...push_message import message
from ...quest.stage import has_cleared_opening_stage
from ...resource.stock_base import base_version
from ...util.const_json_loader import const_json_loader
from ...util.faketime import faketime
from ...util.profile_store import profile_id
from . import editions

SEASON = "act3autochess"
RULES_DATA = "data/auto_chess_perm.json"
SAVE_KEY = "auto_chess_perm"
PARKED = "auto_chess_editions"
_edition = ContextVar("auto_chess_edition", default=None)


def edition_id(player_data):
    return player_data.extra_save.save_obj.get(PARKED, {}).get("active")


def bind(player_data):
    """Bind this account at a request or scene entry, including outside a publication context."""
    _edition.set(edition_id(player_data))


def bound_edition():
    return _edition.get()


def activity_rewards():
    """The historical edition's certification track, if it has one."""
    if editions.EDITIONS.get(bound_edition()):
        data = rules()
        if "activityRewards" in data:
            return data["activityRewards"]


def select_edition(player_data):
    """A vanished edition must be parked even mid-fight. A normal change waits for a safe login."""
    from ..season_choice import season_choice
    from . import server
    from .wire import GameState

    bind(player_data)
    previous = edition_id(player_data)
    forced = previous and not editions.active_choice(previous)
    choice = season_choice(editions.MODE)
    selected = None if forced else editions.active_choice(choice)
    if choice and not selected and not forced:
        return
    if selected == previous:
        return
    extra = player_data.extra_save.save_obj
    store = extra.get(SAVE_KEY, {})
    account = profile_id(player_data.opening_profile_path)
    if not forced:
        if server.busy(account):
            return
        run = store.get("run")
        if run and run["game"] is None:
            del store["run"]
        elif run and run["game"]["state"] in (GameState.BATTLE, GameState.BOSS_BATTLE, GameState.SETTLE):
            return
    server.park(account, store)
    parked = extra.setdefault(PARKED, {})
    old = parked.get("active") or "current"
    other = parked.pop(selected or "current", {})
    leaving = parked[old] = {"saved": extra.pop(SAVE_KEY, {})}
    if "autochessPerm" in player_data:
        # OverlayJson merges children. Replace once so old slot ids cannot leak into the new squad.
        perm = player_data["autochessPerm"].copy()
        for key in ("band", "latestVersion"):
            if key in perm:
                leaving[key] = perm[key]
                perm[key] = other.get(key, perm[key] if key == "latestVersion" else {})
        seasons = perm.get("seasons", {})
        if SEASON in seasons:
            leaving["season"] = seasons.pop(SEASON)
        if "season" in other:
            seasons[SEASON] = other["season"]
        if "shop" in perm:
            leaving["seasonShop"] = perm["shop"].get("seasonShop", {})
            perm["shop"]["seasonShop"] = other.get("seasonShop", {})
        del player_data["autochessPerm"]
        player_data["autochessPerm"] = perm
    extra[SAVE_KEY] = other.get("saved", {})
    parked["active"] = selected
    bind(player_data)


def common_table():
    return const_json_loader[ACTIVITY_TABLE]["autoChessData"]


def current_version():
    """The season's version of this moment, None while the served tables do not run it."""
    if edition := editions.EDITIONS.get(bound_edition()):
        return edition.version
    activities = const_json_loader[ACTIVITY_TABLE]["activity"]["AUTOCHESS"]
    if SEASON not in activities:
        return None
    now = int(faketime())
    # The local solo season stays open after its official window.
    versions = (
        (row["startTime"], key) for key, row in common_table()["versionInfoDict"]
        if row["activityId"] == SEASON and row["startTime"] <= now and key in activities[SEASON]
        and not editions.by_version(key)
    )
    return max(versions, default=(0, None))[1]


@lru_cache(maxsize=4)
def _tables(resources, version):
    from .versions import adapt

    if edition := editions.by_version(version):
        return editions.tables(edition)[:2]
    seasons = const_json_loader[ACTIVITY_TABLE]["activity"]["AUTOCHESS"][SEASON]
    known = const_json_loader[RULES_DATA]
    if version in known:
        return seasons[version], known[version]
    return adapt(common_table(), seasons, known, version)


def served():
    """Whether the current version has a playable season."""
    return current_version() is not None and season_table() is not None


def season_table():
    return _tables(base_version(), current_version())[0]


def rules():
    return _tables(base_version(), current_version())[1]


def band_data():
    """The display and unlock rows for this version's strategies."""
    data = rules()
    return data["bandDataDict"] if "bandDataDict" in data else common_table()["bandDataDict"]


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
    bind(player_data)
    if bound_edition() and not editions.EDITIONS.get(bound_edition()):
        # A non-login refresh after a downgrade must not migrate the old run in place.
        return False
    version = current_version()
    if version is None or season_table() is None:
        return False
    common = common_table()
    skin = common["skinConsts"]["defaultAutoChessSkinId"]
    perm = _fill(player_data, {"autochessPerm": {}})["autochessPerm"]
    _fill(perm, {
        "trainingModeFin": {}, "band": {}, "latestVersion": version, "skinSelect": skin,
        "skins": {skin: {"unlockTs": 0, "voiceLan": "NONE"}}, "globalBan": False,
        "shop": {"permShop": {"coin": 0, "info": [], "progressInfo": {}}, "seasonShop": {}}, "seasons": {},
    })
    shop_id = season_table()["seasonShop"]["shopId"]
    shops = perm["shop"]["seasonShop"]
    balance = perm["shop"]["permShop"]["coin"] if shop_id not in shops and not activity_rewards() else 0
    _fill(shops, {shop_id: {
        "coin": balance, "info": [], "progressInfo": {}, "coinUsed": 0, "mainRewardRecv": [],
    }})
    state = _fill(perm["seasons"], {SEASON: {}})[SEASON]
    _fill(state, {
        "versionId": version, "chessSquad": {}, "mode": {}, "band": {}, "protectTs": -1, "trophyNum": 0,
        "farmCoin": 0, "soldOut": False, "missionPoint": {"point": 0, "recv": []}, "scene": {"lastMate": []},
    })
    if perm["latestVersion"] != version:
        perm["latestVersion"] = version
    if state["versionId"] != version:
        from .versions import migrate

        migrate(player_data, state)
        state["versionId"] = version
    bands = season_table()["bandDataListDict"]
    for band_id, _ in band_data():
        if band_id in bands:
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


def required_wins(mode_id):
    """Clears of the preceding solo level needed for this one."""
    data = rules()
    if "requiredWins" in data and mode_id in data["requiredWins"]:
        return data["requiredWins"][mode_id]
    return 1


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
            earned = trained if previous_level is None else modes[previous_level]["completeCnt"] >= required_wins(mode_id)
            previous_level = mode_id
        # Never taken back: settlement may open a level ahead of this chain.
        if earned and not modes[mode_id]["unlock"]:
            modes[mode_id]["unlock"] = True
            opened.append(mode_id)
    return opened
