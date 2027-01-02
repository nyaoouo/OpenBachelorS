"""act3autochess 卫戍协议:规程: the team of a solo game, from createTeam to the start of its scene.

The running game is `saved(player_data)["run"]`; the scene exists once `run["game"]` is filled.
"""

import base64

from ...const.filepath import CONFIG_JSON
from ...util import run_random
from ...util.const_json_loader import const_json_loader
from ...util.faketime import faketime
from ...util.profile_store import profile_id
from . import effects, game, pieces, state, wire
from .rounds import FAR_SECONDS
from .squad import own_operators, squad_rows
from .wire import PlayerState, TeamState


RESULT_OK, RESULT_REFUSED = 0, 3
PLAYER_STATES = {
    TeamState.INFO_SHOW: PlayerState.INFO_NOT_CONFIRM,
    TeamState.STRATEGY_CHOOSE: PlayerState.STRATEGY_NOT_CHOOSE,
    TeamState.DIY_CHOOSE: PlayerState.DIY_NOT_CHOOSE,
    TeamState.COUNT_DOWN: PlayerState.DIY_CHOSEN,
    TeamState.IN_BATTLE: PlayerState.IN_BATTLE,
}
IGNORED = frozenset()
# Kept beside the run, so that a request does not count as a change of the run the connections hold.
SCENE_ENTRIES = "sceneEntries"


def room_id(saved):
    return saved["run"]["teamId"] if "run" in saved else None


def scene_id(saved):
    """The id of the running game's scene, None before it opens. The client opens no connection to a scene with the
    id of its last one, so each entry from outside gets a new id."""
    if "run" not in saved or saved["run"]["game"] is None:
        return None
    return f"scene_{saved['run']['gameId']}_{saved.get(SCENE_ENTRIES, 0)}"


def server_address(host):
    """Where a client that reached us by `host` finds the listener."""
    config = const_json_loader[CONFIG_JSON]
    own, _, port = config["multiplayer_addr"].rpartition(":")
    return f"{host if config['adaptive'] else own}:{port}"


def token_account(token):
    """The account a server token names, None for a malformed one."""
    name = token.partition(".")[0]
    try:
        return base64.urlsafe_b64decode(name + "=" * (-len(name) % 4)).decode("utf-8") or None
    except ValueError:
        return None


def create_team(player_data, mode_id, host):
    """The reply of createTeam: a new run, unless the mode is closed or a game is running."""
    refused = {"result": RESULT_REFUSED, "team": None}
    if not state.served():
        return refused
    modes = state.season_table()["modeDataDict"]
    if mode_id not in modes or modes[mode_id]["modeType"] != "SINGLE" or not state.mode_open(player_data, mode_id):
        return refused
    saved = state.saved(player_data)
    if "run" in saved and saved["run"]["game"] is not None and not game.finished(saved["run"]["game"]):
        return refused
    run = saved["run"] = _new_run(player_data, mode_id)
    run["address"] = server_address(host)
    return {
        "result": RESULT_OK,
        "team": {"teamId": run["teamId"], "serverAddress": run["address"], "serverToken": run["token"]},
    }


def _new_run(player_data, mode_id):
    seed = run_random.new_run_seed()
    rng = run_random.Random(f"{seed}:setup")
    season, common = state.season_table(), state.common_table()

    stages = season["stageDatasDict"].copy()
    stage_weights = {stage_id: row["weight"] for stage_id, row in stages.items() if mode_id in row["mode"]}
    rounds = season["battleDataDict"][mode_id].copy()
    # The first round with a boss ends the game, a later one is hidden.
    boss_rounds = sorted(int(number) for number, rows in rounds.items() if rows[0]["bossId"])
    bosses = []
    for number in boss_rounds:
        weights = {row["bossId"]: season["bossInfoDict"][row["bossId"]]["weight"] for row in rounds[str(number)]}
        bosses.append(run_random.weighted_sample(rng, weights)[0])

    kinds = season["specialEnemyRandomTypeDict"].copy()
    const = common["constData"]
    rules = state.rules()
    enemy_types = run_random.weighted_sample(
        rng, {kind: row["weight"] for kind, row in kinds.items() if kind != "SPECIAL"},
        rules["specialEnemyNumSingle"] if "specialEnemyNumSingle" in rules else const["specialEnemyNumSingle"],
    )
    schedule = [kind for kind in enemy_types for _ in range(kinds[kind]["countSingle"])]
    schedule += ["SPECIAL"] * (max(len(rounds), const["maxLevelCnt"]) - len(schedule))
    rng.shuffle(schedule)

    bond_info = common["bondInfoDict"]
    active = season["modeDataDict"][mode_id]["activeBondIdList"].copy()
    core = [bond for bond in active if bond_info[bond]["isPower"]]
    first = set(rng.sample(core, len(core) // 2))
    season_bonds, mode = season["bondInfoDict"], season["modeDataDict"][mode_id]
    side = [bond for bond in active if bond not in core and season_bonds[bond]["weight"]]
    counts = rules["absentSideBonds"]
    count = counts[mode["modeDifficulty"]] if mode["modeDifficulty"] in counts else 0
    absent = set(rng.sample(side, min(count, len(side))))

    game_id = f"{rng.getrandbits(64):016x}"
    account = profile_id(player_data.opening_profile_path)
    name = base64.urlsafe_b64encode(account.encode("utf-8")).decode("ascii").rstrip("=")
    return {
        "gameId": game_id, "teamId": f"team_{game_id}", "loadedScene": None,
        "token": f"{name}.{rng.getrandbits(128):032x}", "seed": seed, "modeId": mode_id,
        "stageId": run_random.weighted_sample(rng, stage_weights)[0], "bossId": bosses[0],
        "hiddenBossId": bosses[1] if len(bosses) > 1 else "", "rounds": boss_rounds[0],
        "enemyTypes": enemy_types, "roundTypes": schedule[:len(rounds)],
        "bondGroups": [[bond for bond in core if bond in first], [bond for bond in core if bond not in first]],
        # The bonds without a power that are missing whatever the player chooses.
        "absentBonds": [bond for bond in side if bond in absent],
        "startTs": int(faketime()), "teamState": TeamState.INFO_SHOW, "optionId": 1, "bandId": "",
        # The chosen own operators, and {chessIdentifier: bonds} of them.
        "diy": [], "ownBonds": {}, "countdownEndTs": 0, "bannedBonds": [], "game": None,
    }


def drawn_bans(run, option_id):
    """The bonds of the mode that a game with the bond group `option_id` (1 or 2) loses."""
    # A team made by an older version has no "absentBonds".
    return run["bondGroups"][2 - option_id] + run.get("absentBonds", [])


def banned_bonds(run, option_id):
    """The bonds missing from a game that fights with the bond group `option_id` (1 or 2)."""
    mode = state.season_table()["modeDataDict"][run["modeId"]]
    return mode["inactiveBondIdList"].copy() + drawn_bans(run, option_id)


def is_banned(bonds, banned):
    """An operator leaves with all its core bonds, or without a core bond with all its bonds."""
    info = state.common_table()["bondInfoDict"]
    group = [bond for bond in bonds if info[bond]["isPower"]] or bonds
    return bool(group) and all(bond in banned for bond in group)


def _shop_operators():
    return [(identifier, piece) for identifier, piece in pieces.shop_pieces() if not piece.is_item]


def banned_units(player_data, run, bonds, banned):
    """For each of `bonds` the operators, the player's own included, that the banned bonds take away."""
    operators = [(identifier, piece.bonds) for identifier, piece in _shop_operators()]
    operators += own_operators(player_data, run).items()
    gone = [(identifier, own) for identifier, own in operators if is_banned(own, banned)]
    return [
        {"bondId": bond, "chessIdentifiers": [identifier for identifier, own in gone if bond in own]}
        for bond in bonds
    ]


def card(player_data):
    """The name card fields, named as the team messages name them."""
    status = player_data["status"]
    skin = player_data["nameCardStyle"]["skin"]
    selected = skin["selected"]
    templates = skin["tmpl"]
    return {
        "nickName": status["nickName"], "nickNumber": status["nickNumber"],
        "avatarType": status["avatar"]["type"], "avatarId": status["avatar"]["id"],
        "secretary": status["secretary"], "secretarySkinId": status["secretarySkinId"],
        "secretarySkinSp": status["secretarySkinSp"] if "secretarySkinSp" in status else False,
        "level": status["level"], "nameCardSkinId": selected,
        "nameCardSkinTmpl": templates[selected] if selected in templates else 0,
    }


def strategy(player_data, run):
    uid = player_data["status"]["uid"]
    choices = []
    if run["bandId"]:
        passed = state.season_state(player_data)["band"][run["bandId"]]["passCnt"]
        choices.append({"uid": uid, "bandId": run["bandId"], "passCnt": passed})
    return {"roundFinTs": run["startTs"] + FAR_SECONDS, "currUid": uid, "choices": choices}


def status(player_data, run):
    """The body of the team status message."""
    uid = player_data["status"]["uid"]
    options = [
        {"optionId": option,
         "banned": banned_units(player_data, run, drawn_bans(run, option), banned_bonds(run, option))}
        for option in (1, 2)
    ]
    player = {
        **card(player_data), "uid": uid, "bandId": run["bandId"], "state": PLAYER_STATES[run["teamState"]],
        "joinTs": run["startTs"], "channel": 1, "currentOptionId": run["optionId"], "bannedOptions": options,
        "diyChessIdentifiers": run["diy"],
    }
    scene = {}
    # A nonempty scene in state 8 starts battle automatically, even on a team reconnect after leaving by the door.
    if run["game"] is not None and run["loadedScene"] is None:
        scene = {
            "sceneId": scene_id(state.saved(player_data)), "address": run["address"], "token": run["token"],
        }
    return {
        "endTs": run["startTs"] + FAR_SECONDS, "state": run["teamState"], "modeId": run["modeId"], "ownerUid": uid,
        "enemyTypes": run["enemyTypes"], "bossId": run["bossId"], "players": [player], "scene": scene,
        "strategy": strategy(player_data, run), "stageId": run["stageId"],
    }


def _status_reply(player_data, run):
    return (wire.TEAM_STATUS, status(player_data, run))


def _start_scene(player_data, run):
    run["teamState"] = TeamState.IN_BATTLE
    run["squad"] = squad_rows(player_data)
    run["bannedBonds"] = banned_bonds(run, run["optionId"])
    operators = [
        [identifier, piece.tier] for identifier, piece in _shop_operators()
        if not is_banned(piece.bonds, run["bannedBonds"])
    ]
    operators += [[identifier, pieces.catalog()[identifier].tier] for identifier in run["diy"]]
    game.new_game(run, operators)


def countdown_over(player_data, run, end_ts):
    """The countdown that ends at `end_ts` ran out, unless it was revoked."""
    # A connection that rejoined during the countdown is told even after an older one opened the scene.
    if run["countdownEndTs"] != end_ts or run["teamState"] not in (TeamState.COUNT_DOWN, TeamState.IN_BATTLE):
        return []
    if run["teamState"] == TeamState.COUNT_DOWN:
        _start_scene(player_data, run)
    return [_status_reply(player_data, run)]


def joined(player_data, run):
    if run["teamState"] == TeamState.COUNT_DOWN and faketime() >= run["countdownEndTs"]:
        _start_scene(player_data, run)
    return [_status_reply(player_data, run)]


def _may_choose(player_data, run, band_id):
    bands = state.season_table()["bandDataListDict"]
    return (
        band_id in player_data["autochessPerm"]["band"] and band_id in bands
        and run["modeId"] not in bands[band_id]["inactiveModeIdList"].copy() and effects.band_supported(band_id)
    )


def _own_choice(player_data, run, identifiers):
    """{identifier: bonds} of the chosen own operators that may come along, as many of a tier as allowed."""
    own, banned = own_operators(player_data, run), banned_bonds(run, run["optionId"])
    limits, chosen = state.season_table()["constData"]["diyCharLimitForLevels"], {}
    for identifier in identifiers:
        tier = pieces.catalog()[identifier].tier if identifier in own else None
        count = sum(pieces.catalog()[other].tier == tier for other in chosen)
        if tier is not None and not is_banned(own[identifier], banned) and count < limits[str(tier)]:
            chosen[identifier] = own[identifier]
    return chosen


def handle(player_data, run, message_id, body):
    """The replies to a message on the team connection; anything out of turn gets the team status."""
    stage = run["teamState"]
    if message_id == wire.LEAVE:
        if run["game"] is None:
            del state.saved(player_data)["run"]
        return [(wire.LEFT, {})]
    if message_id == wire.CHOOSE_BONDS and stage == TeamState.INFO_SHOW and body["optionId"] in (1, 2):
        run["optionId"] = body["optionId"]
        return [(wire.BONDS_CHOSEN, body)]
    if message_id == wire.BRIEF_READY and stage == TeamState.INFO_SHOW and body["ready"]:
        run["teamState"] = TeamState.STRATEGY_CHOOSE
    elif (message_id == wire.CHOOSE_BAND and stage == TeamState.STRATEGY_CHOOSE
          and _may_choose(player_data, run, body["bandId"])):
        run.update(bandId=body["bandId"], teamState=TeamState.DIY_CHOOSE)
        return [(wire.BAND_CHOSEN, strategy(player_data, run)), _status_reply(player_data, run)]
    elif message_id == wire.OWN_CHARS and stage == TeamState.DIY_CHOOSE:
        chosen = _own_choice(player_data, run, body["chessIdentifiers"])
        run.update(
            diy=list(chosen), ownBonds={str(identifier): bonds for identifier, bonds in chosen.items()},
            teamState=TeamState.COUNT_DOWN, countdownEndTs=int(faketime()) + state.rules()["countdownSeconds"],
        )
        return [(wire.OWN_CHARS_CHOSEN, {"chessIdentifiers": run["diy"]}), _status_reply(player_data, run)]
    elif message_id == wire.OWN_CHARS_REVOKE and stage == TeamState.COUNT_DOWN:
        run.update(diy=[], ownBonds={}, teamState=TeamState.DIY_CHOOSE)
    return [_status_reply(player_data, run)]
