from math import ceil

from ..const.filepath import BUILDING_DATA
from .const_json_loader import const_json_loader
from .opening_base_efficiency import base_multiplier
from .opening_base_skills import base_skill_context, room_result
from . import opening_base_skills_hire as hire_skills
from .opening_reception import MEETING_CLOCK, add_clue_weight, opening_meeting_room


def sync_opening_hire(player_data, timestamp, slot_ids=None):
    building = player_data["building"]
    rooms = building["rooms"]
    stopped = {}
    if "HIRE" not in rooms:
        return stopped

    slots = building["roomSlots"]
    for slot_id, room in rooms["HIRE"]:
        if slot_id in slots and (slot_ids is None or slot_id in slot_ids):
            stopped_at = update_opening_hire(player_data, slot_id, slots[slot_id], room, timestamp)
            if stopped_at is not None:
                stopped[slot_id] = stopped_at
    return stopped


def add_refresh_clue_weights(player_data, ctx, slot_id, refresh_times):
    buffs = const_json_loader[BUILDING_DATA]["buffs"].json_obj
    for refreshed_at in refresh_times:
        for clue_type, weight in hire_skills.refresh_clue_weights(ctx, slot_id, buffs, refreshed_at):
            if not weight:
                continue
            clock = player_data.extra_save.save_obj.setdefault(MEETING_CLOCK, {})
            if opening_meeting_room(player_data) is None:
                add_clue_weight(clock.setdefault("clueWeight", {}), clue_type, weight)
            else:
                # The room's next sync draws with each gain from its own time on.
                clock.setdefault("clueGains", []).append([refreshed_at, clue_type, round(weight, 6)])


def update_opening_hire(player_data, slot_id, slot, room, timestamp):
    building = player_data["building"]
    data = const_json_loader[BUILDING_DATA]
    hire = data["hireData"]
    phase = hire["phases"][slot["level"] - 1]
    target = data["humanResourceLimit"]
    cap = phase["refreshTimes"]
    staff = slot["charInstIds"].copy() if "charInstIds" in slot else []
    chars = building["chars"]
    workers = [chars[str(char_id)] for char_id in staff if str(char_id) in chars]
    focused = sum(worker["ap"] > data["tiredApThreshold"] for worker in workers)
    saved = room.copy()
    last_update = saved.get("lastUpdateTime", timestamp)
    timestamp = max(timestamp, last_update)
    ctx = base_skill_context(player_data, timestamp)
    bonus = hire["basicSpeedBuff"] * focused + room_result(ctx, slot_id).speed
    speed = round(phase["resSpeed"] * (1 + bonus) * base_multiplier(player_data), 6)
    count = saved["refreshCount"]
    remaining = saved.get("processPoint", 0) or target
    # The native countdown stores work remaining and divides it by active speed.
    was_running = saved.get("state") == 1 and saved.get("completeWorkTime", -1) >= last_update
    stopped_at = last_update if saved.get("state") == 1 and (not was_running or count >= cap) else None
    if was_running and count < cap:
        needed = (cap - count - 1) * target + remaining
        work = target - remaining + (timestamp - last_update) * saved["speed"]
        gained, remainder = divmod(work, target)
        add_refresh_clue_weights(player_data, ctx, slot_id, [
            last_update + ceil((remaining + index * target) / saved["speed"])
            for index in range(min(cap - count, int(gained)))
        ])
        count = min(cap, count + int(gained))
        remaining = target if count >= cap else target - remainder
        if count >= cap:
            stopped_at = min(timestamp, last_update + ceil(needed / saved["speed"]))

    running = bool(workers) and slot["state"] == 2 and count < cap
    values = {
        "state": int(running),
        "refreshCount": count,
        "processPoint": remaining,
        "speed": speed,
        "lastUpdateTime": timestamp if was_running or running else last_update,
        "completeWorkTime": timestamp + ceil(remaining / speed) if running else -1,
    }
    for key, value in values.items():
        if key not in saved or saved[key] != value:
            room[key] = value
    return stopped_at
