from fastapi import APIRouter
from fastapi import HTTPException
from fastapi import Request

from ..const.filepath import ACTIVITY_TABLE, CHARWORD_TABLE, HANDBOOK_INFO_TABLE
from ..const.json_const import null
from ..util.const_json_loader import const_json_loader
from ..util.player_data import player_data_decorator


router = APIRouter()


async def _request_payload(request, *required, nullable=()):
    try:
        payload = await request.json()
    except ValueError:
        payload = None
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Invalid request")
    for name in (*required, *nullable):
        if name not in payload or not (isinstance(payload[name], str) or (name in nullable and payload[name] is null)):
            raise HTTPException(status_code=400, detail=f"Invalid {name}")
    return payload


@router.post("/npcAudio/changeLan")
@player_data_decorator
async def npcAudio_changeLan(player_data, request: Request):
    payload = await _request_payload(request, "id", "voiceLan")
    npc_id, voice_lan = payload["id"], payload["voiceLan"]
    npcs = const_json_loader[HANDBOOK_INFO_TABLE]["npcDict"]
    languages = const_json_loader[CHARWORD_TABLE]["voiceLangDict"]
    if (
        npc_id not in npcs
        or not npcs[npc_id]["npcShowAudioInfoFlag"]
        or npc_id not in languages
        or voice_lan not in languages[npc_id]["dict"]
    ):
        raise HTTPException(status_code=400, detail="Invalid NPC voice language")
    npc_audio = player_data["npcAudio"]
    if npc_id in npc_audio:
        npc_audio[npc_id]["npcShowAudioInfoFlag"] = voice_lan
    else:
        npc_audio[npc_id] = {"npcShowAudioInfoFlag": voice_lan}
    return {}


@router.post("/siracusaMap/cardSelect")
@player_data_decorator
async def siracusaMap_cardSelect(player_data, request: Request):
    payload = await _request_payload(request, "groupId", nullable=("cardId",))
    card_id = payload["cardId"]
    if card_id is not null and card_id not in const_json_loader[ACTIVITY_TABLE]["siracusaData"]["charCardMap"]:
        raise HTTPException(status_code=400, detail="Invalid cardId")
    player_data["siracusaMap"]["select"] = card_id
    return {}


@router.post("/performanceStory/startStory")
@player_data_decorator
async def performanceStory_startStory(player_data, request: Request):
    await _request_payload(request, "storyId")
    return {}
