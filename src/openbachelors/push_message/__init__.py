"""UIPushMessageHandler 客户端通知: ordered messages in a reply's pushMessage list."""

# Content calls message and push for its own unlocks and results, with client-defined payloads.
# delivery._scroll shows a free-text line from message.json on the next reply after the cooldown.
# delivery.deliver shows newly earned medal ids on the earning reply, then drains the account's hints.
# hints.HINTS lists client-formatted module ids and switchable free-text mail and mission toasts.
# delivery.sync_announcement sends a version on syncStatus so Home opens the separate bulletin page.
# notice numbers each login that has an unconfirmed release notice; notice_page shows it before that page.


def message(path, payload):
    return {"path": path, "payload": payload}


def push(response, *messages):
    """Append messages in order without changing the list of an earlier, cached reply."""
    if messages:
        response["pushMessage"] = [*response.get("pushMessage", ()), *messages]


def toast(text, **reply):
    """A reply that also shows the player a text."""
    push(reply, message("buildingUnlockWorkshopFormula", {"alert": [{"text": text, "param": []}]}))
    return reply
