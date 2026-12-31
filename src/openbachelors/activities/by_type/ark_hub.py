"""ARK_HUB 奇象巡展: the way into the private hall and the representative there."""

import json

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response

from ...char_build.char_template import form_skin_id, has_unlocked_form
from ...const.filepath import ACTIVITY_TABLE, MEDAL_TABLE, SKIN_TABLE
from ...content.requests import json_payload, refused, require_opening_missions
from ...medals.activity import award_opening_side_story_medal
from ...medals.award import set_opening_medal_progress
from ...mission.missions import refresh_opening_missions
from ...modes.ark_hub import pictures, server, story
from ...side_story.events import current_side_story_battle_end, side_story_can_enter, side_story_rewards_open
from ...side_story.reopen import ACTIVITY_TYPES
from ...user.skin_reward import player_owns_skin
from ...util.const_json_loader import const_json_loader
from ...util.faketime import faketime
from ...util.helper import client_bool, get_char_num_id
from ...util.player_data import player_data_decorator
from ...util.server_url import get_server_url
from ..base import MissionPlay, SideStoryPlay
from ..common import saved_state


ACTIVITY_TYPE = "ARK_HUB"
FREQUENT_CREATURES = "arkhubMissionCollection2"
PIXEL_MEDAL, SPECIES_MEDAL = "ActivityArkhubPixelCollect", "ActivityArkhubCreatureCollect"
# the species medal, plated for a subspecies among them
SUBSPECIES_MEDAL = "ActivityArkhubAlterCollect"
ACTIVITY_IDS = tuple(key for key, kind in ACTIVITY_TYPES.items() if kind == ACTIVITY_TYPE)
router = APIRouter(prefix="/activity/arkhub", dependencies=[Depends(require_opening_missions)])


def _owns(player_data, char_id, skin_id):
    table = const_json_loader[SKIN_TABLE]
    if skin_id not in table["charSkins"]:
        return False
    skin = table["charSkins"][skin_id]
    owner, form = skin["charId"], skin["tmplId"]
    chars = player_data["troop"]["chars"]
    key = str(get_char_num_id(owner))
    if key not in chars or not char_id or char_id not in (owner, form):
        return False
    char = chars[key]
    if form and form != owner:
        return has_unlocked_form(char, form) and (
            skin_id == form_skin_id(owner, form) or player_owns_skin(player_data, skin_id)
        )
    return player_owns_skin(player_data, skin_id) or any(
        outfit == skin_id and int(phase) <= char["evolvePhase"] for phase, outfit in table["buildinEvolveMap"][owner]
    )


def _medals(player_data, activity_id, timestamp):
    """The event's medals count the staff's pictures and the species of the collection."""
    progress = story.saved(player_data)
    species = progress["collection"].keys()
    subspecies = {str(row["alterNumId"]) for _, row in story.dex()["creatureData"] if row["alterNumId"]}
    counts = {
        PIXEL_MEDAL: len(set(progress["pixels"])),
        SPECIES_MEDAL: len(species),
        SUBSPECIES_MEDAL: len(species) if species & subspecies else 0,
    }
    own = set(const_json_loader[ACTIVITY_TABLE]["basicInfo"][activity_id]["ungroupedMedalIds"].copy())
    for _, rule in const_json_loader[MEDAL_TABLE]["medalList"]:
        if rule["template"] not in counts or (rule["medalId"] not in own and rule["originMedal"] not in own):
            continue
        count, target = counts[rule["template"]], int(rule["unlockParam"][2])
        if count < target:
            set_opening_medal_progress(player_data, rule["medalId"], count, target)
        else:
            award_opening_side_story_medal(player_data, rule, timestamp, activity_id=activity_id)


def refresh(player_data, activity_id, timestamp):
    state = saved_state(player_data, ACTIVITY_TYPE, activity_id)
    if "scene" not in state:
        state["coin"] = 0
        state["protectTs"] = 0
        state["globalBan"] = False
        state["squads"] = []
        state["scene"] = {"lastMate": []}
    # The switch of the hall's settings for invitations writes into this entry.
    invites = player_data["invite"]["ACTIVITY"]
    if activity_id not in invites:
        invites[activity_id] = {"closeAccept": False, "newInvite": False, "inviteList": []}
    progress = story.saved(player_data)
    # the outfit changed in the hall
    if "look" in progress:
        state["secretary"], state["secretarySkinId"], state["secretarySkinSp"] = progress.pop("look")
    if "secretary" not in state or not _owns(player_data, state["secretary"], state["secretarySkinId"]):
        status = player_data["status"]
        state["secretary"] = status["secretary"]
        state["secretarySkinId"] = status["secretarySkinId"]
        state["secretarySkinSp"] = bool(status["secretarySkinSp"])
    _medals(player_data, activity_id, timestamp)
    return state


def _active(player_data, activity_id):
    now = int(faketime())
    end = current_side_story_battle_end(activity_id) if activity_id in ACTIVITY_IDS else None
    if end is not None and now <= end and side_story_rewards_open(now, activity_id) and side_story_can_enter(player_data):
        return refresh(player_data, activity_id, now)


def _endpoint(request):
    host, port = server.endpoint(request.url.hostname)
    return {"endpoint": host, "port": port}


@router.post("/syncInfo")
@player_data_decorator
async def activity_arkhub_syncInfo(player_data, request: Request):
    payload = await json_payload(request)
    state = _active(player_data, payload["activityId"])
    if state is None:
        return {"arkhubInfo": None}
    # The hall only writes its own progress; the page learns the missions here.
    refresh_opening_missions(player_data)
    return {"arkhubInfo": _endpoint(request) if server.in_hall(player_data["status"]["uid"]) else None}


@router.post("/getFriendUidList")
async def activity_arkhub_getFriendUidList():
    """The hall polls this without need of the profile, and leaves for the login page when it fails."""
    return {"friendUidList": [], "playerDataDelta": {"modified": {}, "deleted": {}}}


@router.post("/setSecretary")
@player_data_decorator
async def activity_arkhub_setSecretary(player_data, request: Request):
    payload = await json_payload(request)
    state = _active(player_data, payload["activityId"])
    special = client_bool(payload["secretarySkinSp"])
    if state is None or special is None or not _owns(player_data, payload["secretary"], payload["secretarySkinId"]):
        return {"result": 1}
    state["secretary"] = payload["secretary"]
    state["secretarySkinId"] = payload["secretarySkinId"]
    state["secretarySkinSp"] = special
    return {"result": 0}


@router.post("/setSquad")
@player_data_decorator
async def activity_arkhub_setSquad(player_data, request: Request):
    """Keep one of the squads of operators for the scans."""
    payload = await json_payload(request)
    state = _active(player_data, payload["activityId"])
    if state is None:
        raise refused("活动未开放")
    index, squads = payload["index"], state["squads"].copy()
    if not 0 <= index < story.dex()["dexConstData"]["totalSquadCnt"]:
        raise refused("编队序号无效")
    size = story.dex()["dexConstData"]["operatorTeamSize"]
    squads += [{"squadId": number, "name": "", "slots": [None] * size} for number in range(len(squads), index + 1)]
    squads[index]["slots"] = payload["slots"]
    state["squads"] = squads
    return {}


@router.post("/enterHall")
@player_data_decorator
async def activity_arkhub_enterHall(player_data, request: Request):
    payload = await json_payload(request)
    state = _active(player_data, payload["activityId"])
    if state is None or not server.listening():
        return {"result": 1}
    status = player_data["status"]
    # Without createHall the client returns to its hall; a visit which is gone begins anew.
    if client_bool(payload["createHall"]) or not server.in_hall(status["uid"]):
        server.prepare(status["uid"], player_data.get_token(request=request), {
            "name": status["nickName"], "level": status["level"], "discriminator": status["nickNumber"],
            "charId": state["secretary"], "skinId": state["secretarySkinId"], "skinSp": state["secretarySkinSp"],
            "cardSkin": player_data["nameCardStyle"]["skin"]["selected"],
        })
    return {"result": 0, **_endpoint(request)}


@router.post("/savePixelArt")
@player_data_decorator
async def activity_arkhub_savePixelArt(player_data, request: Request):
    """The picture is the plain RGB bytes of its points; the hall gave the token."""
    form = await request.form()
    token = json.loads(await form["json"].read())["brief"]["token"]
    number = pictures.upload(story.saved(player_data), token, await form["pixelData"].read(), int(faketime()))
    if number is None:
        raise refused("画像未保存")
    return {"pixelArtId": number}


@router.post("/getPixelArt")
@player_data_decorator
async def activity_arkhub_getPixelArt(player_data, request: Request):
    payload = await json_payload(request)
    names = pictures.addresses(story.saved(player_data), payload["pixelArtIds"])
    root = f"{get_server_url(request)}{router.prefix}/pixelArt"
    return {"pixelArts": {number: {"url": f"{root}/{name}", "isBanned": False} for number, name in names.items()}}


@router.get("/pixelArt/{name}")
async def activity_arkhub_pixelArt(name: str):
    picture = pictures.served(name)
    if picture is None:
        raise HTTPException(status_code=404, detail="Not Found")
    return Response(content=picture, media_type="application/octet-stream")


def _mission_progress(player_data, rule, activity_id, stages):
    """Count from the progress of the hall. Local: the player's own published pictures count beside the staff's."""
    template, params = rule["template"], rule["param"].copy()
    progress = story.saved(player_data)
    if template == "ArkhubMissionCompleted":
        return int(params[3]), progress["vars"].get(params[2], 0)
    if template == "ArkhubDailyMissionCompleted":
        return int(params[4]), progress["counts"]["supplies"]
    if template == "ArkhubCreatureCollection":
        frequent = params[3] == FREQUENT_CREATURES
        table = story.dex()["creatureData"]
        return int(params[2]), sum(not frequent or table[key]["upWeightTagIsShow"] for key in progress["collection"])
    if template == "ArkhubCreatureCaptured":
        return int(params[2]), progress["counts"]["broughtOut"]
    if template == "ArkhubPassDexBattle":
        return int(params[2]), progress["counts"]["duels"]
    if template == "ArkhubCreatureExchange":
        return int(params[2]), progress["counts"]["trades"]
    published = progress["counts"]["published"]
    if template == "ArkhubCollectPixelArt":
        return int(params[2]), len(set(progress["pixels"])) + published
    if template == "ArkhubPublishPixelArt":
        return int(params[2]), published
    return int(params[2]), 0


ENTRY = SideStoryPlay(
    id=ACTIVITY_TYPE, keys=ACTIVITY_IDS, refresh=refresh, router=router,
    missions=MissionPlay(progress=_mission_progress),
    medal_templates=frozenset({PIXEL_MEDAL, SPECIES_MEDAL, SUBSPECIES_MEDAL}), limits_reset=story.reset_day,
)
