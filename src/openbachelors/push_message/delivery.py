"""Client notifications sent with a player reply or the status sync."""
import json
import zlib

from ..const.filepath import MESSAGE_JSON
from ..medals.award import has_earned_medal
from ..util.const_json_loader import const_json_loader
from ..util.runtime_announcement import newest_announcement
from . import hints, message, notice, push


MESSAGE_COOLDOWN = 60
SYNC_ANNOUNCEMENT = 4


def sync_announcement(player_data, modules, result):
    """Home opens the announcement page once per new pop-up version requested by syncStatus."""
    if type(modules) is int and modules & SYNC_ANNOUNCEMENT and (entry := newest_announcement()):
        # The client reads both versions as int32 and opens the page when they differ from the stored ones.
        version = str(zlib.crc32(entry.encode()) & 0x7FFFFFFF)
        pop_up = notice.pop_up_number(player_data, entry) or version
        result[str(SYNC_ANNOUNCEMENT)] = {"announcementVersion": version, "announcementPopUpVersion": pop_up}


def pending_medals(player_data):
    if not player_data.is_opening:
        return []
    medals = player_data.sav_pending_delta_json.modified_dict.get("medal", {}).get("medals", {})
    return [key for key, record in medals.items() if record.get("fts", -1) > 0]


def _scroll(player_data, response, now):
    """Show one unread free-text scrolling line per cooldown, including on error replies."""
    saved = player_data.extra_save.save_obj
    if now - saved.get("last_message_ts", 0) < MESSAGE_COOLDOWN:
        return
    received = saved["received_message_lst"]
    for _, row in const_json_loader[MESSAGE_JSON]["message_lst"]:
        if row["message_id"] not in received:
            received.append(row["message_id"])
            data = {"content": row["message_str"], "loop": 3, "majorVersion": "369"}
            push(response, message("flushAlerts", {"data": json.dumps(data)}))
            saved["last_message_ts"] = now
            break


def deliver(player_data, response, previous_pending, timestamp):
    """Append the scrolling line, newly earned medals and queued hints in client order."""
    _scroll(player_data, response, timestamp)
    if "errorCode" in response:
        return
    awards = [key for key in pending_medals(player_data) if key not in previous_pending]
    if awards:
        # The saved layer does not contain this request's pending medal writes.
        saved = player_data.json_with_delta["medal"]["medals"]
        new = [key for key in awards if not has_earned_medal(saved, key)]
        if new:
            push(response, message("medalFinish", {"idList": new}))
    hints.deliver(player_data, response)
