"""LongService sessions for a private 奇象巡展 hall. The visit lives in memory, the progress in the profile."""

import asyncio
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass, field
from hashlib import sha256
import json
import secrets
import struct
from urllib.parse import unquote

from ...const.filepath import OPENING_SAV_DIRPATH
from ...util.faketime import faketime
from ...util.helper import get_username_by_token
from ...util.player_data import PlayerData
from ...util.profile_store import get_opening_profile_lock, get_opening_profile_path
from ..listener import Listener, reset
from . import bag, capture, item, pictures, story, trade, wire
from . import duel as duels
from .scene import Hall, pairs
from .wire import fields, frame, lists, message


listener = Listener("ark_hub_addr", "127.0.0.1:8545", "ark-hub:port", "奇象巡展")
HEARTBEAT_MS = 5000
# A battle may load for a minute (maxLoadingTime) without a sign of life.
REJOIN_SECONDS = 90
REQUEST_FAILED, NO_CREATURE, BAG_FULL = 1, 201, 203
# LongServiceErrorCode HallDissolution; the client shows 您已暂离展会 and leaves the hall.
HALL_GONE = 7
ITEM_REWARD, CREATURE_SPAWN, PIXEL_REWARD = 1, 3, 4


@dataclass
class _Visit:
    uid: str
    account: str
    identity: bytes
    player: dict
    token: str = field(default_factory=lambda: secrets.token_hex(16))
    hall: Hall | None = None
    writer: asyncio.StreamWriter | None = None
    timeout: asyncio.TimerHandle | None = None

    def expire_later(self):
        self.timeout = asyncio.get_running_loop().call_later(REJOIN_SECONDS, self.leave)

    def leave(self):
        if self.timeout:
            self.timeout.cancel()
        if _visits.get(self.uid) is self:
            del _visits[self.uid]
        self.hall = None

    def attach(self, writer):
        if self.timeout:
            self.timeout.cancel()
            self.timeout = None
        if self.writer is not None:
            self.writer.close()
        self.writer = writer

    def push(self, kind, body):
        """A message without a request; one that finds no connection is made up for by the reconnect."""
        if self.writer is not None:
            self.writer.write(frame(kind, body))


_visits: dict[str, _Visit] = {}


def prepare(uid: str, secret: str, player: dict) -> None:
    """Reserve one short-lived login after the local HTTP enterHall call."""
    previous = _visits.get(uid)
    if previous is not None:
        previous.leave()
        if previous.writer is not None:
            previous.writer.close()
    visit = _Visit(uid, get_username_by_token(secret), sha256(secret.encode()).digest(), player)
    visit.expire_later()
    _visits[uid] = visit


def in_hall(uid: str) -> bool:
    visit = _visits.get(uid)
    return visit is not None and visit.hall is not None


def listening() -> bool:
    return listener.listening()


def endpoint(host: str) -> tuple[str, int]:
    return listener.endpoint(host)


def _login(kind, body):
    request = fields(body)
    visit = _visits.get(request[1].decode())
    if visit is None:
        return None
    if kind == wire.RECONNECT:
        valid = visit.token.encode() == request.get(2)
    else:
        valid = sha256(request[2]).digest() == visit.identity
    return visit if valid else None


def _welcome(visit, kind, writer):
    visit.attach(writer)
    if kind == wire.LOGIN:
        writer.write(frame(wire.LOGIN_RESP, message(100, HEARTBEAT_MS, visit.token)))
    else:
        writer.write(frame(wire.RECONNECT_RESP, message(100, visit.token)))
        if visit.hall:
            writer.write(frame(wire.RECONNECTED, visit.hall.reconnect()))
            writer.write(frame(wire.SYNC_STATE, visit.hall.step()))
            writer.write(_standing(visit.hall))
            encounter = visit.hall.encounter
            # Its message may be lost with the connection; a client that has the page open stays on it.
            if encounter and not encounter.battle_id:
                writer.write(frame(wire.ENCOUNTER, message(encounter.info())))
            if duel := visit.hall.duel:
                writer.write(frame(wire.DUEL_STAGE, duel.stage()))
                if duel.phase == duels.PREPARE:
                    # The client keeps its reconnect mask until it gets the placement again.
                    placed = message([message(duel.uid, False, duel.placed)])
                    writer.write(frame(wire.DUEL_PREPARED, placed))


@asynccontextmanager
async def _progress(visit):
    """The progress of the visitor under the lock of its HTTP routes, saved when it changed."""
    path = get_opening_profile_path(OPENING_SAV_DIRPATH, visit.account)
    async with get_opening_profile_lock(path):
        player_data = await PlayerData.create(player_id=unquote(visit.account))
        progress = story.saved(player_data)
        before = json.dumps(progress)
        yield progress
        if json.dumps(progress) != before:
            await player_data.save()


async def _enter(visit):
    async with _progress(visit) as progress:
        story.begin_visit(progress)
        answered = trade.answer(progress, visit.uid, int(faketime()))
        visit.hall = Hall(visit.uid, visit.player, progress)
    return frame(wire.ENTERED, visit.hall.enter()) + (frame(wire.TRADE_STATE, answered[1]) if answered else b"")


def _standing(hall):
    units = hall.standing()
    return frame(wire.UNITS, message(units)) if units else b""


def _changed(hall, change, result_page=False):
    """The messages about a change; a result page shows the items itself."""
    out = frame(wire.ALTER, hall.alter(change))
    if "items" in change and not result_page:
        out += frame(wire.TOAST, message(ITEM_REWARD, pairs(change["items"])))
    if "pixel" in change:
        out += frame(wire.PIXELS, pictures.change(hall.progress, int(faketime()), staff=[change["pixel"]]))
        out += frame(wire.TOAST, message(PIXEL_REWARD, None, None, change["pixel"]))
    return out


async def _submit(visit, head, body):
    request, hall = fields(body), visit.hall
    async with _progress(visit) as hall.progress:
        change = story.submit(hall.progress, request[1].decode(), request[2].decode(), int(faketime()))
    # Without a reply the client ends the operation, and away from the trigger its dialog does not start over.
    if change is None:
        return frame(wire.FORCE_POSITION, hall.back())
    done = frame(wire.SUBMIT_ACTOR_RESP, head + message(0))
    if change.pop("capture", False):
        # Set back while the page is still to come, or the collector's talk starts over; it clears the encounter.
        back = frame(wire.FORCE_POSITION, hall.back())
        hall.encounter = capture.guide()
        # The reply blocks the player until the page of the encounter opens.
        return back + done + frame(wire.ENCOUNTER, message(hall.encounter.info()))
    return (_changed(hall, change) if change else b"") + done


async def _move(visit, body):
    hall = visit.hall
    walked, out = hall.move(body), b""
    if hall.grass():
        out += frame(wire.ALTER, hall.alter({"area": True}))
    if hall.meets(walked):
        out += frame(wire.ENCOUNTER, message(hall.encounter.info()))
    return frame(wire.SYNC_STATE, hall.step()) + out


async def _capture_info(visit, head, body):
    unit = visit.hall.units.get(fields(body).get(1))
    if unit is None:
        return frame(wire.CAPTURE_INFO_RESP, head + message(NO_CREATURE))
    visit.hall.encounter = unit.encounter()
    return frame(wire.CAPTURE_INFO_RESP, head + message(wire.OK, visit.hall.encounter.info()))


async def _start_capture(visit, head, body):
    hall = visit.hall
    if hall.encounter is None or bag.is_full(hall.progress):
        code = NO_CREATURE if hall.encounter is None else BAG_FULL
        return frame(wire.START_CAPTURE_RESP, head + message(code))
    hall.encounter.battle_id = secrets.token_hex(8)
    return frame(wire.START_CAPTURE_RESP, head + message(wire.OK, hall.encounter.battle_id))


async def _end_capture(visit, head, body):
    hall, out = visit.hall, b""
    # A request sent again gets the same answer.
    if hall.encounter is not None:
        encounter, hall.encounter = hall.encounter, None
        async with _progress(visit) as hall.progress:
            result = capture.finish(hall.progress, encounter, body, int(faketime()))
        hall.last_reply = result.reply
        # The result page marks a species as new when the collection already counts the catch.
        if result.creatures:
            if encounter.unit:
                _forget(visit, encounter.unit)
            change = bag.change(hall.progress, creatures=map(str, result.creatures), templates=result.templates)
            out = frame(wire.CREATURES, change) + _changed(hall, result.change, result_page=True)
        elif encounter.guide:
            # Still in the guide's trigger, the player would get his talk again at once.
            out = frame(wire.FORCE_POSITION, hall.back())
    return out + frame(wire.END_CAPTURE_RESP, head + (hall.last_reply or b""))


def _forget(visit, number):
    if visit.hall and visit.hall.units.pop(number, None):
        visit.push(wire.UNITS, message(None, [number]))


async def _use_item(visit, head, body):
    hall, now = visit.hall, int(faketime())
    async with _progress(visit) as hall.progress:
        code, unit = item.use(hall.progress, fields(body)[1], hall, now)
    out = b""
    if code == wire.OK:
        change = {"items": True} if unit else {"items": True, "lure": hall.progress["lure"][0]}
        out = frame(wire.ALTER, hall.alter(change))
    if unit:
        out += frame(wire.UNITS, message([unit.appearance()]))
        out += frame(wire.TOAST, message(CREATURE_SPAWN, None, [unit.creature[0]]))
        asyncio.get_running_loop().call_later(unit.until - now, _forget, visit, unit.id)
    return out + frame(wire.USE_ITEM_RESP, head + message(code))


async def _shop(visit, head, body):
    async with _progress(visit) as visit.hall.progress:
        shop = item.shop(visit.hall.progress, body, int(faketime()))
    return frame(wire.SHOP_RESP, head + shop)


async def _buy(visit, head, body):
    hall = visit.hall
    async with _progress(visit) as hall.progress:
        reply, bought = item.buy(hall.progress, body, int(faketime()))
    out = frame(wire.ALTER, hall.alter({"items": True})) if bought else b""
    return out + frame(wire.BUY_RESP, head + reply)


def _bag(change):
    async def handle(visit, body):
        async with _progress(visit) as visit.hall.progress:
            changed = change(visit.hall.progress, body)
        return changed and frame(wire.CREATURES, changed)
    return handle


async def _join_duel(visit, head, body):
    hall = visit.hall
    hall.duel = duels.join(hall.progress, body, hall.card())
    if hall.duel is None:
        return frame(wire.JOIN_DUEL_RESP, head + message(REQUEST_FAILED))
    # The client opens the duel when its state changes, with the duel known by then.
    reply = frame(wire.JOIN_DUEL_RESP, head + message(wire.OK, hall.duel.rules["modeNumId"]))
    return reply + frame(wire.DUEL_JOINED, hall.duel.joined()) + frame(wire.ALTER, hall.alter({}))


async def _start_duel(visit, head, body):
    return frame(wire.START_DUEL_RESP, head + message(wire.OK if visit.hall.duel else REQUEST_FAILED))


async def _duel_loaded(visit, body):
    duel = visit.hall.duel
    if duel and duel.phase == duels.LOADING:
        return _prepare(visit, duel)
    return duel and frame(wire.DUEL_STAGE, duel.stage())


def _prepare(visit, duel):
    now = int(faketime())
    duel.prepare(now)
    asyncio.get_running_loop().call_later(duel.end - now, _time_over, visit, duel, len(duel.rounds))
    return frame(wire.DUEL_STAGE, duel.stage())


def _time_over(visit, duel, number):
    """Begin the round with what is placed; the client fills up the rest."""
    if visit.hall and visit.hall.duel is duel and duel.phase == duels.PREPARE and len(duel.rounds) == number:
        duel.fight(int(faketime()))
        visit.push(wire.DUEL_STAGE, duel.stage())


async def _duel_prepare(visit, body):
    duel = visit.hall.duel
    if not duel or duel.phase != duels.PREPARE:
        return None
    ready, placed = duel.place(body)
    out = frame(wire.DUEL_PREPARED, placed)
    if ready:
        duel.fight(int(faketime()))
        out += frame(wire.DUEL_STAGE, duel.stage())
    return out


async def _duel_result(visit, body):
    duel = visit.hall.duel
    winner = duel and duel.report(body)
    if winner is None:
        return None
    return await _end_duel(visit, winner) if winner else _prepare(visit, duel)


async def _leave_duel(visit, body):
    duel = visit.hall.duel
    return duel and await _end_duel(visit, str(duel.opponents[0][0]), left=True)


async def _end_duel(visit, winner, left=False):
    hall = visit.hall
    duel, hall.duel = hall.duel, None
    # The end page dates the duel by this time.
    duel.end = int(faketime())
    async with _progress(visit) as hall.progress:
        change, templates = duels.finish(hall.progress, duel, winner, left)
    out = frame(wire.DUEL_STAGE, duel.stage())
    if templates:
        out += frame(wire.CREATURES, bag.change(hall.progress, templates=templates))
    return out + _changed(hall, change, result_page=True)


async def _change_scene(visit, body):
    entered = visit.hall.change(body)
    return entered and frame(wire.ENTERED, entered) + _standing(visit.hall)


async def _offer(visit, body):
    async with _progress(visit) as visit.hall.progress:
        trade.offer(visit.hall.progress, body)
        answered = trade.answer(visit.hall.progress, visit.uid, int(faketime()))
        kept = bag.change(visit.hall.progress)
    if answered is None:
        return frame(wire.CREATURES, kept)
    return frame(wire.CREATURES, answered[0]) + frame(wire.TRADE_STATE, answered[1])


async def _trades(visit, body):
    """The requests of other visitors, of which there are none."""
    return frame(wire.TRADES_RESP, message(None, fields(body).get(1, 0)))


async def _upload_token(visit, head, body):
    """Without a token the client says that saving failed; with one it sends the picture over HTTP."""
    async with _progress(visit) as visit.hall.progress:
        credential = pictures.upload_token(visit.hall.progress, body, int(faketime()))
    code = REQUEST_FAILED if credential is None else wire.OK
    return frame(wire.PIXEL_TOKEN_RESP, head + message(code, credential))


async def _publish_picture(visit, head, body):
    number, now = fields(body)[1], int(faketime())
    async with _progress(visit) as visit.hall.progress:
        done = pictures.publish(visit.hall.progress, number, now)
    out = frame(wire.PIXELS, pictures.change(visit.hall.progress, now, altered=[number])) if done else b""
    return out + frame(wire.PUBLISH_PIXEL_RESP, head + message(wire.OK if done else REQUEST_FAILED))


async def _delete_picture(visit, head, body):
    number = fields(body)[1]
    async with _progress(visit) as visit.hall.progress:
        pictures.delete(visit.hall.progress, number)
    out = frame(wire.PIXELS, pictures.change(visit.hall.progress, int(faketime()), deleted=[number]))
    return out + frame(wire.DELETE_PIXEL_RESP, head + message(wire.OK))


def _album(change):
    async def handle(visit, body):
        async with _progress(visit) as visit.hall.progress:
            changed = change(visit.hall.progress, body, int(faketime()))
        return changed and frame(wire.PIXELS, changed)
    return handle


async def _settings(visit, body):
    """The switches of the settings menu, which the client reads back as attributes of the player."""
    chosen = {str(entry.get(1, 0)): entry.get(2, 0) for entry in map(fields, lists(body).get(1, ()))}
    async with _progress(visit) as visit.hall.progress:
        visit.hall.progress["settings"].update(chosen)
    return frame(wire.SETTINGS_RESP, message(wire.OK, pairs(chosen)))


async def _outlook(visit, body):
    request = fields(body)
    look = [request[1].decode(), request[2].decode(), bool(request.get(3, 0))]
    visit.player["charId"], visit.player["skinId"], visit.player["skinSp"] = look
    # The next HTTP refresh of the event makes it the representative, so that the client learns it too.
    async with _progress(visit) as visit.hall.progress:
        visit.hall.progress["look"] = look
    return frame(wire.OUTLOOK_RESP, message(wire.OK, *look))


async def _interact(visit, head, body):
    """Release the client's interaction callback; benches and tables do nothing yet."""
    return frame(wire.INTERACT_RESP, head + message(0))


# Requests wait for a reply that repeats their id, messages do not.
REQUESTS = {
    wire.INTERACT: _interact, wire.SUBMIT_ACTOR_OP: _submit, wire.CAPTURE_INFO: _capture_info,
    wire.START_CAPTURE: _start_capture, wire.END_CAPTURE: _end_capture, wire.USE_ITEM: _use_item, wire.SHOP: _shop,
    wire.BUY: _buy, wire.JOIN_DUEL: _join_duel, wire.START_DUEL: _start_duel, wire.PIXEL_TOKEN: _upload_token,
    wire.PUBLISH_PIXEL: _publish_picture, wire.DELETE_PIXEL: _delete_picture,
}
MESSAGES = {
    wire.MOVE: _move, wire.CHANGE_SCENE: _change_scene, wire.LIKE_CREATURE: _bag(bag.like),
    wire.FOLLOW_CREATURE: _bag(bag.follow), wire.DELETE_CREATURES: _bag(bag.delete), wire.SET_SQUADS: _bag(bag.set_squads),
    wire.DUEL_LOADED: _duel_loaded, wire.DUEL_PREPARE: _duel_prepare, wire.DUEL_RESULT: _duel_result,
    wire.LEAVE_DUEL: _leave_duel, wire.SETTINGS: _settings, wire.OUTLOOK: _outlook,
    wire.PRESET_TRADE: _offer, wire.TRADES: _trades, wire.PIXEL_UPLOADED: _album(pictures.uploaded),
    wire.SHOW_PIXEL: _album(pictures.show("display")), wire.SHOW_ALBUM_PIXEL: _album(pictures.show("album")),
    wire.SHOW_PIXEL_NAME: _album(pictures.show("name")), wire.HIDE_PIXEL: _album(pictures.show("hide")),
}


async def _receive(visit, kind, body):
    if kind == wire.PING:
        return frame(wire.PONG, body + struct.pack(">Q", int(faketime() * 1000)))
    if kind == wire.LOGOUT:
        visit.leave()
        return frame(wire.LEFT, message(1))
    if kind == wire.ENTER:
        if visit.hall is None:
            return await _enter(visit)
        # The client that asks again was started anew and knows of no duel or encounter.
        visit.hall.duel = visit.hall.encounter = None
        return frame(wire.ENTERED, visit.hall.enter()) + _standing(visit.hall)
    if not visit.hall:
        return None
    if kind in REQUESTS:
        return await REQUESTS[kind](visit, body[:wire.REQUEST_ID], body[wire.REQUEST_ID:])
    if kind in MESSAGES:
        return await MESSAGES[kind](visit, body)


async def _serve(reader, writer):
    try:
        kind, body = await asyncio.wait_for(wire.read_frame(reader), REJOIN_SECONDS)
    except TimeoutError:
        return
    if kind not in (wire.LOGIN, wire.RECONNECT):
        return
    visit = _login(kind, body)
    if visit is None:
        if kind == wire.LOGIN:
            writer.write(frame(wire.LOGIN_RESP, message(101)))
            await writer.drain()
            return
        # A refused reconnect is tried again for ever; a kick ends the client's session.
        writer.write(frame(wire.KICK_OUT, message(HALL_GONE)))
        await writer.drain()
        # The client closes by itself; a close from here could reach it before it reads the kick.
        with suppress(TimeoutError):
            await asyncio.wait_for(reader.read(), REJOIN_SECONDS)
        return
    try:
        if visit.hall:
            # A picture may have been uploaded over HTTP since.
            async with _progress(visit) as visit.hall.progress:
                pass
        _welcome(visit, kind, writer)
        await writer.drain()
        while True:
            kind, body = await asyncio.wait_for(wire.read_frame(reader), REJOIN_SECONDS)
            if visit.writer is not writer or _visits.get(visit.uid) is not visit:
                return
            reply = await _receive(visit, kind, body)
            if reply:
                writer.write(reply)
                await writer.drain()
            if kind == wire.LOGOUT:
                return
    except TimeoutError:
        reset(writer)
    finally:
        # A resumed session can already own a new connection when the old one finishes.
        if visit.writer is writer:
            visit.writer = None
            if _visits.get(visit.uid) is visit:
                visit.expire_later()


async def start_server():
    await listener.start(_serve)


async def stop_server():
    await listener.stop()
    for visit in list(_visits.values()):
        visit.leave()
