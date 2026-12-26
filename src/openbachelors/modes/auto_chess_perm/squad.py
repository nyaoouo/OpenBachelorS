"""act3autochess 卫戍协议:规程: the operator slots of the deploy page and the rows a game takes from them."""
from ...const.filepath import SKIN_TABLE
from ...util.const_json_loader import const_json_loader
from . import effects, pieces, settle
from .state import common_table, refresh_state, season_state, season_table

# AutoChessCharType
OWN, BACK_UP, DIY, PRESET = 0, 1, 3, 4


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


def refresh_season(player_data):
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
    for chess_id, row in season_table()["charShopChessDatas"]:
        old = squad[chess_id].copy() if chess_id in squad else None
        if row["chessType"] == "DIY":
            if old is None:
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
            slot = _fixed_slot(chess_id, row, owned)
            # The chosen skill and module stay with the same operator.
            if old is not None and (old["charId"], old["tmplId"]) == (slot["charId"], slot["tmplId"]):
                slot["skillIndex"], slot["currentEquip"] = old["skillIndex"], old["currentEquip"]
            report = changed
        if slot != old:
            squad[chess_id] = slot
            if old is not None:
                report.append(chess_id)
    return changed, diy_changed


def set_deploy(player_data, chess_pool):
    squad = season_state(player_data)["chessSquad"]
    for chess_id, choice in chess_pool.items():
        slot = squad[chess_id]
        slot["skillIndex"] = choice["skillIndex"]
        slot["currentEquip"] = choice["currentEquip"]


def set_diy(player_data, diy_pool):
    squad = season_state(player_data)["chessSquad"]
    chess = season_table()["charShopChessDatas"]
    owned = _owned(player_data)
    for chess_id, choice in diy_pool.items():
        key = choice["diyChar"]
        if chess_id not in chess or chess[chess_id]["chessType"] != "DIY" or key not in owned:
            raise ValueError("Invalid own operator")
        slot = _own_slot(chess_id, key, owned, choice["skillIndex"], choice["currentEquip"], DIY)
        slot["diyBackupChessId"] = choice["origChessId"]
        squad[chess_id] = slot


def remove_slot(player_data, chess_id):
    """Empty an own-operator slot; a fixed slot goes back to its default."""
    row = season_table()["charShopChessDatas"][chess_id]
    squad = season_state(player_data)["chessSquad"]
    if row["chessType"] != "DIY":
        squad[chess_id] = _fixed_slot(chess_id, row, _owned(player_data))
    elif chess_id in squad:
        del squad[chess_id]


def _slot_bonds(chess_id, slot):
    piece = pieces.catalog()[pieces.identifier_of(chess_id)]
    return pieces.own_bonds(slot["charId"]) if slot["type"] == DIY else list(piece.bonds)


def own_operators(player_data):
    """{chessIdentifier: bonds} of the player's own operators on the deploy page."""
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
