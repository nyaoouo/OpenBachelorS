"""Daily production, delivered orders and trust shown by the base assistants."""

from math import ceil

from ..mission.missions import DAY_SECONDS, mission_day


LEDGER = "building_assistant_report"
HISTORY = 3


def _start(day):
    return day * DAY_SECONDS - 4 * 3600


def _ledger(player_data, timestamp):
    extra = player_data.extra_save.save_obj
    ledger = extra.setdefault(LEDGER, {"since": timestamp, "days": {}})
    for key in tuple(ledger["days"]):
        if int(key) < mission_day(timestamp) - HISTORY:
            del ledger["days"][key]
    return ledger


def _row(ledger, day):
    return ledger["days"].setdefault(str(day), {
        "ts": _start(day + 1), "manufacture": {}, "trading": {}, "favor": {},
    })


def observe_assistants(player_data, timestamp):
    ledger = _ledger(player_data, timestamp)
    chars = player_data["troop"]["chars"]
    for inst_id in player_data["building"]["assist"].copy():
        key = str(inst_id)
        if inst_id == -1 or key not in chars:
            continue
        points = chars[key]["favorPoint"]
        changes = _row(ledger, mission_day(timestamp))["favor"]
        changes.setdefault(key, [points, points])[1] = points


def record_production(player_data, formula, last, now, initial, speed, produced, stopped):
    """Split productive seconds at reset. Drone points finish batches at the request time."""
    ledger = _ledger(player_data, now)
    if now < ledger["since"] or (now == ledger["since"] and last < now):
        return
    duration = formula["costPoint"]
    first = max(last, ledger["since"], _start(mission_day(now) - HISTORY))
    end = min(now, last + ceil(max(0, produced * duration - initial) / speed)) if stopped else now

    def before(boundary):
        if boundary <= last:
            return 0
        progress = round(initial + (boundary - last - 1) * speed, 6)
        return min(produced, int(progress // duration))

    for day in range(mission_day(first), mission_day(now) + 1):
        start = max(first, _start(day))
        reset = _start(day + 1)
        seconds = max(0, min(end, reset) - start)
        count = (produced if now < reset else before(reset)) - before(start)
        if count or seconds:
            items = _row(ledger, day)["manufacture"]
            item = items.setdefault(formula["itemId"], {"count": 0, "time": 0})
            item["count"] += count * formula["count"]
            item["time"] += seconds


def record_delivery(player_data, timestamp, gain):
    ledger = _ledger(player_data, timestamp)
    trades = _row(ledger, mission_day(timestamp))["trading"]
    item = trades.setdefault(gain["id"], {"count": 0, "order": 0})
    item["count"] += gain["count"]
    item["order"] += 1


def assistant_reports(player_data, timestamp):
    """The client labels a card with the date immediately before its closing timestamp."""
    days = _ledger(player_data, timestamp)["days"]
    today = mission_day(timestamp)
    reports = []
    for day in range(today - 1, today - HISTORY - 1, -1):
        if row := days.get(str(day)):
            favor = [
                {"charInstId": int(key), "favorChange": points}
                for key, points in row["favor"].items() if key in player_data["troop"]["chars"]
            ]
            reports.append({**row, "favor": favor})
    return reports
