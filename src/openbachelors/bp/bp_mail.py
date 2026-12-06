from collections import Counter

from fastapi import APIRouter
from fastapi import Request

from ..const.json_const import true, false, null
from ..const.filepath import CONFIG_JSON, VERSION_JSON, DISPLAY_META_TABLE
from ..util.const_json_loader import const_json_loader
from ..util.player_data import player_data_decorator
from ..util.admin_mail import CLAIM_BLOCKED, MAX_ATTACHMENT_COUNT, claim_player_admin_mail
from ..util.mail_helper import get_player_mailbox

router = APIRouter()


@router.post("/mail/getMetaInfoList")
@player_data_decorator
async def mail_getMetaInfoList(player_data, request: Request):
    request_json = await request.json()

    mail_json_obj, pending_mail_set = get_player_mailbox(player_data)

    result_lst = []

    for mail in mail_json_obj["mailList"]:
        result_lst.append(
            {
                "mailId": mail["mailId"],
                "createAt": mail["createAt"],
                "state": mail["state"],
                "hasItem": mail["hasItem"],
                "type": mail["type"],
            }
        )

    player_data["pushFlags"]["hasGifts"] = int(bool(pending_mail_set))

    response = {"result": result_lst}
    return response


@router.post("/mail/listMailBox")
@player_data_decorator
async def mail_listMailBox(player_data, request: Request):
    request_json = await request.json()

    mail_json_obj, pending_mail_set = get_player_mailbox(player_data)

    player_data["pushFlags"]["hasGifts"] = int(bool(pending_mail_set))

    response = mail_json_obj
    return response


def claim_mail_items(player_data, mail_json_obj, mail_id_set):
    item_lst = []
    claimed = set()
    totals = Counter()
    for mail in mail_json_obj["mailList"]:
        mail_id = mail["mailId"]
        if mail_id not in mail_id_set:
            continue
        counts = Counter()
        for item in mail["items"]:
            counts[item["type"], item["id"]] += item["count"]
        # The client's reward dialog combines quantities as signed 32-bit integers.
        if any(totals[key] + count > MAX_ATTACHMENT_COUNT for key, count in counts.items()):
            continue
        granted = claim_player_admin_mail(player_data, mail_id)
        if granted is CLAIM_BLOCKED:
            continue
        rewards = mail["items"] if granted is None else granted
        for item in rewards:
            totals[item["type"], item["id"]] += item["count"]
        item_lst.extend(rewards)
        claimed.add(mail_id)

    player_data.extra_save.save_obj["received_mail_lst"].extend(claimed)
    return item_lst, claimed


@router.post("/mail/receiveMail")
@player_data_decorator
async def mail_receiveMail(player_data, request: Request):
    request_json = await request.json()

    mail_json_obj, pending_mail_set = get_player_mailbox(player_data)

    mail_id = request_json["mailId"]
    if mail_id not in pending_mail_set:
        return {"result": 1, "items": []}
    item_lst, claimed = claim_mail_items(player_data, mail_json_obj, {mail_id})
    player_data["pushFlags"]["hasGifts"] = int(bool(pending_mail_set - claimed))
    response = {
        "result": 0 if claimed else 1,
        "items": item_lst,
    }
    return response


@router.post("/mail/receiveAllMail")
@player_data_decorator
async def mail_receiveAllMail(player_data, request: Request):
    request_json = await request.json()

    mail_json_obj, pending_mail_set = get_player_mailbox(player_data)

    selected_mail_set = pending_mail_set
    if player_data.is_opening and (
        "sysMailIdList" in request_json or "mailIdList" in request_json
    ):
        requested = {
            0: set(request_json.get("sysMailIdList") or ()),
            1: set(request_json.get("mailIdList") or ()),
        }
        selected_mail_set = {
            mail["mailId"]
            for mail in mail_json_obj["mailList"]
            if mail["mailId"] in pending_mail_set
            and mail["mailId"] in requested.get(mail["type"], ())
        }
    item_lst, claimed = claim_mail_items(player_data, mail_json_obj, selected_mail_set)
    player_data["pushFlags"]["hasGifts"] = int(bool(pending_mail_set - claimed))
    response = {
        "items": item_lst,
    }
    return response


@router.post("/mail/removeAllReceivedMail")
@player_data_decorator
async def mail_removeAllReceivedMail(player_data, request: Request):
    request_json = await request.json()

    player_data.extra_save.save_obj["removed_mail_lst"] += (
        player_data.extra_save.save_obj["received_mail_lst"]
    )
    player_data.extra_save.save_obj["received_mail_lst"] = []

    response = {}
    return response


@router.post("/mailCollection/getList")
@player_data_decorator
async def mailCollection_getList(player_data, request: Request):
    request_json = await request.json()

    display_meta_table = const_json_loader[DISPLAY_META_TABLE]

    collection_lst = []

    for i, _ in display_meta_table["mailArchiveData"]["mailArchiveInfoDict"]:
        collection_lst.append(i)

    response = {
        "collections": collection_lst,
        "extra": [],
    }
    return response
