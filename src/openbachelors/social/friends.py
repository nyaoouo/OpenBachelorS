import json
import secrets
from pathlib import Path

from ..const.filepath import BUILDING_DATA, GAMEDATA_CONST, MEDAL_TABLE, OPENING_SAV_DIRPATH
from ..admin.players import profile_view
from ..util.const_json_loader import const_json_loader
from ..util.extra_save import BasicExtraSave
from ..util.faketime import faketime
from ..util.helper import convert_char_obj_to_assist_char_obj
from ..building.visit import (
    active_info_share,
    award_opening_party_visit,
    built_visit_meeting,
    get_others_opening_message_board,
    info_share_window,
    board_snapshot,
    record_opening_visit,
    record_opening_visit_emoji,
    sync_opening_credit_day,
    visited_opening_party,
)
from ..building.rooms import building_error, building_available
from ..user.guide import mapping_items
from ..mission.missions import copy_mission_state, mission_day, record_opening_mission_progress
from ..util.profile_store import (
    decode_opening_profile,
    get_opening_profile_path,
    iter_opening_profiles,
    profile_id,
    write_opening_profile,
)


OPENING_SOCIAL_PATH = Path("admin_data/base_social.json")
# The ban lists on ak.hypergryph.com/ban/ (2019-2023, both CN servers, counted 2026-12-25) show uids spread
# evenly up to 999,999,999: nine in ten have 9 digits, one in ten 8, hardly any fewer.
FIRST_UID, LAST_UID = 10_000_000, 999_999_999
RANDOM_UIDS = "randomUids"
FRIEND_VISITS = "opening_friend_visits"
FRIEND_ALIASES = "opening_friend_aliases"


def read_opening_social():
    try:
        return json.loads(OPENING_SOCIAL_PATH.read_bytes())
    except FileNotFoundError:
        return {"uids": {}, "friends": [], "requests": [], RANDOM_UIDS: True}


def draw_opening_uid(taken):
    while (uid := str(FIRST_UID + secrets.randbelow(LAST_UID - FIRST_UID + 1))) in taken:
        pass
    return uid


def register_opening_social_profiles(state, names):
    uids = state["uids"]
    missing = [name for name in dict.fromkeys(names) if name not in uids]
    if not missing:
        return
    for name in missing:
        uids[name] = draw_opening_uid(uids.values())
    # The graph and identities are published together without yielding between read and write.
    write_opening_profile(OPENING_SOCIAL_PATH, state)


def get_opening_public_uid(username):
    state = read_opening_social()
    register_opening_social_profiles(state, [username])
    return state["uids"][username]


def social_context(player_data, *, find_existing=False):
    state = read_opening_social()
    username = profile_id(player_data.opening_profile_path)
    names = [username]
    if find_existing:
        names.extend(player_id for player_id, _ in iter_opening_profiles(OPENING_SAV_DIRPATH))
    register_opening_social_profiles(state, names)
    return state, state["uids"][username]


def incoming_opening_requests(state, uid):
    return [sender for sender, target in state["requests"] if target == uid]


def refresh_opening_social_status(player_data, state=None, uid=None):
    if state is None:
        state, uid = social_context(player_data)
    status = player_data["status"]
    flags = player_data["pushFlags"]
    has_request = int(bool(incoming_opening_requests(state, uid)))
    if status["uid"] != uid:
        status["uid"] = uid
    if flags["hasFriendRequest"] != has_request:
        flags["hasFriendRequest"] = has_request
    timestamp = int(faketime())
    sync_opening_credit_day(player_data, timestamp)
    if built_visit_meeting(player_data) is not None:
        board_snapshot(player_data, state, uid, timestamp)


def friend_ids(state, uid):
    friends = [
        second if first == uid else first
        for first, second in state["friends"] if uid in (first, second)
    ]
    return sorted(friends, key=int)


def profile_by_uid(state, uid):
    username = next((name for name, registered in state["uids"].items() if registered == uid), None)
    if username is None:
        return None
    path = get_opening_profile_path(OPENING_SAV_DIRPATH, username)
    try:
        # Close the snapshot before yielding so a peer can replace its file on Windows.
        data = path.read_bytes()
    except FileNotFoundError:
        return None
    profile = decode_opening_profile(data)
    view = profile_view(profile)
    view.extra_save = BasicExtraSave()
    view.extra_save.save_obj = profile["extra"]
    return view


def has_opening_visit_today(player_data, uid):
    visits = player_data.extra_save.save_obj.get(FRIEND_VISITS, {})
    return visits.get(uid) == mission_day(int(faketime()))


def _friend_medal_template(profile, group_id):
    table = const_json_loader[MEDAL_TABLE]
    group = next((
        group for _, category in table["medalTypeData"]
        for _, group in category["groupData"] or ()
        if group["groupId"] == group_id
    ), None)
    if group is None:
        return None

    group_medals = group["medalId"].copy()
    upgrades = {
        medal["medalId"]: medal["advancedMedal"]
        for _, medal in table["medalList"]
        if medal["medalId"] in group_medals and medal["advancedMedal"]
    }
    owned = profile["medal"]["medals"]
    medal_list = [
        medal_id
        for base_id in group_medals
        for medal_id in (base_id, upgrades.get(base_id))
        if medal_id and medal_id in owned and owned[medal_id]["fts"] > 0
    ]
    return {"groupId": group_id, "medalList": medal_list}


def _friend_medal_board(profile, board):
    if board:
        kind = board.get("type")
        if kind in (1, "CUSTOM"):
            layouts = profile["medal"]["custom"]["customs"]
            index = board.get("custom")
            if index and index in layouts:
                return {"type": kind, "custom": layouts[index].copy(), "template": None}
        if kind in (2, "TEMPLATE") and board.get("template"):
            template = _friend_medal_template(profile, board["template"])
            if template is not None:
                return {"type": kind, "custom": None, "template": template}
    return {"type": "EMPTY", "custom": None, "template": None}


def _shared_assist(profile, selection):
    """A friend receives the operator with the skills and modules chosen for support."""
    if not selection or "charInstId" not in selection:
        return selection
    key = str(selection["charInstId"])
    chars = profile["troop"]["chars"]
    if key not in chars:
        return None
    char = copy_mission_state(chars[key])
    convert_char_obj_to_assist_char_obj(char)
    for field in ("skillIndex", "currentEquip", "currentTmpl"):
        if field in selection:
            char[field] = selection[field]
    for form, choice in (selection.get("tmpl") or {}).items():
        if form in char.get("tmpl", {}):
            char["tmpl"][form].update(choice)
    return char


def friend_card(profile, uid, recent=False, *, info_share=0, info_share_visited=0, clues=None):
    status = copy_mission_state(profile["status"])
    social = copy_mission_state(profile["social"])
    style = copy_mission_state(profile["nameCardStyle"])
    return {
        "uid": uid,
        "nickName": status["nickName"],
        "nickNumber": status["nickNumber"],
        "serverName": status["serverName"],
        "level": status["level"],
        "lastOnlineTime": status["lastOnlineTs"],
        "recentVisited": recent,
        "avatar": status["avatar"],
        "secretary": status["secretary"],
        "secretarySkinId": status["secretarySkinId"],
        "secretarySkinSp": status.get("secretarySkinSp", False),
        "assistCharList": [_shared_assist(profile, slot) for slot in social["assistCharList"]],
        **(clues or {"board": [], "clueSendToMe": 0, "clueReceiveFromMe": []}),
        "infoShare": info_share,
        "infoShareVisited": info_share_visited,
        "skin": style["skin"],
        "friendPrivate": bool(profile["setting"]["friendPrivate"]),
        "registerTs": status["registerTs"],
        "birthday": status["birthday"],
        "mainStageProgress": status["mainStageProgress"],
        "charCnt": sum(1 for _ in mapping_items(profile["troop"]["chars"])),
        "skinCnt": sum(1 for _ in mapping_items(profile["skin"]["characterSkins"])),
        "furnCnt": sum(1 for _ in mapping_items(profile["building"]["furniture"])),
        "resume": status["resume"],
        "teamV2": {team: len(members) for team, members in copy_mission_state(profile["dexNav"]["teamV2"]).items()},
        "medalBoard": _friend_medal_board(profile, social.get("medalBoard")),
        "medalBoardList": [_friend_medal_board(profile, board) for board in social.get("medalBoardList") or ()],
        "nameCardStyle": style,
        "equipStatus": {},
        "magazineBoard": [],
    }


def get_opening_friend_card(player_data, uid):
    from ..building.clue import friend_clue_info

    state, own = social_context(player_data)
    profile = profile_by_uid(state, uid)
    if profile is None:
        return None
    now = int(faketime())
    end, party_id = active_info_share(profile, now)
    return friend_card(
        profile, uid, has_opening_visit_today(player_data, uid),
        info_share=end, info_share_visited=int(visited_opening_party(state, uid, own, party_id, now)),
        clues=friend_clue_info(profile, state, own, uid, now),
    )


def sort_friends(player_data, kind, query=""):
    state, uid = social_context(player_data, find_existing=kind == 0)
    if kind == 2:
        return {"result": [{"uid": incoming} for incoming in incoming_opening_requests(state, uid)]}
    query = query.strip().casefold()
    if kind not in (0, 1) or (kind == 0 and not query):
        return {"result": []}
    ids = state["uids"].values() if kind == 0 else friend_ids(state, uid)
    result = []
    now = int(faketime())
    for other_uid in ids:
        if uid == other_uid:
            continue
        profile = profile_by_uid(state, other_uid)
        if profile is None:
            continue
        status = profile["status"]
        if kind == 0 and query != other_uid:
            nickname = status["nickName"].casefold()
            matches = query == f'{nickname}#{status["nickNumber"]}' if "#" in query else query in nickname
            if not matches:
                continue
        end, party_id = active_info_share(profile, now)
        result.append({
            "uid": other_uid,
            "level": status["level"],
            "lastOnlineTime": status["lastOnlineTs"],
            "recentVisited": has_opening_visit_today(player_data, other_uid),
            "infoShare": end,
            "infoShareVisited": int(visited_opening_party(state, other_uid, uid, party_id, now)),
            "activity": {},
        })
    response = {"result": result}
    if kind == 1:
        response["starFriendList"] = state.get("starFriendList", {}).get(uid, [])
    return response


def set_star_friends(player_data, ids):
    state, uid = social_context(player_data)
    stars = state.setdefault("starFriendList", {})
    selected = list(dict.fromkeys(ids))
    limit = const_json_loader[GAMEDATA_CONST]["maxStarFriendNum"]
    if len(selected) > limit or not set(selected).issubset(friend_ids(state, uid)):
        return {"result": 1, "newIdList": stars.get(uid, [])}
    stars[uid] = selected
    write_opening_profile(OPENING_SOCIAL_PATH, state)
    return {"result": 0, "newIdList": selected}


def friend_details(player_data, requested, mode):
    from ..building.clue import friend_clue_info

    state, uid = social_context(player_data)
    friends = friend_ids(state, uid)
    if mode == "friends":
        permitted = friends
    elif mode == "requestList":
        permitted = incoming_opening_requests(state, uid)
    else:
        permitted = state["uids"].values()

    details, ids, statuses = [], [], []
    now = int(faketime())
    for other in dict.fromkeys(map(str, requested)):
        if other not in permitted or other == uid:
            continue
        profile = profile_by_uid(state, other)
        if profile is None:
            continue
        end, party_id = active_info_share(profile, now)
        details.append(friend_card(
            profile, other, has_opening_visit_today(player_data, other),
            info_share=end, info_share_visited=int(visited_opening_party(state, other, uid, party_id, now)),
            clues=friend_clue_info(profile, state, uid, other, now),
        ))
        ids.append(other)
        if mode == "players":
            if other in friends:
                statuses.append(2)
            elif [uid, other] in state["requests"]:
                statuses.append(1)
            else:
                statuses.append(0)
    result = {mode: details, "resultIdList": ids}
    if mode == "friends":
        result["friendAlias"] = [""] * len(ids)
    elif mode == "players":
        result["friendStatusList"] = statuses
    return result


def name_card_with_status(player_data, uid):
    result = friend_details(player_data, [uid], "players")
    if not result["players"]:
        return {"friendStatus": -1, "nameCard": None}
    return {"friendStatus": result["friendStatusList"][0], "nameCard": result["players"][0]}


def friend_and_sent_lists(player_data):
    state, uid = social_context(player_data)
    return {
        "friendsList": [{"uid": friend, "friendAlias": None} for friend in friend_ids(state, uid)],
        "requestSendIdList": [target for sender, target in state["requests"] if sender == uid],
    }


def send_opening_friend_request(player_data, friend_id):
    state, uid = social_context(player_data)
    if friend_id == uid:
        return {"result": 3}
    profile = profile_by_uid(state, friend_id)
    if profile is None or profile["setting"]["friendPrivate"]:
        return {"result": 3}
    if sorted((uid, friend_id)) in state["friends"]:
        return {"result": 1}
    if [uid, friend_id] in state["requests"] or [friend_id, uid] in state["requests"]:
        return {"result": 2}
    state["requests"].append([uid, friend_id])
    write_opening_profile(OPENING_SOCIAL_PATH, state)
    return {"result": 0}


def process_opening_friend_request(player_data, friend_id, action):
    state, uid = social_context(player_data)
    pending = [friend_id, uid]
    pair = sorted((uid, friend_id))
    if action not in (0, 1):
        return {"result": 1}
    if pending not in state["requests"]:
        refresh_opening_social_status(player_data, state, uid)
        return {"result": 0 if action == 1 and pair in state["friends"] else 1}
    state["requests"].remove(pending)
    if action == 1:
        state["friends"].append(pair)
    write_opening_profile(OPENING_SOCIAL_PATH, state)
    refresh_opening_social_status(player_data, state, uid)
    return {"result": 0}


def delete_opening_friend(player_data, friend_id):
    state, uid = social_context(player_data)
    pair = sorted((uid, friend_id))
    if pair in state["friends"]:
        state["friends"].remove(pair)
        stars = state.get("starFriendList", {})
        for owner, other in ((uid, friend_id), (friend_id, uid)):
            if other in stars.get(owner, []):
                stars[owner].remove(other)
        write_opening_profile(OPENING_SOCIAL_PATH, state)
    return {}


def view_opening_friend_message_board(player_data, friend_id):
    state, uid = social_context(player_data)
    if friend_id not in friend_ids(state, uid):
        return building_error("The player is not a friend", "building_visit_not_friend")
    return get_others_opening_message_board(state, friend_id, int(faketime()))


def send_opening_friend_visit_emoji(player_data, friend_id, emoji):
    state, uid = social_context(player_data)
    if friend_id not in friend_ids(state, uid):
        return building_error("The player is not a friend", "building_visit_not_friend")
    response, changed = record_opening_visit_emoji(state, friend_id, uid, emoji, int(faketime()))
    if changed:
        write_opening_profile(OPENING_SOCIAL_PATH, state)
    return response


def visit_opening_friend_base(player_data, friend_id):
    if not building_available(player_data):
        return building_error("The base is locked", "building_locked")
    state, uid = social_context(player_data)
    if friend_id not in friend_ids(state, uid):
        return building_error("The player is not a friend", "building_visit_not_friend")
    profile = profile_by_uid(state, friend_id)
    if profile is None or not building_available(profile):
        return building_error("The friend's base is not available", "building_visit_unavailable")
    status = copy_mission_state(profile["status"])
    building = profile["building"]
    room_data = building["rooms"]
    owner = {key: status[key] for key in ("nickName", "nickNumber", "level", "avatar", "secretary", "secretarySkinId")}
    owner.update(uid=friend_id, secretarySkinSp=status.get("secretarySkinSp", False))
    skin = profile["nameCardStyle"]["skin"]
    owner["nameCardSkinId"] = skin["selected"]
    templates = skin["tmpl"]
    owner["nameCardSkinTmpl"] = templates[skin["selected"]] if skin["selected"] in templates else 0
    snapshot = {
        "owner": owner,
        "chars": {key: {"charId": char["charId"], "skin": char["skin"]}
                  for key, char in mapping_items(profile["troop"]["chars"])},
        "roomSlots": copy_mission_state(building["roomSlots"]),
        "rooms": {room: copy_mission_state(room_data[room])
                  for room in ("DORMITORY", "MEETING", "PRIVATE") if room in room_data},
        "music": copy_mission_state(building["music"]),
    }
    now = int(faketime())
    meeting = built_visit_meeting(profile)
    party_id = 0
    if meeting is not None:
        start, end, party_id = info_share_window(profile, meeting["infoShare"], now)
        meeting_slot = const_json_loader[BUILDING_DATA]["meetingSlotId"]
        info = snapshot["rooms"]["MEETING"][meeting_slot]["infoShare"]
        info["ts"] = end
        if not start <= now < end:
            party_id = 0
            if end and end <= now:
                info["reward"] = 1
    if record_opening_visit(
        state, friend_id, uid, player_data, meeting is not None, party_id, now
    ):
        write_opening_profile(OPENING_SOCIAL_PATH, state)
    if not has_opening_visit_today(player_data, friend_id):
        visits = player_data.extra_save.save_obj.setdefault(FRIEND_VISITS, {})
        visits[friend_id] = mission_day(now)
        record_opening_mission_progress(player_data, "VisitBuilding")
    rewards = award_opening_party_visit(player_data, friend_id, party_id, now)
    return {"snapshot": snapshot, "visitorList": [], "rewards": rewards, "notice": 0}
