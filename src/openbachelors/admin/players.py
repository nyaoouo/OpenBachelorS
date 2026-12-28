import logging
import os
import re
import time
from pathlib import Path
from urllib.parse import quote

from ..const.filepath import CHAR_PATCH_TABLE, CHARACTER_TABLE, OPENING_SAV_DIRPATH, TMPL_JSON
from ..util.const_json_loader import ConstJson, const_json_loader
from ..util.helper import MAX_USERNAME_LENGTH, str_tag_cn_dict
from ..user.guide import skip_opening_guides
from ..user.local_operator import OWNED, STAND_IN, remove_dex, replace_in_profile
from ..special_operator.nodes import operator_removed
from ..util.profile_store import (
    backup_opening_profile,
    encode_opening_profile_dir,
    get_opening_profile_lock,
    get_opening_profile_path,
    iter_opening_profiles,
    load_opening_profile,
    write_opening_profile,
)
from ..util.save_layout import append_layout_record, parked_id
from ..util.player_data import DeltaJson, OverlayJson
from ..util.windows_sharing import retry_windows_sharing


logger = logging.getLogger(__name__)
MAX_PROFILE_DIR_LENGTH = 200


class OperatorNotOwned(Exception):
    pass


def existing_player_path(player_id):
    if (
        not isinstance(player_id, str)
        or not player_id
        or player_id in (".", "..")
        or Path(player_id).name != player_id
    ):
        raise FileNotFoundError("未找到该开荒存档")
    try:
        if len(encode_opening_profile_dir(player_id)) > MAX_PROFILE_DIR_LENGTH:
            raise FileNotFoundError("未找到该开荒存档")
    except UnicodeEncodeError:
        raise FileNotFoundError("未找到该开荒存档") from None
    return get_opening_profile_path(OPENING_SAV_DIRPATH, player_id)


def is_openable_id(player_id):
    try:
        existing_player_path(player_id)
    except FileNotFoundError:
        return False
    return True


async def load_existing_player(path):
    profile = await load_opening_profile(path)
    if profile is None:
        raise FileNotFoundError("未找到该开荒存档")
    return profile


def profile_view(profile):
    saved = profile["delta"]
    pending = profile["pending_delta"]
    saved_view = OverlayJson(
        ConstJson(profile["template"]),
        DeltaJson(saved["modified"].copy(), saved["deleted"].copy()),
    )
    return OverlayJson(
        saved_view, DeltaJson(pending["modified"], pending["deleted"])
    )


def profile_status(profile):
    return profile_view(profile)["status"]


def player_identity(player_id, status):
    return {
        "id": player_id,
        "name": (status["nickName"] or player_id) if "nickName" in status else player_id,
        "number": status["nickNumber"] if "nickNumber" in status else "",
    }


async def list_players():
    players = []
    for player_id, path in iter_opening_profiles(OPENING_SAV_DIRPATH):
        if not is_openable_id(player_id):
            continue
        async with get_opening_profile_lock(path):
            try:
                profile = await load_existing_player(path)
                players.append(player_identity(player_id, profile_status(profile)))
            except (FileNotFoundError, ValueError, KeyError) as error:
                logger.warning("Could not read opening profile %s: %s", path, error)
    return players


async def get_player_identity(player_id):
    path = existing_player_path(player_id)
    async with get_opening_profile_lock(path):
        profile = await load_existing_player(path)
        return player_identity(player_id, profile_status(profile))


async def get_player_snapshot(player_id):
    path = existing_player_path(player_id)
    async with get_opening_profile_lock(path):
        profile = await load_existing_player(path)
    return profile_view(profile).copy()


async def get_player_roster(player_id):
    path = existing_player_path(player_id)
    async with get_opening_profile_lock(path):
        profile = await load_existing_player(path)
        owned = profile_view(profile)["troop"]["chars"]
        characters = const_json_loader[CHARACTER_TABLE]
        forms = const_json_loader[CHAR_PATCH_TABLE]["patchChars"]
        operators = []
        # A local operator switched off stays in the save until the next login parks her.
        local = profile["extra"].get(OWNED, {})
        for inst_id, char in owned:
            char_id = char["charId"]
            if char_id in local and char_id not in const_json_loader.local_operator:
                continue
            form_id = char["currentTmpl"] if "currentTmpl" in char else None
            definition = characters[char_id] if char_id in characters else None
            form = forms[form_id] if form_id in forms else definition
            profession = form["profession"] if form is not None else ""
            operators.append({
                "instId": inst_id,
                "id": char_id,
                "name": definition["name"] if definition is not None else char_id,
                "profession": str_tag_cn_dict.get(profession, profession).removesuffix("干员"),
                "rarity": int(definition["rarity"].rpartition("_")[2]) if definition is not None else None,
                "phase": char["evolvePhase"],
                "level": char["level"],
                "potential": char["potentialRank"] + 1,
            })
    return sorted(operators, key=lambda row: (
        -(row["rarity"] or 0), -row["phase"], -row["level"], row["name"], row["id"],
    ))


async def update_player_identity(player_id, name, number):
    name = name.strip()
    number = number.strip()
    if not 1 <= len(name) <= 20:
        raise ValueError("昵称需为 1 至 20 个字符。")
    if not re.fullmatch(r"[0-9]{4}", number):
        raise ValueError("后缀需为四位数字。")

    path = existing_player_path(player_id)
    async with get_opening_profile_lock(path):
        profile = await load_existing_player(path)
        status = profile_status(profile)
        status["nickName"] = name
        status["nickNumber"] = number
        write_opening_profile(path, profile)
        return player_identity(player_id, status)


async def skip_player_tutorial(player_id):
    path = existing_player_path(player_id)
    async with get_opening_profile_lock(path):
        profile = await load_existing_player(path)
        if not skip_opening_guides(profile_status(profile)):
            return {"id": player_id, "backup": None}
        backup = backup_opening_profile(path, "skip-tutorial")
        write_opening_profile(path, profile)
    return {"id": player_id, "backup": backup.as_posix()}


async def reassign_player(player_id, login):
    source = existing_player_path(player_id)
    if not isinstance(login, str) or not login:
        raise ValueError("请输入新的登录账号。")
    try:
        target_id = quote(login, safe="")
    except UnicodeEncodeError:
        raise ValueError("登录账号无效。") from None
    if len(target_id) > MAX_USERNAME_LENGTH:
        raise ValueError("登录账号过长。")
    if target_id == player_id:
        raise ValueError("新账号与当前账号相同。")

    target = get_opening_profile_path(OPENING_SAV_DIRPATH, target_id)
    first, second = sorted((source, target), key=str)
    async with get_opening_profile_lock(first), get_opening_profile_lock(second):
        if not source.is_file():
            raise FileNotFoundError("未找到该开荒存档")
        parked = parked_dir = None
        if os.path.lexists(target.parent):
            parked = parked_id(target_id, OPENING_SAV_DIRPATH)
            parked_dir = get_opening_profile_path(OPENING_SAV_DIRPATH, parked).parent
            retry_windows_sharing(os.rename, target.parent, parked_dir)
        try:
            retry_windows_sharing(os.rename, source.parent, target.parent)
        except Exception:
            if parked is not None:
                try:
                    retry_windows_sharing(os.rename, parked_dir, target.parent)
                except OSError:
                    logger.exception("Could not restore %s from %s", target.parent, parked_dir)
            raise
        append_layout_record(
            "reassignments", {"time": int(time.time()), "from": player_id, "to": target_id, "parked": parked}
        )
        logger.info("Reassigned opening save %s to %s (parked: %s)", player_id, target_id, parked)
    return {"id": target_id, "parked": parked}


def emptied(values, inst_id):
    return [-1 if str(value) == inst_id else value for value in values]


def clear_building(building, extra, inst_id):
    from ..building.facilities import TRAINING

    for _, slot in building["roomSlots"]:
        staff = slot["charInstIds"].copy() if "charInstIds" in slot else []
        if inst_id in map(str, staff):
            slot["charInstIds"] = emptied(staff, inst_id)
    for _, rooms in building["rooms"]:
        for _, room in rooms:
            if "presetQueue" in room:
                queues = room["presetQueue"].copy()
                if any(inst_id in map(str, queue) for queue in queues):
                    room["presetQueue"] = [emptied(queue, inst_id) for queue in queues]
            if "owners" in room:
                owners = room["owners"].copy()
                if inst_id in map(str, owners):
                    room["owners"] = emptied(owners, inst_id)
    assist = building["assist"].copy()
    if inst_id in map(str, assist):
        building["assist"] = emptied(assist, inst_id)

    running = extra[TRAINING] if TRAINING in extra else {}
    for slot_id, room in building["rooms"]["TRAINING"] if "TRAINING" in building["rooms"] else ():
        if "trainer" not in room or "trainee" not in room:
            continue
        if str(room["trainer"]["charInstId"]) == inst_id:
            room["trainer"]["charInstId"] = -1
            room["trainer"]["state"] = 0
        if str(room["trainee"]["charInstId"]) == inst_id:
            room["trainee"]["charInstId"] = -1
            room["trainee"]["state"] = 0
            room["trainee"]["targetSkill"] = -1
            room["trainee"]["processPoint"] = 0
            room["trainee"]["speed"] = 1
        if slot_id in running and str(running[slot_id]["trainee"]) == inst_id:
            del running[slot_id]
            room["state"] = 0
            room["completeWorkTime"] = -1
            room["buff"]["speed"] = 0
    if TRAINING in extra and not running:
        del extra[TRAINING]
    if inst_id in building["chars"]:
        del building["chars"][inst_id]


def fallback_operator(chars):
    """The operator that stands in for a removed one: the template's secretary if owned, else the lowest id."""
    owned = {char["charId"]: (inst_id, char) for inst_id, char in chars}
    template = const_json_loader[TMPL_JSON]["status"]
    if template["secretary"] in owned:
        return template["secretary"], template["secretarySkinId"], int(owned[template["secretary"]][0])
    inst_id, char = min(owned.values(), key=lambda pair: int(pair[0]))
    skin = char["skin"] if "skin" in char and char["skin"] else f"{char['charId']}#1"
    return char["charId"], skin, int(inst_id)


def is_assist_of(card, inst_id, char_id):
    if not isinstance(card, dict):
        return False
    return str(card["charInstId"]) == inst_id if "charInstId" in card else card.get("charId") == char_id


def holds_inst(slot, inst_id):
    return str(slot["charInstId"] if isinstance(slot, dict) and "charInstId" in slot else slot) == inst_id


def clear_profile_references(view, extra, inst_id, char_id):
    troop = view["troop"]
    for _, squad in troop["squads"]:
        slots = squad["slots"].copy()
        kept = [
            None if isinstance(slot, dict) and str(slot.get("charInstId")) == inst_id else slot for slot in slots
        ]
        if kept != slots:
            squad["slots"] = kept
    if not any(char["charId"] == char_id for _, char in troop["chars"]) and char_id in troop["charGroup"]:
        del troop["charGroup"][char_id]
    if "spOperator" in troop and char_id in troop["spOperator"]:
        del troop["spOperator"][char_id]
    operator_removed(view, extra, char_id)
    clear_building(view["building"], extra, inst_id)
    gallery = view["gallery"]
    magazine = gallery["magazineSquad"].copy()
    if any(holds_inst(slot, inst_id) for slot in magazine):
        gallery["magazineSquad"] = [slot for slot in magazine if not holds_inst(slot, inst_id)]

    stand_in, stand_in_skin, stand_in_inst = fallback_operator(troop["chars"])
    social = view["social"]
    cards = social["assistCharList"].copy()
    if any(is_assist_of(card, inst_id, char_id) for card in cards):
        social["assistCharList"] = [None if is_assist_of(card, inst_id, char_id) else card for card in cards]
    status = view["status"]
    if status["secretary"] == char_id:
        status["secretary"] = stand_in
        status["secretarySkinId"] = stand_in_skin
        status["secretarySkinSp"] = False
    for _, preset in view["charRotation"]["preset"]:
        if "profile" in preset and (
            ("profileInst" in preset and str(preset["profileInst"]) == inst_id)
            or str(preset["profile"]).partition("#")[0] == char_id
        ):
            preset["profile"] = stand_in_skin
            preset["profileInst"] = stand_in_inst
            preset["profileSp"] = False
        shown = preset["slots"].copy() if "slots" in preset else []
        kept = [card for card in shown if not (isinstance(card, dict) and card.get("charId") == char_id)]
        if kept != shown:
            preset["slots"] = kept or [{"charId": stand_in, "skinId": stand_in_skin, "skinSp": False}]
    mission = view["mission"]
    if "pinnedSpecialOperator" in mission and mission["pinnedSpecialOperator"] == char_id:
        mission["pinnedSpecialOperator"] = None


async def remove_player_operator(player_id, inst_id):
    path = existing_player_path(player_id)
    async with get_opening_profile_lock(path):
        profile = await load_existing_player(path)
        view = profile_view(profile)
        chars = view["troop"]["chars"]
        if inst_id not in chars:
            raise OperatorNotOwned(inst_id)
        if len(chars) < 2:
            raise ValueError("至少需要保留一名干员。")
        char_id = chars[inst_id]["charId"]
        local = profile["extra"].get(OWNED, {})
        if local and char_id not in local and all(key == inst_id or row["charId"] in local for key, row in chars):
            raise ValueError("至少需要保留一名常规干员。")
        backup = backup_opening_profile(path, "remove-operator")
        del chars[inst_id]
        clear_profile_references(view, profile["extra"], inst_id, char_id)
        # The squads of the events and modes.
        deltas = [profile[part]["modified"] for part in ("delta", "pending_delta")]
        names = profile["extra"].get(STAND_IN, {}).get(char_id, {}) if char_id in local else {}
        replace_in_profile(deltas, profile["extra"], inst_id, names)
        if char_id in local and not local[char_id]:
            del local[char_id]
            remove_dex(view, char_id, inst_id)
        write_opening_profile(path, profile)
    return {"id": player_id, "removed": char_id, "instId": inst_id, "backup": backup.as_posix()}
