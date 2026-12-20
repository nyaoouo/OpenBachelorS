import json
from dataclasses import replace
from hashlib import sha256
from math import copysign
from struct import pack, pack_into, unpack_from

from . import gacha_bundle, gacha_linkage_asset as unity, gacha_professions as professions, stock_base as stock
from .gacha_history import IndexPrefix
from .gacha_schedule import OPEN_WINDOW
from .resource_patch import AddBundle, AddressEdit, BundleIndexEdit
from .resource_patch_fields import _pack_member

ASTC_HEADER_SIZE = 16
ASTC_BLOCK_SIZE = 5
ASTC_5X5 = 49  # The donor uses this format for both opaque and alpha textures.
RGBA32 = 4
DOUBLE_COUNTER_RULE = 9  # Client GachaRuleType.DOUBLE enables the donor's count panel.
MAX_TEXTURE_SIDE = 2048
LAYER_NODES = {"illust_2": "char1", "page_2": "char2", "up_title": "up"}


def _extend_table(source, pools):
    root = stock.target(source, 0)
    vtable = root - unpack_from("<i", source, root)[0]
    slot_count = (unpack_from("<H", source, vtable)[0] - 4) // 2
    if not 11 <= slot_count <= 19:
        raise stock.StockError("当前寻访表的字段布局无法用于坚如磐石。")
    old_slots = [stock.field(source, root, slot) for slot in range(slot_count)]
    old_rows = [stock.target(source, pos) for pos in stock.vector_slots(source, old_slots[0])]
    if not old_rows:
        raise stock.StockError("当前寻访表没有卡池列表。")
    donor_pool_id = professions.DONOR_ADDRESS.rsplit("/", 1)[1].upper()
    donor_row = next((row for row in old_rows if stock.string(source, stock.field(source, row, 0)) == donor_pool_id), None)
    if donor_row is None or stock.uint(source, stock.field(source, donor_row, 14)) != DOUBLE_COUNTER_RULE:
        raise stock.StockError("当前职业池模板不支持原生累计次数面板。")

    prefix = IndexPrefix()
    slots = [4 * (i + 1) if position is not None else 0 for i, position in enumerate(old_slots)]
    root = prefix.table(4 * (slot_count + 1), *slots)
    prefix.link(0, root)
    vector = prefix.vector([0] * (len(old_rows) + len(pools)))
    prefix.link(root + slots[0], vector)
    # The root's field 10 is the boolean controlling the log button. Its other fields are offsets.
    reused = [(vector + 4 * (i + 1), row) for i, row in enumerate(old_rows)]
    for i, position in enumerate(old_slots[1:], 1):
        if position is None:
            continue
        if i == 10:
            prefix.data[root + slots[i]] = source[position]
        else:
            reused.append((root + slots[i], stock.target(source, position)))

    layout = (4, 8, 16, 24, 32, 36, 0, 40, 44, 12, 0, 0, 0, 0, 48)
    vtable_size = (4 + 2 * len(layout) + 3) & ~3
    for i, pool in enumerate(pools, len(old_rows)):
        # GachaPoolClientData contains pairs of int64 timestamps.
        prefix.data.extend(bytes((-len(prefix.data) - vtable_size) % 8))
        row = prefix.table(52, *layout)
        prefix.link(vector + 4 * (i + 1), row)
        guarantee = 0 if pool.id == professions.PROGRESSION.id else professions.GUARANTEE_COUNT
        pack_into("<iiqq", prefix.data, row + 8, pool.index, guarantee, *OPEN_WINDOW)
        pack_into("<ii", prefix.data, row + 44, 1, DOUBLE_COUNTER_RULE)
        fields = ((4, pool.id), (32, pool.title), (36, f"本地{pool.label}寻访"), (40, "未出六星"))
        for offset, value in fields:
            prefix.link(row + offset, prefix.string(value))
    prefix.data.extend(bytes(-len(prefix.data) % 8))
    for slot, offset in reused:
        prefix.link(slot, len(prefix.data) + offset)
    return prefix.data + source


def _objects(cabinet, class_id):
    _, classes, first, count = unity.object_rows(cabinet)
    base, = unpack_from(">Q", cabinet, 32)
    for row in range(first, first + count * unity.OBJECT_SIZE, unity.OBJECT_SIZE):
        _, offset, size, type_id = unpack_from(unity.OBJECT_FORMAT, cabinet, row)
        if classes[type_id] == class_id:
            yield row, base + offset, size


def _string_end(data, start):
    return start + ((stock.uint(data, start) + 7) & ~3)


def _object_name(data, start):
    return data[start + 4:start + 4 + stock.uint(data, start)].decode()


def _append_object(cabinet, row, record):
    base, = unpack_from(">Q", cabinet, 32)
    cabinet.extend(bytes(-len(cabinet) % 8))
    pack_into("<QI", cabinet, row + 8, len(cabinet) - base, len(record))
    cabinet.extend(record)
    pack_into(">Q", cabinet, 24, len(cabinet))


def _hide_donor_previews(cabinet):
    # The click buttons carry RecruitGachaCharButton for the donor's two operators.
    previews = {b"spine_container", b"flag_container", b"flag_container_2", b"click_button (1)", b"click_button (2)"}
    for _, start, size in _objects(cabinet, 1):
        components = stock.uint(cabinet, start)
        name = start + 8 + components * 12
        length = stock.uint(cabinet, name)
        value = bytes(cabinet[name + 4:name + 4 + length])
        if value not in previews:
            continue
        if name + ((length + 7) & ~3) + 3 != start + size:
            raise stock.StockError("职业池模板的预览控件布局与预期不符。")
        cabinet[start + size - 1] = 0
        previews.remove(value)
    if previews:
        raise stock.StockError("职业池模板缺少已知的预览控件。")


def add_pools(name, member, pools):
    header, directory, cabinet = gacha_bundle.read_bundle(member)
    if unpack_from(">IQQ", directory) != (1, 0, len(cabinet)):
        raise stock.StockError("当前寻访表资源包的目录布局不符。")
    row, start, size = stock.only(list(_objects(cabinet, 49)), "寻访表 TextAsset")
    name_end = start + ((stock.uint(cabinet, start) + 7) & ~3)
    length = stock.uint(cabinet, name_end)
    if length + name_end + 4 != start + size or length <= stock.PAYLOAD_OFFSET:
        raise stock.StockError("当前寻访表 TextAsset 长度不符。")
    payload = _extend_table(bytes(cabinet[name_end + 4 + stock.PAYLOAD_OFFSET:start + size]), pools)
    # This generated local table has no publisher signature.
    new_record = cabinet[start:name_end] + pack("<I", stock.PAYLOAD_OFFSET + len(payload))
    new_record += bytes(stock.PAYLOAD_OFFSET) + payload
    _append_object(cabinet, row, new_record)
    directory = bytearray(directory)
    pack_into(">Q", directory, 12, len(cabinet))
    return _pack_member(name, header, directory, cabinet)


def _astc_pixels(artwork, width, height):
    block = ASTC_BLOCK_SIZE
    header = (
        b"\x13\xab\xa1\x5c" + bytes((block, block, 1))
        + width.to_bytes(3, "little") + height.to_bytes(3, "little") + b"\x01\x00\x00"
    )
    size = ((width + block - 1) // block) * ((height + block - 1) // block) * 16
    if artwork[:ASTC_HEADER_SIZE] != header or len(artwork) != ASTC_HEADER_SIZE + size:
        raise stock.StockError("职业池的 ASTC 卡面与原生纹理尺寸或格式不匹配。")
    return memoryview(artwork)[ASTC_HEADER_SIZE:]


def _artwork_geometry(path, sprite_layers):
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return None
    try:
        layers = json.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError) as error:
        raise stock.StockError("职业池的图层布局不是有效的 UTF-8 JSON。") from error
    if not isinstance(layers, dict) or not sprite_layers <= layers.keys() <= sprite_layers | {"up"}:
        raise stock.StockError("自建卡池的图层布局与素材不符。")
    geometry = {}
    for name in ("char1", "char2", "up"):
        if name not in layers:
            continue
        layer = layers[name]
        if not isinstance(layer, dict) or "rect" not in layer or layer.keys() - {"rect", "scale"}:
            raise stock.StockError(f"职业池的图层 {name} 只能含 rect 和可选的 scale。")
        rect, scale = layer["rect"], layer.get("scale", 1)
        if (
            not isinstance(rect, list) or len(rect) != 4 or any(type(value) is not int for value in rect)
            or type(scale) is not int or scale not in (1, 2)
        ):
            raise stock.StockError(f"职业池的图层 {name} 的 rect 必须是四个整数，scale 必须是整数 1 或 2。")
        x, y, width, height = rect
        if width < 1 or height < 1 or max(width, height) * scale > MAX_TEXTURE_SIDE:
            raise stock.StockError(f"职业池的图层 {name} 的尺寸超出范围。")
        geometry[name] = (x, y, width, height, scale)
    return geometry


def _pool_artwork(pool):
    artwork = {name: path.read_bytes() for name, path in pool.artwork_layers.items()}
    sprite_layers = artwork.keys() - {"BK"}
    geometry = _artwork_geometry(pool.artwork_geometry, sprite_layers)
    if not sprite_layers and not geometry:
        raise stock.StockError("独立标题卡面缺少标题布局。")
    if geometry and "up" in geometry:
        try:
            artwork["up"] = pool.title_artwork.read_bytes()
        except FileNotFoundError as error:
            raise stock.StockError("职业池声明了标题层，但缺少 title.astc。") from error
    return artwork, geometry


def _check_sprite_template(block):
    bad = stock.StockError("职业池的背景 Sprite 结构与模板不符。")
    if len(block) != 448 or tuple(stock.uint(block, at) for at in (196, 200, 260, 404, 408)) != (4, 14, 80, 1, 4):
        raise bad
    bw, bh = unpack_from("<2f", block, 8)
    ppu, = unpack_from("<f", block, 40)
    if not (bw > 0 and bh > 0 and ppu > 0):
        raise bad
    half = bw / 2 / ppu, bh / 2 / ppu
    points = [unpack_from("<3f", block, 264 + 12 * i) for i in range(4)]
    outline = [unpack_from("<2f", block, 412 + 8 * i) for i in range(4)]

    def near(have, want):
        return abs(have - want) < 1e-5 * max(1, abs(want))

    if not (
        unpack_from("<4f", block, 0) == (0, 0, bw, bh) == unpack_from("<4f", block, 348)
        and all(map(near, unpack_from("<4f", block, 384), (ppu, bw / 2, ppu, bh / 2)))
        and unpack_from("<2f", block, 16) == (0, 0) == unpack_from("<2f", block, 364)
        and unpack_from("<2f", block, 44) == (0.5, 0.5) and stock.uint(block, 380) == 64
        and all(near(abs(x), half[0]) and near(abs(y), half[1]) for x, y, *_ in points + outline)
        and all(z == 0 for *_, z in points)
        and len({(x < 0, y < 0) for x, y, *_ in points}) == len({(x < 0, y < 0) for x, y in outline}) == 4
    ):
        raise bad


def _fit_sprite(record, base, layer):
    _, _, width, height, scale = layer
    tw, th = width * scale, height * scale
    ppu = unpack_from("<f", record, base + 40)[0] * scale
    pack_into("<4f", record, base, 0, 0, tw, th)
    pack_into("<f", record, base + 40, ppu)
    pack_into("<4f", record, base + 348, 0, 0, tw, th)
    pack_into("<4f", record, base + 384, ppu, tw / 2, ppu, th / 2)
    for at, stride in ((264, 12), (412, 8)):
        for i in range(4):
            x, y = unpack_from("<2f", record, base + at + stride * i)
            pack_into("<2f", record, base + at + stride * i, copysign(tw / 2 / ppu, x), copysign(th / 2 / ppu, y))


def _unify_controls_motion(cabinet, rects):
    """Keep the detail button, draw buttons and prices on the same parallax layer."""
    def motion_entry(name, bias):
        path_id = stock.only([path_id for path_id, rect in rects.items() if rect[0] == name], name)
        return pack("<iqfff", 0, path_id, 0.0, 0.0, bias)

    detail = motion_entry("init_state", -400.0)
    title = motion_entry("up_title", -800.0)
    buttons = motion_entry("forward_part", -1600.0)
    offset = stock.only([
        cabinet.index(detail, start, start + size)
        for _, start, size in _objects(cabinet, 114)
        if all(cabinet.find(entry, start, start + size) >= 0 for entry in (detail, title, buttons))
    ], "自建卡池的三层滑动控件")
    pack_into("<f", cabinet, offset + 20, -1600.0)


def _place_layers(cabinet, texture_ids, geometry=None):
    layers = tuple(name for name in ("char1", "char2", "up") if name in texture_ids)
    sprite_names = {"BK", *layers}
    sprites = {
        _object_name(cabinet, start): (row, start, size)
        for row, start, size in _objects(cabinet, 213)
        if _object_name(cabinet, start) in sprite_names
    }
    if sprites.keys() != sprite_names:
        raise stock.StockError("职业池模板缺少独立的背景或立绘 Sprite。")
    _, bg_start, bg_size = sprites["BK"]
    bg_fields = _string_end(cabinet, bg_start)
    bg_sprite = cabinet[bg_fields:bg_start + bg_size]
    if geometry:
        _check_sprite_template(bg_sprite)
    for name in layers:
        row, start, _ = sprites[name]
        fields = _string_end(cabinet, start)
        # Copy the full rectangular mesh instead of clipping the new art to the donor's silhouette.
        record = cabinet[start:fields] + bg_sprite
        key = fields - start + 56
        record[key:key + 24] = cabinet[fields + 56:fields + 80]
        texture = fields - start + 100
        if unpack_from("<iq", record, texture) != (0, texture_ids["BK"]):
            raise stock.StockError("职业池的背景 Sprite 纹理引用与模板不符。")
        pack_into("<q", record, texture + 4, texture_ids[name])
        if geometry:
            _fit_sprite(record, fields - start, geometry[name])
        _append_object(cabinet, row, record)

    objects = {
        unpack_from("<q", cabinet, row)[0]: _object_name(cabinet, start + 8 + stock.uint(cabinet, start) * 12)
        for row, start, _ in _objects(cabinet, 1)
    }
    rects = {
        unpack_from("<q", cabinet, row)[0]: (objects[unpack_from("<q", cabinet, start + 4)[0]], start, start + size)
        for row, start, size in _objects(cabinet, 224)
    }

    def origin(parent):
        x = y = 0.0
        while parent:
            name, _, end = rects[parent]
            if name == professions.DONOR_ADDRESS.rsplit("/", 1)[1].upper():
                return x, y
            anchors = unpack_from("<4f", cabinet, end - 40)
            if anchors != (0.5,) * 4 or unpack_from("<2f", cabinet, end - 8) != (0.5, 0.5):
                break
            dx, dy = unpack_from("<2f", cabinet, end - 24)
            x += dx
            y += dy
            parent, = unpack_from("<q", cabinet, end - 48)
        raise stock.StockError("职业池的立绘节点无法与背景对齐。")

    _, _, bg_end = stock.only([rect for rect in rects.values() if rect[0] == "back_image"], "职业池背景节点")
    x, y, width, height = unpack_from("<4f", cabinet, bg_end - 24)
    for name, layer in LAYER_NODES.items():
        if layer not in layers:
            continue
        _, _, end = stock.only([rect for rect in rects.values() if rect[0] == name], f"职业池立绘节点 {name}")
        px, py = origin(unpack_from("<q", cabinet, end - 48)[0])
        if not geometry:
            pack_into("<4f", cabinet, end - 24, x - px, y - py, width, height)
            continue
        if unpack_from("<4f", cabinet, end - 40) != (0.5,) * 4 or unpack_from("<2f", cabinet, end - 8) != (0.5, 0.5):
            raise stock.StockError(f"职业池立绘节点 {name} 的锚点与模板不符。")
        gx, gy, gw, gh, _ = geometry[layer]
        if not (gx < width and gx + gw > 0 and gy < height and gy + gh > 0):
            raise stock.StockError(f"职业池的图层 {LAYER_NODES[name]} 与卡面不相交。")
        cx = x - width / 2 + gx + gw / 2
        cy = y + height / 2 - gy - gh / 2
        pack_into("<4f", cabinet, end - 24, cx - px, cy - py, gw, gh)

    if "char2" not in layers:
        _unify_controls_motion(cabinet, rects)
        return
    _, parent, _ = stock.only([rect for rect in rects.values() if rect[0] == "button_part"], "职业池立绘父节点")
    children = parent + 56
    first_file, first_id, second_file, second_id = unpack_from("<iqiq", cabinet, children)
    if (first_file or second_file or stock.uint(cabinet, children - 4) < 2
            or (rects[first_id][0], rects[second_id][0]) != ("page_2", "illust_part")):
        raise stock.StockError("职业池模板的立绘层顺序与预期不符。")
    # The exported preview draws char2 above char1, with buttons and captions above both.
    cabinet[children:children + 24] = cabinet[children + 12:children + 24] + cabinet[children:children + 12]


def _paint(member, artwork, pool, geometry=None):
    if artwork.keys() != pool.artwork_layers.keys() | ({"up"} if geometry and "up" in geometry else set()):
        raise stock.StockError("职业池的卡面图层与布局不符。")
    header, directory, data = gacha_bundle.read_bundle(member)
    directory = bytearray(directory)
    nodes, offset, size = unpack_from(">IQQ", directory)
    first_name = gacha_bundle.bundle_cab(member).encode()
    stream_node = directory.index(0, 24) + 1
    if (nodes, offset, unpack_from(">QQ", directory, stream_node)) != (2, 0, (size, len(data) - size)):
        raise stock.StockError("坚如磐石的卡面模板没有预期的纹理流。")
    cabinet = data[:size]
    _hide_donor_previews(cabinet)
    stream = bytearray()
    changed = set()
    texture_ids = {}
    for row, start, length in _objects(cabinet, 28):
        name = _object_name(cabinet, start)
        fields = _string_end(cabinet, start)
        path = cabinet.index(b"archive:/", fields, start + length)
        old_offset, old_size = unpack_from("<QI", cabinet, path - 16)
        if old_offset + old_size > len(data) - size:
            raise stock.StockError("卡面模板的纹理流范围不符。")
        if name.startswith("classic_gacha#"):
            pixels = data[size + old_offset:size + old_offset + old_size]
        else:
            width, height = unpack_from("<ii", cabinet, fields + 8)
            if not (0 < width <= 2048 and 0 < height <= 2048):
                raise stock.StockError("卡面纹理尺寸超出模板范围。")
            if name in artwork:
                if stock.uint(cabinet, fields + 28) != 1:
                    raise stock.StockError("职业池的卡面纹理需要单层 mipmap。")
                if name != "BK":
                    _, _, width, height, scale = geometry[name] if geometry else (0, 0, 1184, 608, 1)
                    width, height = width * scale, height * scale
                    pack_into("<ii", cabinet, fields + 8, width, height)
                pixels = _astc_pixels(artwork[name], width, height)
                texture_format = ASTC_5X5
                texture_ids[name], = unpack_from("<q", cabinet, row)
            else:
                pixels = bytes(width * height * 4)
                texture_format = RGBA32
            pack_into("<i", cabinet, fields + 16, len(pixels))
            pack_into("<i", cabinet, fields + 24, texture_format)
            changed.add(name)
        pack_into("<QI", cabinet, path - 16, len(stream), len(pixels))
        stream.extend(pixels)
    if changed != {"BK", "char1", "char2", "name1", "name2", "name3", "name4", "name5", "up"}:
        raise stock.StockError("坚如磐石的卡面模板图层与预期不符。")
    _place_layers(cabinet, texture_ids, geometry)
    pack_into(">Q", directory, 12, len(cabinet))
    pack_into(">QQ", directory, stream_node, len(cabinet), len(stream))
    new_cab = b"CAB-" + sha256(cabinet + stream).hexdigest()[:32].encode()
    old_key = professions.DONOR_ADDRESS.rsplit("/", 1)[1].encode()
    new_key = pool.id.lower().encode()
    if len(old_key) != len(new_key):
        raise stock.StockError(f"{pool.id} 的卡面名称长度与模板不符。")
    cabinet = cabinet.replace(first_name, new_cab).replace(old_key, new_key)
    cabinet = cabinet.replace(old_key.upper(), new_key.upper())
    return _pack_member(pool.banner_name, header, directory.replace(first_name, new_cab), cabinet + stream)


def banner_edits(graph, read_member, pool):
    donor = graph.addresses[professions.DONOR_ADDRESS]
    route = graph.bundles[donor.bundle]
    donor_address = professions.DONOR_ADDRESS
    if (donor.asset, donor.path) != (donor_address.rsplit("/", 1)[1], f"dyn/{donor_address}.prefab"):
        raise stock.StockError("坚如磐石所用的卡面模板地址与预期不符。")
    artwork, geometry = _pool_artwork(pool)
    return [
        AddBundle(pool.banner_name, _paint(read_member(donor.bundle), artwork, pool, geometry)),
        BundleIndexEdit(pool.banner_name, None, replace(route, name=pool.banner_name, scc=None)),
        AddressEdit(pool.banner_address, None, replace(
            donor, address=pool.banner_address, bundle=pool.banner_name,
            asset=pool.id.lower(), path=f"dyn/{pool.banner_address}.prefab",
        )),
    ]
