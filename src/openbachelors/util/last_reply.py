import json

from fastapi import Response


# Profile path -> (request key, reply body). The client resends only its latest request.
_last_replies = {}
_POLLS = {"/account/syncPushMessage", "/pay/pollUnconfirmedOrders"}


def _is_resend(kept, key):
    last, body = kept
    if last == key:
        return True
    # The battle result's retry button sends a new report numbered 0. Another battle would have started first.
    path = key[1]
    return last[1] == path and path.lower().endswith("battlefinish") and _succeeded(body)


def _succeeded(body):
    reply = json.loads(body)
    return "error" not in reply and reply.get("result") in (None, 0, {})


async def answer_once(profile, request, handle):
    """Return the kept reply when the client sends its latest request again; the caller holds the profile lock."""
    path = request.url.path if request is not None else None
    if path in _POLLS:
        return await handle()

    seq = request.headers.get("seqnum") if request is not None else None
    # Read before dropping the kept reply: a cut upload raises here.
    key = (seq, path, await request.body()) if seq else None
    kept = _last_replies.pop(profile, None)
    # Every new game process sends the same first sync.
    if key is None or path == "/account/syncData":
        return await handle()

    if kept is None or not _is_resend(kept, key):
        response = await handle()
        body = getattr(response, "body", None)
        if body is None or response.status_code != 200:
            return response
        kept = key, body
    _last_replies[profile] = kept
    return Response(content=kept[1], media_type="application/json")
