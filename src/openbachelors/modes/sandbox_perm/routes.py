from fastapi import APIRouter
from fastapi import Request

from ...util.faketime import faketime
from .topics import (
    opening_reclamation_available,
    opening_reclamation_topics,
    refresh_opening_reclamation,
)
from ...util.player_data import player_data_decorator

router = APIRouter()


@router.post("/sandboxPerm/pinTopic")
@player_data_decorator
async def sandboxPerm_pinTopic(player_data, request: Request):
    request_json = await request.json()
    return _set_sandbox_topic(player_data, request_json, "pin")


@router.post("/sandboxPerm/changeTopic")
@player_data_decorator
async def sandboxPerm_changeTopic(player_data, request: Request):
    request_json = await request.json()
    return _set_sandbox_topic(player_data, request_json, "topic")


def _set_sandbox_topic(player_data, request_json, field):
    if not player_data.is_opening:
        player_data["sandboxPerm"][field] = request_json["topicId"]
        return {}
    if not opening_reclamation_available(player_data):
        return {"result": 1, "error": "Reclamation Algorithm is locked"}
    topic_id = request_json.get("topicId")
    topics = opening_reclamation_topics()
    if not isinstance(topic_id, str) or (
        topic_id not in topics and not (field == "pin" and topic_id == "" and topics)
    ):
        return {"result": 1, "error": "Unknown Reclamation Algorithm topic"}
    refresh_opening_reclamation(player_data, int(faketime()))
    sandbox = player_data["sandboxPerm"]
    if sandbox[field] != topic_id:
        sandbox[field] = topic_id
    return {"result": 0} if field == "topic" else {}
