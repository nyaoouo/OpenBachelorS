import json
from hashlib import sha256

import orjson
from fastapi import Response


ACTION_RECEIPTS = "opening_action_receipts"


def opening_action(player_data, request, operation, payload, execute, *, record_if=None, project_replay=None):
    """Replay only the last successful request of this kind since syncData."""
    seq = request.headers.get("seqnum")
    previous = player_data.extra_save.save_obj.get(ACTION_RECEIPTS, {}).get(operation)
    digest = None
    if seq:
        # Compare the exact JSON values without keeping any unrecognized fields.
        digest = sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        if previous and previous["seq"] == seq and previous["digest"] == digest:
            reply = previous["reply"]
            if project_replay is not None:
                reply = project_replay(reply)
            return Response(content=orjson.dumps(reply), media_type="application/json")

    reply = execute()
    if (
        isinstance(reply, dict) and not reply.get("result") and "error" not in reply
        and (record_if is None or record_if())
    ):
        if seq:
            request.state.opening_action = operation, seq, digest
        elif previous:
            # A new successful unnumbered action supersedes the last numbered request.
            del player_data.extra_save.save_obj[ACTION_RECEIPTS][operation]
    return reply


def store_opening_action(player_data, request, reply):
    pending = getattr(getattr(request, "state", None), "opening_action", None)
    if pending is not None:
        operation, seq, digest = pending
        receipts = player_data.extra_save.save_obj.setdefault(ACTION_RECEIPTS, {})
        receipts[operation] = {"seq": seq, "digest": digest, "reply": reply}
