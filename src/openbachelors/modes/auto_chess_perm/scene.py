"""act3autochess 卫戍协议:规程: the scene connection of a solo game and what the routes ask about it."""

from ...util.faketime import faketime
from ...util.run_random import Random
from . import game, rounds, state, team, wire
from .squad import squad_rows
from .wire import GameState


RESULT_NO_SCENE = 6
STATUS_RUNNING, STATUS_TO_SETTLE = 1, 2
# Messages for the object that keeps the running fight.
STEP_MESSAGES = frozenset({wire.ACTIONS, wire.HISTORY, wire.ENEMY_KILLED})
# What the end of the fight repeats, and the messages of multiplayer.
IGNORED = frozenset({
    *STEP_MESSAGES, wire.ENEMY_ESCAPED, wire.BATTLE_REPORT, wire.WATCH, wire.STOP_WATCH,
    wire.LIKE, wire.CHAT,
})
room_id = team.scene_id


def scene_info(player_data, game_id, host):
    """The reply of getSceneInfo: where to rejoin the running game."""
    saved = state.saved(player_data)
    run = saved.get("run")
    if run is None or run["gameId"] != game_id or run["game"] is None or game.finished(run["game"]):
        return {"result": RESULT_NO_SCENE, "sceneId": "", "address": "", "token": ""}
    saved[team.SCENE_ENTRIES] = saved.get(team.SCENE_ENTRIES, 0) + 1
    run["address"] = team.server_address(host)
    return {"result": 0, "sceneId": room_id(saved), "address": run["address"], "token": run["token"]}


def battle_info(player_data):
    """`battleInfo` of syncInfo, None without a game that has its scene."""
    run = state.saved(player_data).get("run")
    if run is None or run["game"] is None:
        return None
    return {
        "modeId": run["modeId"], "gameId": run["gameId"],
        "status": STATUS_TO_SETTLE if game.finished(run["game"]) else STATUS_RUNNING,
        "curRound": max(run["game"]["round"], 1), "bandId": run["bandId"], "startTs": run["startTs"],
    }


def quit_game(player_data):
    """A game is left for good and waits for settlement; a team without a scene is dropped."""
    saved = state.saved(player_data)
    run = saved.get("run")
    if run is None:
        return
    if run["game"] is None:
        del saved["run"]
    elif not game.finished(run["game"]):
        rounds.finish(run, False)


def _scene_state(player_data, run, loading):
    # Older games started without a snapshot of the deploy page.
    banned, rows = run["bannedBonds"], run.get("squad") or squad_rows(player_data)
    player = {
        "uid": player_data["status"]["uid"], "index": wire.OWN_INDEX,
        "squad": [{**row, "banned": team.is_banned(row["bonds"], banned)} for row in rows],
        "bandId": run["bandId"], "card": team.card(player_data),
        "skin": player_data["autochessPerm"]["skinSelect"],
        "banned": team.banned_units(player_data, run, banned, banned),
    }
    return {
        "modeId": run["modeId"], "stageId": run["stageId"], "bossId": run["bossId"],
        "hiddenBossId": run["hiddenBossId"], "seed": Random(f"{run['seed']}:client").randrange(1, 2 ** 31),
        "uidIndex": wire.OWN_INDEX, "bannedBonds": banned, "players": [player],
        "status": game.status(run, loading), "enemyTypes": run["enemyTypes"],
    }


def joined(player_data, run):
    """The full state for a connection. A client that lost its connection comes back to the scene it has loaded and
    goes on where it was; one that starts afresh loads first."""
    loading = run["loadedScene"] != room_id(state.saved(player_data))
    if loading:
        game.left_fight(run, int(faketime()))
    return [(wire.SCENE_STATE, _scene_state(player_data, run, loading))]


def lockstep(run):
    """The entry of the running fight, None outside of one."""
    if run is None or run["game"] is None or run["game"]["state"] not in (GameState.BATTLE, GameState.BOSS_BATTLE):
        return None
    return rounds.fight_of(run)


def end_lockstep(run, finish, fight):
    """The replies to the end of a fight which the server ends."""
    finish(run, fight, int(faketime()))
    return [(wire.SCENE_STATUS, game.status(run))]


def handle(player_data, run, message_id, body):
    """The replies to a message on the scene connection."""
    now = int(faketime())
    if message_id == wire.LOADED:
        run["loadedScene"] = room_id(state.saved(player_data))
        game.load(run, body["roundEnemies"], now)
        return [(wire.SCENE_STATUS, game.status(run))]
    if message_id == wire.PAUSE:
        # Reason 7 closes the battle without the "connection lost" dialogue.
        return [(wire.SCENE_CLOSED, {"reason": wire.CLOSED_QUIT})]
    if message_id == wire.RESUME:
        return [(wire.SCENE_STATUS, game.status(run))]
    if message_id == wire.QUICK_VIEW:
        return [(wire.QUICK_VIEWS, {})]
    if message_id == wire.WATCH_DEAD:
        return [(wire.WATCHED_DEAD, {
            "requestId": body["requestId"], "uidIndex": wire.OWN_INDEX, "state": run["game"]["state"],
            "preparation": game.preparation(run),
        })]
    return game.handle(run, message_id, body, now)
