"""ARK_HUB on LongService, CN 2.8.01."""

import struct


# Total length, main id and sub id are big endian. The length includes this header.
HEAD = struct.Struct(">IIQ")
MAX_BODY = 1 << 23
OK = 100
PING, PONG = (1, 0), (2, 0)
LOGIN, LOGIN_RESP = (4, 4001), (4, 4002)
RECONNECT, RECONNECT_RESP = (4, 4003), (4, 4004)
KICK_OUT = (4, 4006)
ENTER, ENTERED = (8, 0x18FB64DE29CDB), (8, 0x2C89B38B37D3D)
MOVE, SYNC_STATE = (8, 0x2C89B38B32A34), (8, 0x2C89B38B31D8F)
LOGOUT, LEFT = (8, 0x2C89B38B3C3C9), (8, 0x2C89B38B3A5A8)
RECONNECTED = (8, 0x2C89B38B3F32D)
INTERACT, INTERACT_RESP = (8, 0x2C89B38B36055), (8, 0x2C89B38B3D134)
SUBMIT_ACTOR_OP, SUBMIT_ACTOR_RESP = (8, 0x2C89B38B3116D), (8, 0x2C89B38B38CD6)
CHANGE_SCENE, FORCE_POSITION = (8, 0x2C89B38B3B60B), (8, 0x2C89B38B3E70F)
ALTER, TOAST = (8, 0x2C89B38B36462), (8, 0x1FFD3000EE32)
UNITS = (8, 0x2C89B38B3360A)
CREATURES, ENCOUNTER = (8, 0x29854B7C2D119), (8, 0x29854B7C20F13)
DELETE_CREATURES, LIKE_CREATURE = (8, 0x29854B7C264E3), (8, 0x29854B7C28D19)
FOLLOW_CREATURE, SET_SQUADS = (8, 0x29854B7C20B13), (8, 0x29854B7C2CBF4)
CAPTURE_INFO, CAPTURE_INFO_RESP = (8, 0x29854B7C2AD8B), (8, 0x29854B7C2B4DE)
START_CAPTURE, START_CAPTURE_RESP = (8, 0x29854B7C267D7), (8, 0x29854B7C2B07E)
END_CAPTURE, END_CAPTURE_RESP = (8, 0x29854B7C204E8), (8, 0x29854B7C26451)
USE_ITEM, USE_ITEM_RESP = (8, 0x208C328F5B1AB), (8, 0x208C328F5DE74)
SHOP, SHOP_RESP = (8, 0x208C328F5BA6F), (8, 0x208C328F5229C)
BUY, BUY_RESP = (8, 0x208C328F56F2C), (8, 0x208C328F5568F)
JOIN_DUEL, JOIN_DUEL_RESP = (8, 0x29854B7C277BF), (8, 0x29854B7C2A2E2)
DUEL_JOINED, DUEL_STAGE = (8, 0x29854B7C2EF4F), (8, 0x3E546F8FAF4F3)
START_DUEL, START_DUEL_RESP = (8, 0x3E546F8FAA515), (8, 0x3E546F8FA2DCE)
DUEL_LOADED, DUEL_PREPARE = (8, 0x3E546F8FAF090), (8, 0x3E546F8FA9C6E)
DUEL_PREPARED, DUEL_RESULT = (8, 0x3E546F8FAF809), (8, 0x3E546F8FA293A)
LEAVE_DUEL = (8, 0x3E546F8FAD282)
PRESET_TRADE, TRADE_STATE = (8, 0x29854B7C2369E), (8, 0x29854B7C283A3)
TRADES, TRADES_RESP = (8, 0x29854B7C21F3A), (8, 0x29854B7C25F13)
PIXELS = (8, 0x29CE231D62BBD)
PIXEL_TOKEN, PIXEL_TOKEN_RESP = (8, 0x29CE231D603B3), (8, 0x29CE231D60CF6)
PIXEL_UPLOADED = (8, 0x29CE231D674D5)
PUBLISH_PIXEL, PUBLISH_PIXEL_RESP = (8, 0x29CE231D6D615), (8, 0x29CE231D68B8E)
DELETE_PIXEL, DELETE_PIXEL_RESP = (8, 0x29CE231D6D13B), (8, 0x29CE231D67D3E)
SHOW_PIXEL, SHOW_ALBUM_PIXEL = (8, 0x29CE231D6E074), (8, 0x29CE231D63285)
SHOW_PIXEL_NAME, HIDE_PIXEL = (8, 0x29CE231D6CE0C), (8, 0x29CE231D6F1FB)
SETTINGS, SETTINGS_RESP = (8, 0x2C89B38B36054), (8, 0x2C89B38B3DB61)
OUTLOOK, OUTLOOK_RESP = (8, 0x2C89B38B3D83C), (8, 0x2C89B38B3F7A7)
# A request that waits for its reply begins with an id, which the reply repeats.
REQUEST_ID = 4


async def read_frame(reader):
    total, main, sub = HEAD.unpack(await reader.readexactly(HEAD.size))
    if not HEAD.size <= total <= HEAD.size + MAX_BODY:
        raise ValueError(f"Invalid hall frame length {total}")
    return (main, sub), await reader.readexactly(total - HEAD.size)


def frame(kind, body):
    return HEAD.pack(HEAD.size + len(body), *kind) + body


def _varint(value):
    value &= (1 << 64) - 1
    encoded = bytearray()
    while value > 127:
        encoded.append((value & 127) | 128)
        value >>= 7
    encoded.append(value)
    return bytes(encoded)


def message(*values):
    """Encode consecutive protobuf fields, with None for an absent field and a list for a repeated one."""
    data = bytearray()
    for number, value in enumerate(values, 1):
        if value is None:
            continue
        if isinstance(value, list):
            for item in value:
                data += message(*[None] * (number - 1), item)
        elif isinstance(value, int):
            data += _varint(number << 3) + _varint(value)
        elif isinstance(value, float):
            data += _varint(number << 3 | 5) + struct.pack("<f", value)
        else:
            raw = value.encode() if isinstance(value, str) else value
            data += _varint(number << 3 | 2) + _varint(len(raw)) + raw
    return bytes(data)


def int32(value):
    """A signed field as `fields` reads it."""
    return (value + (1 << 31)) % (1 << 32) - (1 << 31)


def lists(body):
    """Read a message into the values of each field, keeping nested messages as bytes."""
    pos = 0

    def number():
        nonlocal pos
        result = 0
        for shift in range(0, 70, 7):
            if pos == len(body):
                break
            b = body[pos]
            pos += 1
            result |= (b & 127) << shift
            if b < 128:
                return result
        raise ValueError("Incomplete hall varint")

    out = {}
    while pos < len(body):
        field, kind = divmod(number(), 8)
        if kind == 0:
            value = number()
        elif kind in (2, 5):
            size = 4 if kind == 5 else number()
            if pos + size > len(body):
                raise ValueError("Incomplete hall message")
            value = body[pos:pos + size]
            pos += size
            if kind == 5:
                value, = struct.unpack("<f", value)
        else:
            raise ValueError(f"Unexpected hall wire type {kind}")
        out.setdefault(field, []).append(value)
    return out


def fields(body):
    """Read a message whose fields come once."""
    return {field: values[-1] for field, values in lists(body).items()}


def numbers(body, field):
    """A repeated number, packed or not."""
    out = []
    for value in lists(body).get(field, ()):
        if isinstance(value, bytes):
            while value:
                size = next(i for i, b in enumerate(value, 1) if b < 128)
                out.append(sum((b & 127) << 7 * i for i, b in enumerate(value[:size])))
                value = value[size:]
        else:
            out.append(value)
    return out
