import re
from dataclasses import dataclass
from functools import lru_cache
from hashlib import md5, sha256
from struct import error as StructError, pack_into, unpack_from

from . import gacha_bundle, gacha_linkage_asset as unity
from .helper import get_asset_filename
from .resource_inputs import AssetInput, Digest
from .resource_patch import AddBundle, AddressEdit, BundleIndexEdit, ResourcePatchError
from .resource_patch_fields import _pack_member
from .resource_patch_index import AssetRoute, BundleRoute
from .resource_patch_professions import _object_name, _objects, _string_end
from .stock_base import PARSE_ERRORS

DONOR_ARCHIVE_VERSION = "26-06-23-12-12-11_556baa"
DONOR_MEMBER = "spritepack/ui_zone_home_theme_crisis_v2_season_5_1.ab"
DONOR_MD5 = "1eaf169c0b75f1f07ac7f5e9f4f9e857"
DONOR_TRANSPORT_SIZE = 421833
DONOR_MEMBER_SIZE = 452411
DONOR_TOKEN = "crisis_v2_season_5_1"
SLOT_SIZES = {"list": (253, 500), "detail": (478, 360)}

TEXTURE_2D, SPRITE, ASSET_BUNDLE = 28, 213, 142
ASTC_MAGIC = b"\x13\xab\xa1\x5c"
ASTC_FORMATS = {(6, 6): 50, (5, 5): 49}
DONOR_SIDE = 1024
DONOR_FORMAT = 49
STEM_PATTERN = re.compile(r"[a-z0-9_]{1,48}")
CAB_PATTERN = re.compile(rb"CAB-[0-9a-f]{32}")
POSITION_CHANNEL = (0, 0, 0, 3)  # stream, offset, float32, three components
UV_CHANNEL = (1, 0, 0, 2)
UV_CHANNEL_INDEX = 4
CHANNEL_COUNT = 14


@dataclass(frozen=True)
class CoverNames:
    token: str
    bundle: str
    address: str
    asset: str
    path: str


def donor_input(platform: str = "Android") -> AssetInput:
    return AssetInput(
        platform, DONOR_ARCHIVE_VERSION, get_asset_filename(DONOR_MEMBER),
        complete_members=((DONOR_MEMBER, Digest("md5", DONOR_MD5, DONOR_MEMBER_SIZE)),),
        transport_size=DONOR_TRANSPORT_SIZE,
    )


def cover_names(stem: str) -> CoverNames:
    if not isinstance(stem, str):
        raise TypeError("A cover stem must be a string")
    if not STEM_PATTERN.fullmatch(stem):
        raise ValueError(f"Invalid cover stem: {stem!r}")
    token = "lh" + sha256(stem.encode()).hexdigest()[:18]
    address = f"arts/ui/stage/hometheme/{token}"
    return CoverNames(token, f"spritepack/ui_zone_home_theme_{token}.ab", address, token, f"dyn/{address}.png")


def _pair(value, allowed):
    return type(value) is tuple and len(value) == 2 and all(type(item) is int for item in value) and value in allowed


def _astc_header(block, size):
    width, height = (side.to_bytes(3, "little") for side in size)
    return ASTC_MAGIC + bytes((*block, 1)) + width + height + b"\x01\x00\x00"


def _astc_length(block, size):
    return 16 + -(-size[0] // block[0]) * -(-size[1] // block[1]) * 16


def _refuse(what):
    return ResourcePatchError(f"Cover donor layout is not as pinned: {what}")


def _directory_nodes(directory):
    count, = unpack_from(">I", directory)
    at, nodes = 4, []
    for _ in range(count):
        offset, size, flags = unpack_from(">QQI", directory, at)
        end = directory.index(0, at + 20)
        nodes.append((at, offset, size, bytes(directory[at + 20:end])))
        at = end + 1
    if at != len(directory):
        raise _refuse("bundle directory")
    return nodes


def _only(cabinet, class_id, what):
    found = list(_objects(cabinet, class_id))
    if len(found) != 1:
        raise _refuse(what)
    return found[0]


def _texture_layout(cabinet, cab, stream_size):
    row, start, size = _only(cabinet, TEXTURE_2D, "Texture2D")
    fields = _string_end(cabinet, start)
    path = cabinet.index(b"archive:/", fields, start + size)
    expected = f"archive:/{cab}/{cab}.resS".encode()
    complete = 16 * (-(-DONOR_SIDE // 5)) ** 2
    if not (
        _object_name(cabinet, start) == DONOR_TOKEN
        and unpack_from("<ii", cabinet, fields + 8) == (DONOR_SIDE, DONOR_SIDE)
        and unpack_from("<I", cabinet, fields + 16)[0] == complete == stream_size
        and unpack_from("<ii", cabinet, fields + 24) == (DONOR_FORMAT, 1)
        and unpack_from("<QI", cabinet, path - 16) == (0, complete)
        and cabinet[path - 4:path + len(expected)] == len(expected).to_bytes(4, "little") + expected
        and path + ((len(expected) + 3) & ~3) == start + size
    ):
        raise _refuse("Texture2D")
    return row, fields, path


def _sprite_layout(cabinet, texture_id):
    row, start, size = _only(cabinet, SPRITE, "Sprite")
    base = _string_end(cabinet, start)
    side = float(DONOR_SIDE)
    rect = unpack_from("<4f", cabinet, base)
    ppu, = unpack_from("<f", cabinet, base + 40)
    if not (
        _object_name(cabinet, start) == DONOR_TOKEN
        and rect == (0, 0, side, side) and unpack_from("<6f", cabinet, base + 16) == (0,) * 6 and ppu > 0
        and unpack_from("<2f", cabinet, base + 44) == (0.5, 0.5) and cabinet[base + 56] == 0
        and unpack_from("<IiqiqiqI", cabinet, base + 84) == (0, 0, 0, 0, texture_id, 0, 0, 0)
    ):
        raise _refuse("Sprite header")
    count, first, indices, topology, base_vertex, first_vertex, vertices = unpack_from("<I6I", cabinet, base + 128)
    if count != 1 or (first, topology, base_vertex, first_vertex) != (0, 0, 0, 0) or vertices < 4 or indices % 3:
        raise _refuse("Sprite submesh")
    index_at = base + 184
    if indices < 6 or unpack_from("<I", cabinet, index_at - 4)[0] != 2 * indices:
        raise _refuse("Sprite indices")
    vertex_at = index_at + ((2 * indices + 3) & ~3)
    channels = [unpack_from("<4B", cabinet, vertex_at + 8 + 4 * i) for i in range(CHANNEL_COUNT)]
    data_size, = unpack_from("<I", cabinet, vertex_at + 8 + 4 * CHANNEL_COUNT)
    data_at = vertex_at + 12 + 4 * CHANNEL_COUNT
    uv_offset = (12 * vertices + 15) & ~15
    if not (
        unpack_from("<2I", cabinet, vertex_at) == (vertices, CHANNEL_COUNT)
        and channels[0] == POSITION_CHANNEL and channels[UV_CHANNEL_INDEX] == UV_CHANNEL
        and all(channel[3] == 0 for i, channel in enumerate(channels) if i not in (0, UV_CHANNEL_INDEX))
        and data_size == uv_offset + 8 * vertices
    ):
        raise _refuse("Sprite vertices")
    render = data_at + ((data_size + 3) & ~3)
    if unpack_from("<I", cabinet, render)[0] != 0:
        raise _refuse("Sprite bind poses")
    rect_at = render + 4
    if not (
        unpack_from("<2f", cabinet, rect_at + 16) == unpack_from("<2f", cabinet, rect_at)
        and unpack_from("<2f", cabinet, rect_at + 24) == (-1, -1)
        and unpack_from("<I", cabinet, rect_at + 32)[0] == 64
        and unpack_from("<4f", cabinet, rect_at + 36) == (ppu, side / 2, ppu, side / 2)
    ):
        raise _refuse("Sprite render data")
    tail = rect_at + 56
    paths, = unpack_from("<I", cabinet, tail)
    tail += 4
    for _ in range(paths):
        tail += 4 + 8 * unpack_from("<I", cabinet, tail)[0]
    if unpack_from("<I", cabinet, tail)[0] != 0 or tail + 4 != start + size:
        raise _refuse("Sprite outline")
    # The first donor triangle that has area fixes the winding of the new quad.
    positions = [unpack_from("<3f", cabinet, data_at + 12 * i) for i in range(vertices)]
    winding = 0
    for corner in range(0, indices, 3):
        a, b, c = (positions[unpack_from("<H", cabinet, index_at + 2 * (corner + i))[0]] for i in range(3))
        winding = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if winding:
            break
    if not winding:
        raise _refuse("Sprite triangles")
    return {
        "base": base, "ppu": ppu, "vertices": vertices, "indices": indices, "index_at": index_at,
        "data_at": data_at, "uv_at": data_at + uv_offset, "rect_at": rect_at, "clockwise": winding < 0,
    }


def _check_donor(member):
    if not isinstance(member, bytes):
        raise ResourcePatchError("Cover donor is not the pinned bundle")
    header, directory, cabinet, stream_at, name, fields, path, sprite = _donor_layout(member)
    return header, bytearray(directory), bytearray(cabinet), stream_at, name, fields, path, dict(sprite)


@lru_cache(maxsize=1)
def _donor_layout(member):
    if not (len(member) == DONOR_MEMBER_SIZE and md5(member).hexdigest() == DONOR_MD5):
        raise ResourcePatchError("Cover donor is not the pinned bundle")
    try:
        header, directory, data = gacha_bundle.read_bundle(member)
        directory, data = bytearray(directory), bytes(data)
        nodes = _directory_nodes(directory)
        if len(nodes) != 2:
            raise _refuse("bundle nodes")
        (_, offset, size, name), (stream_at, stream_offset, stream_size, stream_name) = nodes
        found = CAB_PATTERN.fullmatch(name)
        if not (
            found and offset == 0 and stream_offset == size and stream_name == name + b".resS"
            and size + stream_size == len(data)
        ):
            raise _refuse("bundle nodes")
        cabinet = bytearray(data[:size])
        cab = name.decode()
        token = DONOR_TOKEN.encode()
        # The cabinet's own size sits in its header.
        if (
            unpack_from(">I", cabinet, 8)[0] != 22 or unpack_from(">Q", cabinet, 24)[0] != size
            or unity.object_rows(cabinet)[3] != 3
            or (data.count(token), directory.count(token), data.count(name), directory.count(name)) != (6, 0, 2, 2)
        ):
            raise _refuse("serialized file")
        texture_row, fields, path = _texture_layout(cabinet, cab, stream_size)
        sprite = _sprite_layout(cabinet, unpack_from("<q", cabinet, texture_row)[0])
        _, bundle_start, _ = _only(cabinet, ASSET_BUNDLE, "AssetBundle")
        if _object_name(cabinet, bundle_start) != DONOR_MEMBER:
            raise _refuse("AssetBundle name")
    except ResourcePatchError:
        raise
    except (*PARSE_ERRORS, StructError, UnicodeDecodeError) as error:
        raise ResourcePatchError("Cover donor could not be parsed") from error
    return header, bytes(directory), bytes(cabinet), stream_at, name, fields, path, sprite


def _make_member(donor_member, names, stem, astc, block, size):
    header, directory, cabinet, stream_at, cab, fields, path, sprite = _check_donor(donor_member)
    width, height = size
    payload = astc[16:]
    pack_into("<ii", cabinet, fields + 8, width, height)
    pack_into("<I", cabinet, fields + 16, len(payload))
    pack_into("<i", cabinet, fields + 24, ASTC_FORMATS[block])
    pack_into("<I", cabinet, path - 8, len(payload))
    pack_into(">Q", directory, stream_at + 8, len(payload))

    base, rect_at, ppu = sprite["base"], sprite["rect_at"], sprite["ppu"]
    pack_into("<4f", cabinet, base, 0, 0, width, height)
    cabinet[base + 60:base + 76] = sha256(b"obs-cover-render-key/" + stem.encode()).digest()[:16]
    pack_into("<4f", cabinet, rect_at, 0, 0, width, height)
    pack_into("<2f", cabinet, rect_at + 16, 0, 0)
    pack_into("<4f", cabinet, rect_at + 36, ppu, width / 2, ppu, height / 2)
    half = width / 2 / ppu, height / 2 / ppu
    corners = (
        (-half[0], -half[1], 0, 0), (-half[0], half[1], 0, 1), (half[0], half[1], 1, 1), (half[0], -half[1], 1, 0),
    )
    for i in range(sprite["vertices"]):
        x, y, u, v = corners[i if i < 4 else 0]
        pack_into("<3f", cabinet, sprite["data_at"] + 12 * i, x, y, 0)
        pack_into("<2f", cabinet, sprite["uv_at"] + 8 * i, u, v)
    triangles = ((0, 1, 2), (0, 2, 3)) if sprite["clockwise"] else ((0, 2, 1), (0, 3, 2))
    cabinet[sprite["index_at"]:sprite["index_at"] + 2 * sprite["indices"]] = bytes(2 * sprite["indices"])
    for i, index in enumerate(index for triangle in triangles for index in triangle):
        pack_into("<H", cabinet, sprite["index_at"] + 2 * i, index)

    token, old = names.token.encode(), DONOR_TOKEN.encode()
    cabinet = cabinet.replace(old, token)
    new_cab = b"CAB-" + sha256(cabinet + payload).hexdigest()[:32].encode()
    cabinet = cabinet.replace(cab, new_cab)
    directory = directory.replace(cab, new_cab)
    if _object_name(cabinet, _only(cabinet, ASSET_BUNDLE, "AssetBundle")[1]) != names.bundle:
        raise _refuse("AssetBundle name")
    return _pack_member(names.bundle, header, directory, cabinet + payload)


def cover_edits(
    donor_member: bytes, stem: str, astc: bytes, block: tuple[int, int], size: tuple[int, int],
) -> tuple[AddBundle, BundleIndexEdit, AddressEdit]:
    names = cover_names(stem)
    if not _pair(block, ASTC_FORMATS):
        raise ResourcePatchError(f"Unsupported cover ASTC block: {block!r}")
    if not _pair(size, SLOT_SIZES.values()):
        raise ResourcePatchError(f"Unsupported cover slot size: {size!r}")
    if not (
        isinstance(astc, bytes) and astc[:16] == _astc_header(block, size) and len(astc) == _astc_length(block, size)
    ):
        raise ResourcePatchError("Cover ASTC data does not match its block and slot size")
    member = _make_member(donor_member, names, stem, astc, block, size)
    return (
        AddBundle(names.bundle, member),
        BundleIndexEdit(names.bundle, None, BundleRoute(names.bundle, direct=())),
        AddressEdit(names.address, None, AssetRoute(names.address, names.bundle, names.asset, names.path)),
    )
