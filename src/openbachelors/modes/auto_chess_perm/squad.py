"""act3autochess 卫戍协议:规程: the operator slots of the deploy page and the rows a game takes from them."""
from ...const.filepath import SKIN_TABLE
from ...mission.missions import mission_day
from ...util.assist_ext import squad_assist
from ...util.const_json_loader import const_json_loader
from ...util.faketime import faketime
from ...util.helper import get_char_num_id, get_friend_uid_from_assist_lst_idx
from . import effects, pieces, settle
from .state import SEASON, common_table, refresh_state, saved, season_state, season_table, served

# AutoChessCharType
OWN, BACK_UP, ASSIST, DIY, PRESET = 0, 1, 2, 3, 4
COMMON_ASSISTS = "data/auto_chess_assists.json"
ASSIST_REFRESHES = 3


def _owned(player_data):
    """{operator or form id: (operator, skin)} of the player."""
    owned = {}
    for _, char in player_data["troop"]["chars"]:
        if "tmpl" in char and len(char["tmpl"]):
            for tmpl_id, form in char["tmpl"]:
                owned[tmpl_id] = char, form["skinId"]
        else:
            owned[char["charId"]] = char, char["skin"]
    return owned


def _cultivate_effect(char):
    """The effect of the highest row of cultivateEffectList the operator has reached."""
    reached = [
        row for _, row in common_table()["cultivateEffectList"]
        if (char["evolvePhase"], char["level"]) >= (int(row["evolvePhase"].rsplit("_", 1)[-1]), row["charLevel"])
    ]
    return max(reached, key=lambda row: row["cultivateNum"])["effectId"]


def _table_skin(char_id, tmpl_id, preset):
    """A preset operator wears the skin of its highest elite phase, a reserve one the skin it starts with."""
    skins = const_json_loader[SKIN_TABLE]
    if tmpl_id is not None and tmpl_id != char_id:
        return skins["buildinPatchMap"][char_id][tmpl_id]
    phases = skins["buildinEvolveMap"][char_id]
    return max(phases)[1] if preset else phases["0"]


def _own_slot(chess_id, key, owned, skill_index, equip, kind):
    char, skin = owned[key]
    char_id = char["charId"]
    return {
        "chessId": chess_id, "charId": char_id, "tmplId": key if key != char_id else None,
        "cultivateEffect": _cultivate_effect(char), "currentEquip": equip, "skin": skin, "type": kind,
        "potentialRank": char["potentialRank"], "skillIndex": skill_index,
    }


def _fixed_slot(chess_id, row, owned):
    """The player's own operator, else the preset or the reserve one of the table."""
    key = row["tmplId"] or row["charId"]
    if key in owned:
        return _own_slot(chess_id, key, owned, row["defaultSkillIndex"], row["defaultUniEquipId"], OWN)
    preset = row["chessType"] == "PRESET"
    char_id, tmpl_id = (row["charId"], row["tmplId"]) if preset else (row["backupCharId"], row["backupTmplId"])
    return {
        "chessId": chess_id, "charId": char_id, "tmplId": tmpl_id, "cultivateEffect": None,
        "currentEquip": row["defaultUniEquipId" if preset else "backupCharUniEquipId"],
        "skin": _table_skin(char_id, tmpl_id, preset), "type": PRESET if preset else BACK_UP,
        "potentialRank": 0 if preset else row["backupCharPotRank"],
        "skillIndex": row["defaultSkillIndex" if preset else "backupCharSkillIndex"],
    }


def _replace_slot(squad, chess_id, slot):
    # OverlayJson merges nested dictionaries. A replacement must also forget the lender.
    if chess_id in squad and "assistInfo" in squad[chess_id]:
        del squad[chess_id]["assistInfo"]
    squad[chess_id] = slot


def refresh_season(player_data, *, sync=False):
    """Bring the synced state up to date; returns the changed slot ids, own-operator slots listed apart."""
    changed, diy_changed = [], []
    if not refresh_state(player_data):
        return changed, diy_changed
    effects.report_unsupported()
    bands = player_data["autochessPerm"]["band"]
    for band_id, row in common_table()["bandDataDict"]:
        if row["conditionType"] is None and band_id not in bands and effects.band_supported(band_id):
            bands[band_id] = 1
    for refresh in settle.BOOKINGS.hooks("refresh"):
        refresh(player_data)
    squad = season_state(player_data)["chessSquad"]
    owned = _owned(player_data)
    chess = season_table()["charShopChessDatas"]
    for chess_id, row in chess:
        old = squad[chess_id].copy() if chess_id in squad else None
        if row["chessType"] == "DIY":
            if old is None:
                continue
            origin = old["diyBackupChessId"]
            if origin and origin in squad and squad[origin]["type"] in (OWN, ASSIST):
                continue
            if (old["tmplId"] or old["charId"]) not in owned:
                del squad[chess_id]
                diy_changed.append(chess_id)
                continue
            slot = _own_slot(
                chess_id, old["tmplId"] or old["charId"], owned, old["skillIndex"], old["currentEquip"], DIY,
            )
            slot["diyBackupChessId"] = old["diyBackupChessId"]
            report = diy_changed
        else:
            if (
                old and old["type"] == ASSIST and row["chessType"] == "NORMAL"
                and old["charId"] == row["charId"] and (row["tmplId"] or row["charId"]) not in owned
            ):
                continue
            slot = _fixed_slot(chess_id, row, owned)
            if old and old.get("assistInfo") is None:
                old.pop("assistInfo", None)
            # The chosen skill and module stay with the same operator.
            if old is not None and (old["charId"], old["tmplId"]) == (slot["charId"], slot["tmplId"]):
                slot["skillIndex"], slot["currentEquip"] = old["skillIndex"], old["currentEquip"]
            report = changed
        if slot != old:
            _replace_slot(squad, chess_id, slot)
            if old is not None:
                report.append(chess_id)
                if old["type"] == ASSIST and slot["type"] == OWN and not sync:
                    # A login or a mission refresh can see the new operator before syncInfo.
                    saved(player_data).setdefault("withdrawn", []).append(chess_id)
    if sync:
        changed = list(dict.fromkeys(changed + saved(player_data).pop("withdrawn", [])))
    return changed, diy_changed


def _available(player_data, char_id, *, query=False):
    if char_id in const_json_loader[COMMON_ASSISTS]:
        return True
    # The picker sends the same request on opening and on refresh.
    store = saved(player_data)
    day = mission_day(int(faketime()))
    if store.get("assistDay") != day:
        store.update(assistDay=day, assistQueries={})
    counts = store["assistQueries"]
    if query and counts.get(char_id, 0) <= ASSIST_REFRESHES:
        counts[char_id] = counts.get(char_id, 0) + 1
    return counts.get(char_id, 0) > ASSIST_REFRESHES


def _offer(player_data, char_id):
    uid = get_friend_uid_from_assist_lst_idx(get_char_num_id(char_id))
    return {**squad_assist(player_data, char_id, uid), "isStarFriend": False}


def assist_list(player_data, payload):
    if payload["actId"] != SEASON or not served():
        return []
    char_id = payload["charId"]
    if char_id in _owned(player_data):
        return []
    for _, row in season_table()["charShopChessDatas"]:
        if row["chessType"] == "NORMAL" and row["charId"] == char_id and not row["isHidden"]:
            return [_offer(player_data, char_id)] if _available(player_data, char_id, query=True) else []
    return []


def set_assist(player_data, payload):
    chess_id = payload["assistChessId"]
    if payload["actId"] != SEASON or not served():
        raise ValueError("Season is unavailable")
    chess = season_table()["charShopChessDatas"]
    squad = season_state(player_data)["chessSquad"]
    if chess_id not in chess or chess[chess_id]["chessType"] != "NORMAL" or chess[chess_id]["isHidden"]:
        raise ValueError("This slot has no support")
    row = chess[chess_id]
    char_id = row["charId"]
    if (row["tmplId"] or char_id) in _owned(player_data):
        raise ValueError("Operator already owned")
    if squad[chess_id]["type"] == ASSIST:
        return
    borrowed = sum(slot["type"] == ASSIST and not chess[key]["isHidden"] for key, slot in squad)
    if borrowed >= season_table()["constData"]["borrowCount"]:
        raise ValueError("助战已达上限")
    offer = _offer(player_data, char_id)
    if payload["assistUid"] != offer["uid"] or not _available(player_data, char_id):
        raise ValueError("Support unavailable")
    char = offer["assistCharList"][offer["assistSlotIndex"]]
    # AUTO_CHESS_FRIEND_ASSIST_TIPS: the tier supplies base stats and potential.
    squad[chess_id] = {
        "chessId": chess_id, "charId": char_id, "tmplId": row["tmplId"], "type": ASSIST,
        "cultivateEffect": None, "potentialRank": 0, "skin": char["skinId"],
        "skillIndex": char["skillIndex"], "currentEquip": char["currentEquip"],
        "assistInfo": {
            "uid": offer["uid"], "nickName": offer["nickName"], "nickNumber": offer["nickNumber"],
            "alias": offer["aliasName"] or "",
        },
    }


def set_deploy(player_data, chess_pool):
    squad = season_state(player_data)["chessSquad"]
    for chess_id, choice in chess_pool.items():
        slot = squad[chess_id]
        if slot["type"] == BACK_UP or (slot["type"] == DIY and slot["diyBackupChessId"]):
            continue
        slot["skillIndex"] = choice["skillIndex"]
        slot["currentEquip"] = choice["currentEquip"]


def set_diy(player_data, diy_pool):
    squad = season_state(player_data)["chessSquad"]
    chess = season_table()["charShopChessDatas"]
    owned = _owned(player_data)
    assigned = {
        slot["diyBackupChessId"] for key, slot in squad if key not in diy_pool and slot["type"] == DIY
    }
    for chess_id, choice in diy_pool.items():
        key = choice["diyChar"]
        if chess_id not in chess or chess[chess_id]["chessType"] != "DIY":
            raise ValueError("Invalid own operator")
        origin = choice["origChessId"]
        if origin:
            if (
                origin in assigned or origin not in squad or squad[origin]["type"] not in (OWN, ASSIST)
                or chess[origin]["chessType"] != "NORMAL" or chess[origin]["backupCharId"] != key
                or chess[origin]["chessLevel"] != chess[chess_id]["chessLevel"]
            ):
                raise ValueError("Reserve operator unavailable")
            assigned.add(origin)
            slot = _fixed_slot(chess_id, chess[origin], {})
            slot["type"] = DIY
        elif key in owned:
            slot = _own_slot(chess_id, key, owned, choice["skillIndex"], choice["currentEquip"], DIY)
        else:
            raise ValueError("Invalid own operator")
        slot["diyBackupChessId"] = origin
        squad[chess_id] = slot


def remove_slot(player_data, chess_id):
    """Empty an own-operator slot; a fixed slot goes back to its default."""
    row = season_table()["charShopChessDatas"][chess_id]
    squad = season_state(player_data)["chessSquad"]
    if row["chessType"] != "DIY":
        slot = _fixed_slot(chess_id, row, _owned(player_data))
        _replace_slot(squad, chess_id, slot)
        if slot["type"] == BACK_UP:
            for key, other in list(squad):
                if other["type"] == DIY and other["diyBackupChessId"] == chess_id:
                    del squad[key]
                    # A deleted slot makes chessSquad's deletion list unable to name a nested field.
                    squad[chess_id]["assistInfo"] = None
    elif chess_id in squad:
        del squad[chess_id]


def _slot_bonds(chess_id, slot):
    piece = pieces.catalog()[pieces.identifier_of(chess_id)]
    return pieces.own_bonds(slot["charId"]) if slot["type"] == DIY else list(piece.bonds)


def own_operators(player_data, run):
    """{chessIdentifier: bonds} of the DIY slots, frozen when the game starts."""
    if "squad" in run:
        return {
            pieces.identifier_of(row["chessId"]): row["bonds"] for row in run["squad"] if row["type"] == DIY
        }
    return {
        pieces.identifier_of(chess_id): _slot_bonds(chess_id, slot)
        for chess_id, slot in season_state(player_data)["chessSquad"] if slot["type"] == DIY
    }


def squad_rows(player_data):
    """The rows of StaticPlayer.Squad; which of them are banned is the game's to set."""
    squad = season_state(player_data)["chessSquad"]
    rows = []
    for chess_id, _ in season_table()["charShopChessDatas"]:
        if chess_id not in squad:
            continue
        slot = squad[chess_id].copy()
        rows.append({
            "chessId": chess_id, "charId": slot["charId"], "tmplId": slot["tmplId"] or "",
            "cultivateEffectId": slot["cultivateEffect"] or "", "currentEquip": slot["currentEquip"] or "",
            "skinId": slot["skin"] or "", "type": slot["type"], "potentialRank": slot["potentialRank"],
            "skillIndex": slot["skillIndex"], "bonds": _slot_bonds(chess_id, slot), "banned": False,
        })
    return rows
