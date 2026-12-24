from fastapi import APIRouter
from fastapi import HTTPException
from fastapi import Request

from ..const.filepath import CHARWORD_TABLE, HANDBOOK_INFO_TABLE
from ..content.requests import checked_payload
from ..util.const_json_loader import const_json_loader
from ..util.player_data import player_data_decorator


router = APIRouter()


@router.post("/npcAudio/changeLan")
@player_data_decorator
async def npcAudio_changeLan(player_data, request: Request):
    payload = await checked_payload(request, "id", "voiceLan")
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


@router.post("/performanceStory/startStory")
@player_data_decorator
async def performanceStory_startStory(player_data, request: Request):
    await checked_payload(request, "storyId")
    return {}
