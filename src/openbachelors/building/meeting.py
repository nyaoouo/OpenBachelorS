from dataclasses import replace
from math import ceil
import random
from types import MappingProxyType

from ..const.filepath import BUILDING_DATA, CHARACTER_TABLE, TMPL_JSON
from ..util.const_json_loader import const_json_loader
from .efficiency import base_multiplier
from .buffs.base import base_skill_context, room_result
from .buffs import meeting as meeting_skills
from .visit import (
    INFO_SHARE_BASE_END, active_info_share, info_share_duration, info_share_window,
)
from .rooms import building_error, building_available
from .clue import publish_duplicate_clues, publish_opening_clue, reconcile_opening_clue_transfers, take_opening_clues
from ..mission.missions import copy_mission_state, mission_day, record_opening_mission_progress
from ..util.profile_store import profile_id
from ..social.friends import get_opening_public_uid
from .workforce import MAX_MORALE


CLUE_TYPES = ("RHINE", "PENGUIN", "BLACKSTEEL", "URSUS", "GLASGOW", "KJERAG", "RHODES")
MEETING_CLOCK = "opening_meeting_clock"
# PRTS 罗德岛基建/会客室 revid 448315 线索搜集速度: the room's own terms beyond 5% per working operator.
LEVEL_SPEED = (0.07, 0.09, 0.11)
AMBIENCE_SPEED = ((4000, 0.15), (3000, 0.1), (2000, 0.05))  # by the total dormitory ambience
RARITY_SPEED = {"TIER_4": 0.02, "TIER_5": 0.04, "TIER_6": 0.05}  # each seated operator, tired or not
ELITE_SPEED = (0.0, 0.08, 0.16)  # each seated operator, tired or not


def meeting_room(player_data):
    building = player_data["building"]
    slot_id = const_json_loader[BUILDING_DATA]["meetingSlotId"]
    slots = building["roomSlots"]
    rooms = building["rooms"]
    if (
        slot_id not in slots
        or slots[slot_id]["roomId"] != "MEETING"
        or "MEETING" not in rooms
        or slot_id not in rooms["MEETING"]
    ):
        return None
    return slots[slot_id], rooms["MEETING"][slot_id]


def unavailable_meeting_room():
    return building_error("Meeting room is unavailable", "building_meeting_unavailable")


def meeting_room_speed(player_data, level, workers):
    building = player_data["building"]
    rooms = building["rooms"]
    dormitories = rooms["DORMITORY"] if "DORMITORY" in rooms else ()
    ambience = sum(room["comfort"] for _, room in dormitories)
    table = const_json_loader[CHARACTER_TABLE]
    return (
        LEVEL_SPEED[level - 1]
        + next((bonus for needed, bonus in AMBIENCE_SPEED if ambience >= needed), 0)
        + sum(RARITY_SPEED.get(table[char["charId"]]["rarity"], 0) for char in workers)
        + sum(ELITE_SPEED[char["evolvePhase"]] for char in workers)
    )


def add_clue_weight(weights, clue_type, weight):
    weights[clue_type] = round(weights.get(clue_type, 0) + weight, 6)


def draw_clue_type(ctx, slot_id, parts, office_weights):
    """Draws with weight 1 per type plus the tendencies; without any it stays a plain choice."""
    seated = {staff.inst_id for staff in ctx.staff if staff.slot_id == slot_id}
    tokens = [(inst_id, kind, amount) for inst_id, _, part in parts for kind, amount in part.clues]
    # 〔本地近似〕 boosts add up and raise the faction and flag weights of the meeting operators only.
    boost = 1 + sum(amount for _, kind, amount in tokens if kind == "boost")
    weights = dict(office_weights)
    for inst_id, kind, amount in tokens:
        source, _, target = kind.partition(":")
        if source in ("team", "flag"):
            targets = (target,)
            amount *= boost if inst_id in seated else 1
        elif source in ("missing", "owned"):
            targets = [clue for clue in CLUE_TYPES if (clue in ctx.board) == (source == "owned")]
        else:
            continue
        for clue in targets:
            weights[clue] = weights.get(clue, 0) + amount
    added = [weights.get(clue, 0) for clue in CLUE_TYPES]
    if not any(added):
        return random.choice(CLUE_TYPES)
    return random.choices(CLUE_TYPES, [1 + value for value in added])[0]


class ClueDraws:
    """The tendencies and counters one meeting room sync draws its clues with."""

    def __init__(self, player_data, clock, slot_id, timestamp, saved):
        self.player_data, self.clock, self.slot_id = player_data, clock, slot_id
        self.ctx = base_skill_context(player_data, timestamp)
        self.seated = {staff.inst_id: staff.assigned_at for staff in self.ctx.staff if staff.slot_id == slot_id}
        # A reseated holder starts again.
        self.misses = {
            inst_id: record for inst_id, record in clock.get("flagMisses", {}).items()
            if self.seated.get(inst_id) == record[0]
        }
        self.result = self.evaluate(timestamp)[1]
        self.must = next((
            (inst_id, buff_id) for inst_id, buff_id, part in self.result.parts
            for kind, _ in part.clues if kind.startswith("must:") and inst_id in self.seated
        ), None)
        # 〔本地近似〕 the morale count restarts whenever its holder stops being the only working operator.
        if self.must:
            inst_id, buff_id = self.must
            buff = const_json_loader[BUILDING_DATA]["buffs"].json_obj[buff_id]
            self.faction, morale = meeting_skills.parse_mustget(buff_id, buff)
            self.needed = morale * MAX_MORALE / 24
            record = clock.get("mustget")
            self.spent_before = record[2] if record and record[:2] == [inst_id, self.seated[inst_id]] else 0
            # The rate of the last morale sync held since the room's last update.
            char = player_data["building"]["chars"][inst_id]
            self.drain = max(0, -char["changeScale"]) if saved["state"] == 1 else 0
            self.ap = char["ap"]
            self.since = saved["lastUpdateTime"]

    def evaluate(self, timestamp):
        counters = dict(self.ctx.counters)
        counters.update((f"flag_misses:{inst_id}", count) for inst_id, (_, count) in self.misses.items())
        ctx = replace(
            self.ctx, timestamp=timestamp, counters=MappingProxyType(counters),
            exchange=active_info_share(self.player_data, timestamp)[0] > 0,
        )
        return ctx, room_result(ctx, self.slot_id)

    def spent(self, timestamp):
        return self.spent_before + min(self.ap, self.drain * max(0, timestamp - self.since))

    def draw(self, timestamp, *, collected=True):
        ctx, result = self.evaluate(timestamp)
        weights = self.clock.get("clueWeight", {})
        gains = self.clock.get("clueGains", [])
        # An office refresh later than this clue does not count yet.
        office_weights = dict(weights)
        for gained_at, clue_type, weight in gains:
            if gained_at <= timestamp:
                add_clue_weight(office_weights, clue_type, weight)
        if collected and self.must and self.spent(timestamp) > self.needed:
            kind = self.faction
            self.spent_before -= self.spent(timestamp)
        else:
            kind = draw_clue_type(ctx, self.slot_id, result.parts, office_weights)
        # 〔本地近似〕 the daily clue follows the tendencies but does not move the counters.
        if collected:
            weights.pop(kind, None)
            gains[:] = [gain for gain in gains if gain[1] != kind or gain[0] > timestamp]
            for inst_id, _, part in result.parts:
                for token, _ in part.clues:
                    if token.startswith("flag:") and inst_id in self.seated:
                        count = self.misses.get(inst_id, (0, 0))[1]
                        missed = 0 if token == f"flag:{kind}" else count + 1
                        self.misses[inst_id] = [self.seated[inst_id], missed]
        return kind

    def close(self, work_end):
        weights = self.clock.get("clueWeight", {})
        for _, clue_type, weight in self.clock.pop("clueGains", []):
            add_clue_weight(weights, clue_type, weight)
        counts = {"clueWeight": weights}
        # An upgrading room keeps its operators, so their counts wait.
        if self.slot_id in self.ctx.rooms:
            counts["flagMisses"] = self.misses
            counts["mustget"] = [self.must[0], self.seated[self.must[0]], self.spent(work_end)] if self.must else None
        for key, value in counts.items():
            if value:
                self.clock[key] = value
            else:
                self.clock.pop(key, None)


def new_opening_clue(player_data, clock, timestamp, workers, kind):
    clock["serial"] += 1
    uid = get_opening_public_uid(profile_id(player_data.opening_profile_path))
    status = player_data["status"]
    return {
        "id": f"local-{uid}-{clock['serial']}",
        "type": kind,
        "number": CLUE_TYPES.index(kind) + 1,
        "uid": int(uid),
        "nickNum": status["nickNumber"],
        "name": status["nickName"],
        "chars": [
            {key: char[key] for key in ("charId", "level", "evolvePhase")}
            for char in workers
        ],
        "inUse": 0,
        "ts": timestamp,
    }


def sync_opening_meeting(player_data, timestamp, slot_ids=None):
    config = const_json_loader[BUILDING_DATA]
    slot_id = config["meetingSlotId"]
    if slot_ids is not None and slot_id not in slot_ids:
        return {}
    meeting = meeting_room(player_data)
    if meeting is None:
        return {}
    slot, room = meeting
    reconcile_opening_clue_transfers(player_data, room, timestamp)
    saved = copy_mission_state(room)
    day = mission_day(timestamp)
    extra = player_data.extra_save.save_obj
    clock = extra.get(MEETING_CLOCK)
    # The office may have stored its clue weights before the room's first sync.
    has_clock = clock is not None and "day" in clock
    if not has_clock:
        # Older OBS saves carry the full-mode template clock without any elapsed work.
        clock = {**(clock or {}), "day": day, "serial": 0}
        extra[MEETING_CLOCK] = clock
        template = const_json_loader[TMPL_JSON]["building"]["rooms"]["MEETING"][slot_id]
        if saved["infoShare"] == template["infoShare"].copy():
            room["infoShare"]["ts"] = 0

    stock = saved["ownStock"]
    cap = config["socialSlotNum"]
    target = config["socialResourceLimit"]
    reserved = clock.get("reserved")
    remaining = saved["processPoint"] or target
    if reserved is not None and len(stock) < cap:
        stock.append(reserved)
        del clock["reserved"]
        reserved = None

    building = player_data["building"]
    morale_chars = building["chars"]
    troop = player_data["troop"]["chars"]
    staff = [str(char_id) for char_id in slot["charInstIds"].copy() if char_id != -1]
    workers = [troop[char_id] for char_id in staff if char_id in troop]
    focused = sum(
        morale_chars[char_id]["ap"] > config["tiredApThreshold"]
        for char_id in staff if char_id in morale_chars
    )
    operating = slot["state"] == 2 and bool(workers)
    data = config["meetingData"]
    draws = ClueDraws(player_data, clock, slot_id, timestamp, saved)
    bonus = data["basicSpeedBuff"] * focused + meeting_room_speed(player_data, slot["level"], workers)
    speed = data["phases"][slot["level"] - 1]["gatheringSpeed"]
    speed *= (1 + bonus + draws.result.speed) * base_multiplier(player_data)
    speed = round(speed, 6)
    if day > clock["day"]:
        clock["day"] = day
        if operating:
            kind = draws.draw(timestamp, collected=False)
            room["dailyReward"] = new_opening_clue(player_data, clock, timestamp, workers, kind)

    production_time = max(saved["lastUpdateTime"], timestamp)
    elapsed = production_time - saved["lastUpdateTime"]
    stopped_at = {}
    work_end = saved["lastUpdateTime"]
    # The client stores whole points, so carry fractions between syncs in the save.
    remainder = clock.get("workRemainder", 0)
    if has_clock and reserved is None and saved["state"] == 1 and saved["speed"] > 0 and saved["processPoint"] > 0:
        work = round(elapsed * saved["speed"] + remainder, 6)
        whole_work = int(work)
        remaining -= whole_work
        initial_remainder = remainder
        remainder = round(work - whole_work, 6)
        completed = 0
        work_end = production_time
        while remaining <= 0:
            points = saved["processPoint"] - initial_remainder + completed * target
            done_at = min(timestamp, saved["lastUpdateTime"] + ceil(points / saved["speed"]))
            clue = new_opening_clue(player_data, clock, timestamp, workers, draws.draw(done_at))
            remaining += target
            completed += 1
            if len(stock) >= cap:
                clock["reserved"] = clue
                reserved = clue
                stopped_at[slot_id] = work_end = done_at
                break
            stock.append(clue)
        if completed:
            player_data["status"]["socialPoint"] += 20 * completed

    draws.close(work_end)
    running = operating and reserved is None
    if remainder and reserved is None:
        clock["workRemainder"] = remainder
    else:
        remainder = 0
        clock.pop("workRemainder", None)
    values = {
        "state": int(running),
        "speed": speed if running else 0,
        "processPoint": remaining if reserved is None else 0,
        "lastUpdateTime": production_time,
        "completeWorkTime": production_time + ceil((remaining - remainder) / speed) if running else -1,
    }
    if stock != room["ownStock"].copy():
        room["ownStock"] = stock
    for key, value in values.items():
        if key not in saved or saved[key] != value:
            room[key] = value
    info = room["infoShare"]
    if info["ts"] and not info["reward"]:
        _, end, party_id = info_share_window(player_data, info, timestamp)
        if end != info["ts"]:
            # Visitor receipts retain the unaccelerated end as the identity of the exchange.
            extra[INFO_SHARE_BASE_END] = party_id
            info["ts"] = end
        if end <= timestamp:
            info["reward"] = 1
    return stopped_at


def get_opening_meeting_action_room(player_data, timestamp):
    if not building_available(player_data):
        return None
    meeting = meeting_room(player_data)
    if meeting is None or meeting[0]["state"] != 2:
        return None
    sync_opening_meeting(player_data, timestamp)
    return meeting[1]


def claim_opening_daily_clue(player_data, timestamp):
    room = get_opening_meeting_action_room(player_data, timestamp)
    if room is None:
        return unavailable_meeting_room()
    clue = copy_mission_state(room["dailyReward"])
    if not clue:
        return {}
    stock = room["ownStock"].copy()
    if len(stock) >= const_json_loader[BUILDING_DATA]["socialSlotNum"]:
        return building_error("The clue stock is full", "building_clue_stock_full")
    stock.append(clue)
    room["ownStock"] = stock
    room["dailyReward"] = None
    return {}


def send_opening_clues_auto(player_data, timestamp):
    room = get_opening_meeting_action_room(player_data, timestamp)
    if room is None:
        return unavailable_meeting_room()
    response = publish_duplicate_clues(player_data, room, timestamp)
    if response["count"]:
        sync_opening_meeting(player_data, timestamp)
    return response


def send_opening_clue(player_data, friend_id, clue_id, timestamp):
    room = get_opening_meeting_action_room(player_data, timestamp)
    if room is None:
        return unavailable_meeting_room()
    response = publish_opening_clue(player_data, room, friend_id, clue_id, timestamp)
    if not response.get("result"):
        sync_opening_meeting(player_data, timestamp)
    return response


def claim_opening_clues_from_inbox(player_data, clue_ids, timestamp, *, receive=True):
    room = get_opening_meeting_action_room(player_data, timestamp)
    if room is None:
        return unavailable_meeting_room()
    return take_opening_clues(player_data, room, clue_ids, timestamp, receive=receive)


def clue_stocks(room):
    return {
        field: room[field].copy()
        for field in ("ownStock", "receiveStock")
    }


def equip_opening_clues(player_data, clue_id, timestamp):
    room = get_opening_meeting_action_room(player_data, timestamp)
    if room is None:
        return unavailable_meeting_room()
    stocks = clue_stocks(room)
    board = room["board"]
    count = 0
    for field in ("receiveStock", "ownStock"):
        stock = stocks[field]
        candidates = stock
        if clue_id is None and field == "receiveStock":
            candidates = sorted(stock, key=lambda clue: clue["ts"])
        for clue in candidates:
            if clue_id is not None and clue["id"] != clue_id:
                continue
            kind = clue["type"]
            if kind not in CLUE_TYPES or kind in board or clue["inUse"]:
                continue
            board[kind] = clue["id"]
            clue["inUse"] = 1
            count += 1
        if stock != room[field].copy():
            room[field] = stock
    if clue_id is None:
        return {"count": count}
    if not count:
        return building_error("The clue cannot be placed", "building_clue_unavailable")
    return {}


def remove_opening_board_clue(player_data, kind, timestamp):
    room = get_opening_meeting_action_room(player_data, timestamp)
    if room is None:
        return unavailable_meeting_room()
    board = room["board"]
    if kind not in board:
        return {}
    clue_id = board[kind]
    for field, stock in clue_stocks(room).items():
        for clue in stock:
            if clue["id"] == clue_id:
                clue["inUse"] = 0
                room[field] = stock
                break
    del board[kind]
    return {}


def discard_opening_own_clue(player_data, clue_id, timestamp):
    room = get_opening_meeting_action_room(player_data, timestamp)
    if room is None:
        return unavailable_meeting_room()
    stock = room["ownStock"].copy()
    for index, clue in enumerate(stock):
        if clue["id"] != clue_id:
            continue
        if clue["inUse"]:
            return building_error("The clue is on the board", "building_clue_in_use")
        del stock[index]
        room["ownStock"] = stock
        player_data["status"]["socialPoint"] += 5
        sync_opening_meeting(player_data, timestamp)
        break
    return {}


def start_opening_info_share(player_data, timestamp):
    room = get_opening_meeting_action_room(player_data, timestamp)
    if room is None:
        return unavailable_meeting_room()
    info = room["infoShare"]
    if info["ts"]:
        return building_error("Finish the current information exchange first", "building_exchange_active")
    board = room["board"]
    if any(kind not in board for kind in CLUE_TYPES):
        return building_error("The clue board is incomplete", "building_exchange_incomplete")

    ids = {board[kind] for kind in CLUE_TYPES}
    stocks = clue_stocks(room)
    types_by_id = {clue["id"]: clue["type"] for stock in stocks.values() for clue in stock}
    if any(types_by_id.get(board[kind]) != kind for kind in CLUE_TYPES):
        return building_error("A clue is unavailable", "building_clue_unavailable")
    for field, stock in stocks.items():
        remaining = [clue for clue in stock if clue["id"] not in ids]
        if remaining != stock:
            room[field] = remaining
    for kind in CLUE_TYPES:
        del board[kind]
    info["ts"] = timestamp + info_share_duration()
    info["reward"] = 0
    sync_opening_meeting(player_data, timestamp)
    record_opening_mission_progress(player_data, "StartInfoShare")
    return {}


def claim_opening_info_share(player_data, timestamp):
    room = get_opening_meeting_action_room(player_data, timestamp)
    if room is None:
        return unavailable_meeting_room()
    info = room["infoShare"]
    if info["ts"] and info["reward"]:
        player_data["status"]["socialPoint"] += 210
        info["ts"] = 0
        info["reward"] = 0
        player_data.extra_save.save_obj.pop(INFO_SHARE_BASE_END, None)
    return {"list": []}
