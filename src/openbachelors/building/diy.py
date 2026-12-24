from collections import Counter

from ..const.filepath import BUILDING_DATA
from ..util.const_json_loader import const_json_loader
from .intimacy import sync_opening_trust
from .rooms import building_error, opening_building_available


ROOM_FURNITURE_MASKS = {"DORMITORY": 16, "MEETING": 32, "PRIVATE": 4096}
COMFORT_PHASES = {"DORMITORY": "dormData", "PRIVATE": "privateRoomData"}
STYLE_FIELDS = {"wallPaper": "WALLPAPER", "floor": "FLOOR"}
PLACEMENT_FIELDS = {"carpet": "CARPET", "other": None}
MAX_COMFORT_COPIES = 6
DECOR_RECONCILED = "opening_base_decor_reconciled"


def normalize_diy_layout(solution, room_type):
    if not isinstance(solution, dict):
        return None
    room_mask = ROOM_FURNITURE_MASKS[room_type]
    definitions = const_json_loader[BUILDING_DATA]["customData"]["furnitures"]

    def allowed(furniture_id, expected_type):
        if not isinstance(furniture_id, str) or furniture_id not in definitions:
            return False
        furniture = definitions[furniture_id]
        if not furniture["enableRoomType"] & room_mask:
            return False
        furniture_type = furniture["type"]
        if expected_type is None:
            return furniture_type not in ("WALLPAPER", "FLOOR", "CARPET")
        return furniture_type == expected_type

    layout = {}
    for field, furniture_type in STYLE_FIELDS.items():
        furniture_id = solution.get(field)
        if furniture_id not in (None, "") and not allowed(furniture_id, furniture_type):
            return None
        layout[field] = furniture_id
    for field, furniture_type in PLACEMENT_FIELDS.items():
        entries = solution.get(field)
        if entries is None:
            entries = []
        if not isinstance(entries, list):
            return None
        for item in entries:
            if not isinstance(item, dict) or not allowed(item.get("id"), furniture_type):
                return None
            if "coordinate" in item:
                position = item["coordinate"]
                coordinate_fields = ("x", "y", "dir")
            else:
                # Legacy layouts use the preset asset's flat position fields.
                position = item
                coordinate_fields = ("pos0", "pos1", "dir")
            if not isinstance(position, dict) or any(
                type(position.get(key)) is not int for key in coordinate_fields
            ):
                return None
        layout[field] = entries
    return layout


def layout_furniture(layout):
    counts = Counter()
    for field in STYLE_FIELDS:
        furniture_id = layout.get(field)
        if isinstance(furniture_id, str) and furniture_id:
            counts[furniture_id] += 1
    for field in PLACEMENT_FIELDS:
        for item in layout.get(field) or ():
            if isinstance(item, dict) and isinstance(item.get("id"), str):
                counts[item["id"]] += 1
    return counts


def room_furniture(room):
    if "diySolution" not in room or room["diySolution"] is None:
        return Counter()
    return layout_furniture(room["diySolution"].copy())


def opening_furniture_use(building, exclude_slot=None):
    counts = Counter()
    for slot_id, slot in building["roomSlots"]:
        room_type = slot["roomId"]
        if slot_id != exclude_slot and room_type in ROOM_FURNITURE_MASKS and slot["level"] > 0:
            counts.update(room_furniture(building["rooms"][room_type][slot_id]))
    return counts


def reconcile_opening_furniture_use(building, counts=None):
    if counts is None:
        counts = opening_furniture_use(building)
    for furniture_id, owned in building["furniture"]:
        count = counts[furniture_id]
        if owned["inUse"] != count:
            owned["inUse"] = count


def refresh_opening_room_comfort(building, slot_id):
    slot = building["roomSlots"][slot_id]
    room_type = slot["roomId"]
    if room_type not in COMFORT_PHASES:
        return
    room = building["rooms"][room_type][slot_id]
    counts = room_furniture(room)
    config = const_json_loader[BUILDING_DATA]
    custom = config["customData"]
    definitions = custom["furnitures"]
    furniture = {item_id: definitions[item_id] for item_id in counts if item_id in definitions}
    comfort = sum(
        item["comfort"] * min(MAX_COMFORT_COPIES, counts[item_id]) for item_id, item in furniture.items()
    )
    groups = custom["groups"]
    for group_id in {item["groupId"] for item in furniture.values()}:
        if group_id in groups:
            group = groups[group_id]
            if len(group["furniture"]) and all(item_id in furniture for _, item_id in group["furniture"]):
                comfort += group["comfort"]
    limit = config[COMFORT_PHASES[room_type]]["phases"][slot["level"] - 1]["decorationLimit"]
    comfort = min(comfort, limit)
    if "comfort" not in room or room["comfort"] != comfort:
        room["comfort"] = comfort


def sync_opening_base_decor(player_data):
    extra = player_data.extra_save.save_obj
    if extra.get(DECOR_RECONCILED):
        return False
    building = player_data["building"]
    for slot_id, slot in building["roomSlots"]:
        room_type = slot["roomId"]
        if room_type in COMFORT_PHASES and slot["level"] > 0:
            room = building["rooms"][room_type][slot_id]
            if room_furniture(room):
                refresh_opening_room_comfort(building, slot_id)
    reconcile_opening_furniture_use(building)
    extra[DECOR_RECONCILED] = True
    return True


def change_opening_room_decor(player_data, slot_id, solution, timestamp):
    building = player_data["building"]
    slots = building["roomSlots"]
    if not opening_building_available(player_data) or slot_id not in slots:
        return building_error("Room is unavailable", "building_room_unavailable")
    slot = slots[slot_id]
    room_type = slot["roomId"]
    if slot["state"] != 2 or room_type not in ROOM_FURNITURE_MASKS:
        return building_error("Room cannot be decorated", "building_room_unavailable")
    layout = normalize_diy_layout(solution, room_type)
    if layout is None:
        return building_error("Furniture does not fit this layout", "building_diy_invalid")
    elsewhere = opening_furniture_use(building, exclude_slot=slot_id)
    requested = layout_furniture(layout)
    furniture = building["furniture"]
    if any(
        item not in furniture or count + elsewhere[item] > furniture[item]["count"]
        for item, count in requested.items()
    ):
        return building_error("Not enough furniture", "building_furniture_insufficient")

    sync_opening_trust(player_data, timestamp)
    building["rooms"][room_type][slot_id]["diySolution"] = layout
    refresh_opening_room_comfort(building, slot_id)
    reconcile_opening_furniture_use(building, elsewhere + requested)
    return {}
