"""act1arkhub 奇象巡展: 交换站. Without other visitors one of the staff takes up an offer, once a day."""

from ...mission.missions import mission_day
from . import bag, capture, story
from .wire import fields, message


# ExchangeStateCode EXCHANGE_SUC; the client shows 交换成功 for a request to the player.
DONE = 201
STAFF = "staff"
VALID_MS = 300_000


def offer(progress, body):
    """Keep the species wanted and the creature offered for it; both 0 take the offer back."""
    request = fields(body)
    progress["offer"] = [request.get(1, 0), request.get(2, 0)]


def answer(progress, uid, now):
    """Trade the offered creature; returns (the message about creatures, the notice), None without a trade."""
    (wanted, given), day = progress["offer"], mission_day(now)
    if (
        progress["tradeDay"] == day or str(given) not in progress["creatures"]
        or str(wanted) not in story.dex()["creatureData"]
    ):
        return None
    out = bag.briefs(progress, [given])[0]
    touched = bag.take(progress, [given])
    number = bag.add(progress, [(wanted, capture.persona())], now)[0]
    progress["offer"], progress["tradeDay"] = [0, 0], day
    progress["counts"]["trades"] += 1
    change = bag.change(progress, creatures=[str(number)], deleted=[given], templates=[wanted], squads=touched)
    time = now * 1000
    notice = message(DONE, message(STAFF, uid, time, bag.briefs(progress, [number])[0], out, time + VALID_MS))
    return change, notice
