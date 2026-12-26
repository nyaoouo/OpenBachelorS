"""act3autochess 卫戍协议:规程: the TCP listener for the team and scene connections of a solo game.

Each message reads the profile and changes its run. Writing a profile takes hundreds of milliseconds, so the
run is saved when its phase changes, when a client has loaded, at 暂离, when a connection ends and when the server
stops.
"""

import asyncio
import json
import logging
import socket
import struct
import sys
import time
from contextlib import asynccontextmanager
from urllib.parse import unquote

from ...const.filepath import CONFIG_JSON, OPENING_SAV_DIRPATH
from ...resource.stock_base import log_unsupported
from ...util.const_json_loader import const_json_loader
from ...util.faketime import faketime
from ...util.player_data import PlayerData
from ...util.profile_store import get_opening_profile_lock, get_opening_profile_path
from . import fight_save, scene, state, team, wire
from .wire import TeamState


JOIN_OK = 0
# For the scene and the team connection: the room does not exist, the token does not fit.
JOIN_MISSING = {scene: 101, team: 601}
JOIN_REFUSED = {scene: 102, team: 602}
# struct linger {on, 0 seconds}
RESET_ON_CLOSE = struct.pack("hh" if sys.platform == "win32" else "ii", 1, 0)
# A client sends a heartbeat every 3 seconds. A fight waits for a silent one, since the client goes on where it was
# when it comes back.
SILENT_SECONDS = 10
# A server that is killed loses at most this much of a fight.
SAVE_SECONDS = 2
logger = logging.getLogger(__name__)
_server = None
_writers = set()
_tasks = set()
# {account: (the run in the profile, the same run with the clicks since)}, both as JSON
_unsaved = {}
# {account: the fight in lockstep it is in}
_lockstep = {}


class _Link:
    def __init__(self, writer):
        self.writer = writer
        # `side` is the module `team` or `scene` once joined.
        self.side = self.account = self.room = self.countdown = None
        self.heard = time.monotonic()

    async def send(self, replies):
        for message_id, body in replies:
            self.writer.write(wire.encode(message_id, body))
        await self.writer.drain()


class _Lockstep:
    """A running fight: a leader round advances by the steps of the server, an ordinary one has a time limit. It stands
    still while its client is away, on disk once the connection is gone."""

    def __init__(self, entry, run, account, key):
        self.account, self.key, self.finish, self.fight = account, key, entry.finish, entry.live(run)
        self.link = self.task = self.saved = None
        fight_save.restore(account, key, self.fight)

    def unsaved(self):
        """What to write, None when nothing changed since the last time."""
        data = fight_save.content(self.key, self.fight)
        if data == self.saved:
            return None
        self.saved = data
        return data

    def save(self):
        if (data := self.unsaved()) is not None:
            fight_save.write(self.account, data)


def _phase(run):
    if run is None:
        return None
    current = run["game"]
    return run["teamState"], current and (current["state"], current["round"])


@asynccontextmanager
async def _profile(account, write=False):
    """The account under the lock of its HTTP routes, with the run as the connections last left it."""
    path = get_opening_profile_path(OPENING_SAV_DIRPATH, account)
    async with get_opening_profile_lock(path):
        player_data = await PlayerData.create(player_id=unquote(account))
        saved = state.saved(player_data)
        stored = json.dumps(saved.get("run"))
        # A route that changed or dropped the run since wins over the clicks not yet saved.
        if account in _unsaved and _unsaved[account][0] == stored:
            saved["run"] = json.loads(_unsaved[account][1])
        phase = _phase(saved.get("run"))
        yield player_data
        run = saved.get("run")
        changed = json.dumps(run)
        if changed != stored and not write and _phase(run) == phase:
            _unsaved[account] = (stored, changed)
            return
        if changed != stored:
            await player_data.save()
        _unsaved.pop(account, None)


async def _write(account):
    if account not in _unsaved:
        return
    try:
        async with _profile(account, write=True):
            pass
    except Exception:
        logger.exception("Could not save a running game")


async def _join(link, body):
    side = scene if body["svrId"].startswith("scene_") else team
    account = team.token_account(body["svrToken"])
    code, replies, run = JOIN_MISSING[side], [], None
    if account is not None and get_opening_profile_path(OPENING_SAV_DIRPATH, account).is_file():
        async with _profile(account) as player_data:
            run = state.saved(player_data).get("run")
            if side.room_id(state.saved(player_data)) == body["svrId"]:
                if run["token"] != body["svrToken"]:
                    code = JOIN_REFUSED[side]
                else:
                    code = JOIN_OK
                    link.side, link.account, link.room = side, account, body["svrId"]
                    replies = side.joined(player_data, run)
    await link.send([(wire.JOIN_DOWN, {"time": int(faketime()), "code": code}), *replies])
    if code == JOIN_OK:
        _watch(link, run)
        if link.side is scene and account in _lockstep:
            _lockstep[account].fight.broken = True


async def _receive(link, message_id, data):
    if message_id not in wire.MESSAGES:
        logger.warning("Unknown message %d of %d bytes", message_id, len(data))
        return
    body = wire.decode(message_id, data)
    if message_id == wire.HEARTBEAT_UP:
        await link.send([(wire.HEARTBEAT_DOWN, body)])
        return
    if message_id == wire.JOIN_UP:
        await _join(link, body)
        return
    if link.side is scene and message_id in scene.STEP_MESSAGES:
        running = _lockstep.get(link.account)
        if running is not None and running.link is link:
            await link.send(running.fight.receive(message_id, body))
        return
    if link.side is None or message_id in link.side.IGNORED:
        return
    async with _profile(link.account, write=message_id in (wire.LOADED, wire.PAUSE)) as player_data:
        saved = state.saved(player_data)
        current = link.side.room_id(saved) == link.room
        if current:
            run = saved["run"]
            replies = link.side.handle(player_data, run, message_id, body)
    if current:
        await link.send(replies)
        _watch(link, run)
    elif message_id == wire.LEAVE:
        # The team connection outlives the settled game, and the client waits for this before it goes home.
        await link.send([(wire.LEFT, {})])


def _start_task(work):
    task = asyncio.create_task(work)
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)
    return task


def _watch(link, run):
    """Start what goes on by itself after an answer: the countdown of the team, a fight in lockstep."""
    if link.side is scene:
        _watch_lockstep(link, run)
    elif run["teamState"] == TeamState.COUNT_DOWN and link.countdown != run["countdownEndTs"]:
        link.countdown = run["countdownEndTs"]
        _start_task(_count_down(link, run["countdownEndTs"]))


def _watch_lockstep(link, run):
    entry, running = scene.lockstep(run), _lockstep.get(link.account)
    if entry is None:
        if running is not None:
            running.task.cancel()
        return
    key = [link.room, run["game"]["round"]]
    if running is None or running.key != key:
        if running is not None:
            running.task.cancel()
        running = _lockstep[link.account] = _Lockstep(entry, run, link.account, key)
        running.task = _start_task(_run_lockstep(running))
    running.link = link


async def _run_lockstep(running):
    account, pause, saved = running.account, state.rules()["bossStepSeconds"], time.monotonic()
    try:
        while not running.fight.over:
            await asyncio.sleep(pause)
            now = time.monotonic()
            if running.link is None:
                running.save()
                return
            if now - running.link.heard < SILENT_SECONDS:
                try:
                    await running.link.send(running.fight.step())
                except ConnectionError:
                    running.link = None
            else:
                running.fight.broken = True
            if now - saved >= SAVE_SECONDS:
                saved = now
                if (data := running.unsaved()) is not None:
                    _start_task(asyncio.to_thread(fight_save.write, account, data))
        async with _profile(account) as player_data:
            run = state.saved(player_data).get("run")
            replies = [] if scene.lockstep(run) is None else scene.end_lockstep(run, running.finish, running.fight)
        if running.link is not None:
            await running.link.send(replies)
    except ConnectionError:
        pass
    except Exception:
        logger.exception("A fight in lockstep broke off")
    finally:
        if _lockstep.get(account) is running:
            del _lockstep[account]


async def _count_down(link, end_ts):
    await asyncio.sleep(max(end_ts - faketime(), 0))
    try:
        async with _profile(link.account) as player_data:
            run = state.saved(player_data).get("run")
            replies = [] if run is None else team.countdown_over(player_data, run, end_ts)
        await link.send(replies)
    except ConnectionError:
        pass
    except Exception:
        logger.exception("Could not start the scene after the countdown")


def _reset(writer):
    """Close a connection the client still wants: it connects again after a reset, but waits for good after an
    orderly close (Server._NetStateChanged)."""
    if not writer.is_closing():
        connection = writer.get_extra_info("socket")._sock
        connection.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, RESET_ON_CLOSE)
        writer.transport.abort()
        # On Windows the transport would shut it down before the close, which is an orderly end.
        connection.close()


async def _serve(reader, writer):
    link = _Link(writer)
    _writers.add(writer)
    try:
        while True:
            message_id, data = await wire.read_frame(reader)
            link.heard = time.monotonic()
            try:
                await _receive(link, message_id, data)
            except ConnectionError:
                raise
            except Exception:
                logger.exception("Could not answer message %d", message_id)
    except (asyncio.IncompleteReadError, ConnectionError):
        pass
    except Exception:
        logger.exception("A game connection was dropped")
        _reset(writer)
    finally:
        _writers.discard(writer)
        writer.close()
        running = _lockstep.get(link.account)
        if running is not None and running.link is link:
            running.link = None
        await _write(link.account)


def listening():
    return _server is not None


async def start_server():
    """Listen where team.server_address sends the clients; a port that cannot be taken gives an overview row."""
    global _server
    config = const_json_loader[CONFIG_JSON]
    address = config["multiplayer_addr"]
    host, _, port = address.rpartition(":")
    if config["adaptive"]:
        host = config["host"]
    try:
        _server = await asyncio.start_server(_serve, host, int(port))
    # The last two: a port that is no number or no port.
    except (OSError, OverflowError, ValueError) as error:
        logger.warning("Could not listen at %s: %s", address, error)
        reason = f"无法监听 {address}（端口可能已被占用），卫戍协议单人模拟无法连接。"
        log_unsupported("auto-chess-perm:port", reason)


async def stop_server():
    global _server
    server, _server = _server, None
    if server is None:
        return
    server.close()
    for running in _lockstep.values():
        running.save()
    for task in _tasks:
        task.cancel()
    for writer in _writers:
        _reset(writer)
    await server.wait_closed()
    for account in list(_unsaved):
        await _write(account)
