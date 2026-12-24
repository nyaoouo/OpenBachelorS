from copy import deepcopy

from ..const.filepath import CHAR_PATCH_TABLE
from ..util.const_json_loader import const_json_loader
from .season import CRISIS_BEST_SNAPSHOTS, opening_crisis_catalog, opening_crisis_scores
from .comments import opening_crisis_comment_ids
from ..char_build.equipment import active_equipment_node, select_opening_equipment
from ..util.helper import convert_char_obj_to_assist_char_obj


_SHARED_CHAR_FIELDS = (
    "charId", "potentialRank", "skillIndex", "skinId", "skills", "currentEquip", "equip",
    "mainSkillLvl", "evolvePhase", "level", "favorPoint", "currentTmpl", "tmpl",
)


def record_opening_crisis_comments(detail, progress, response, attempt=None, summary=None):
    rules = detail["commentDataMap"]
    if not len(rules):
        return
    prior = progress["comment"].copy()
    obtained = set(prior)
    attempt = attempt or {}
    group = attempt.get("squadSnapshot") or {}
    matched = opening_crisis_comment_ids(
        rules, response["scoreCurrent"], group.get("squadCharList"),
        _selected_assist(attempt.get("assistFriend")), summary or {}, attempt.get("runeSlots") or (),
    )
    response["commentNew"] = [comment_id for comment_id in matched if comment_id not in obtained]
    if response["commentNew"]:
        progress["comment"] = [*prior, *response["commentNew"]]


def _selected_assist(assist, *, default_index=None):
    if not isinstance(assist, dict):
        return None
    if "assistCharList" not in assist:
        return assist.get("assistChar")
    operators = assist["assistCharList"]
    index = assist.get("assistSlotIndex", default_index)
    if isinstance(operators, list) and type(index) is int and 0 <= index < len(operators):
        return operators[index]
    return None


def _freeze_squad_member(char, slot, template_id):
    frozen = deepcopy(char) if isinstance(char, dict) else char.copy()
    loadout, form = active_equipment_node(frozen, template_id)
    if loadout is None:
        return None
    if frozen.get("tmpl"):
        frozen["currentTmpl"] = form

    form_slots = slot.get("tmpl")
    form_slot = form_slots.get(form) if isinstance(form_slots, dict) else None
    selection = slot | form_slot if isinstance(form_slot, dict) else slot
    index = selection.get("skillIndex")
    skills = loadout.get("skills", ())
    if type(index) is int and 0 <= index < len(skills) and skills[index].get("unlock"):
        loadout["defaultSkillIndex"] = index
    if "currentEquip" in selection:
        equip_id = selection["currentEquip"]
        if equip_id is None or isinstance(equip_id, str) and (
            not equip_id or select_opening_equipment(frozen, equip_id, form)
        ):
            loadout["currentEquip"] = equip_id

    convert_char_obj_to_assist_char_obj(frozen)
    return {key: frozen[key] for key in _SHARED_CHAR_FIELDS if key in frozen}


def opening_crisis_squad_snapshot(player_data, squad, assist, *, historical=False):
    roster = player_data["troop"]["chars"]
    patch_infos = const_json_loader[CHAR_PATCH_TABLE]["infos"] if historical else None
    freeze_detail = not historical and isinstance(squad, dict)
    squad = squad if isinstance(squad, dict) else {}
    members, detail = [], []
    for slot in squad.get("slots") or ():
        if not isinstance(slot, dict):
            continue
        inst_id = str(slot.get("charInstId", ""))
        if inst_id not in roster:
            continue
        char = roster[inst_id]
        char_id = char["charId"]
        tmpl_id = slot.get("currentTmpl") or slot.get("tmplId")
        if not tmpl_id:
            if historical:
                # A multi-form operator needs a form recorded at battle time.
                if char_id in patch_infos and len(patch_infos[char_id]["tmplIds"]) > 1:
                    continue
            elif "currentTmpl" in char:
                tmpl_id = char["currentTmpl"]
        form = tmpl_id or char_id
        if freeze_detail:
            if not isinstance(form, str):
                continue
            member = _freeze_squad_member(char, slot, form)
            # A requested but unavailable form is neither a portrait nor profession evidence.
            if member is None:
                continue
            detail.append(member)
        members.append({"charId": char_id, "currTmplId": form})
    # Older snapshots used the first skin for display. It is not evidence of squad membership.
    assist_char = assist if historical and _has_saved_char_id(assist) else _selected_assist(assist, default_index=0)
    snapshot = {
        "squadCharList": members,
        "assistSkinId": (assist_char.get("skinId") or "") if isinstance(assist_char, dict) else "",
    }
    if freeze_detail:
        snapshot["squadDetail"] = detail
    return snapshot


def opening_crisis_snapshots(player_data):
    simple, detail = {}, {}
    if "crisisV2" not in player_data or "seasons" not in player_data["crisisV2"]:
        return {"simple": simple, "detail": detail}
    saved = player_data.extra_save.save_obj.get(CRISIS_BEST_SNAPSHOTS, {})
    for season_id, season in player_data["crisisV2"]["seasons"]:
        catalog = opening_crisis_catalog(season_id)
        if catalog is None or "permanent" not in season:
            continue
        main_map = next(
            map_id for map_id, stage in catalog["mapStageDataMap"]
            if stage["stageType"] == "PERMANENT"
        )
        progress = season["permanent"]
        snapshot = saved.get(season_id, {}).get(main_map, {})
        single, maxima = opening_crisis_scores(progress, snapshot)
        if snapshot.get("scoreCurrent", single) != single:
            # A stale replay cannot supply the squad and runes for a different best.
            snapshot = {}
        if not snapshot and not (any(maxima) or any(single)):
            continue

        base = {
            "scoreCurrent": single,
            "oldCommentIdList": snapshot.get("oldCommentIdList", []),
            "newCommentIdList": snapshot.get("newCommentIdList", []),
            "runeIdList": snapshot.get("runeIdList", []),
            "ts": snapshot.get("ts", 0),
        }
        squad = snapshot.get("squad")
        assist = snapshot.get("assistFriend")
        group = {key: snapshot[key] for key in ("squadCharList", "assistSkinId") if key in snapshot}
        if len(group) < 2:
            group = {**opening_crisis_squad_snapshot(player_data, squad, assist, historical=True), **group}
        simple[season_id] = {**base, **group}
        detail[season_id] = {
            **base,
            "scoreRecord": maxima,
            "squad": squad if squad is not None else {"slots": []},
            "assistFriend": assist,
        }
        if "squadDetail" in snapshot:
            detail[season_id]["squadDetail"] = snapshot["squadDetail"]
        if type(snapshot.get("leftHp")) is int:
            detail[season_id]["leftHp"] = snapshot["leftHp"]
    return {"simple": simple, "detail": detail}


def _snapshot_wire_base(row):
    return {
        "scoreCurrent": row["scoreCurrent"],
        "CommentOld": row["oldCommentIdList"],
        "CommentNew": row["newCommentIdList"],
        "rune": row["runeIdList"],
        "ts": row["ts"],
    }


def _has_saved_char_id(row):
    return isinstance(row, dict) and isinstance(row.get("charId"), str) and bool(row["charId"])


def _snapshot_wire_detail(row):
    squad = row.get("squadDetail", row["squad"])
    assist = row["assistFriend"]
    if not _has_saved_char_id(assist):
        assist = _selected_assist(assist)
    detail = {
        **_snapshot_wire_base(row),
        "scoreRecord": row["scoreRecord"],
        # Old battle-start slots carry instance IDs, not frozen character data.
        "squad": [member for member in squad if _has_saved_char_id(member)] if isinstance(squad, list) else [],
        "assistFriend": assist if _has_saved_char_id(assist) else None,
    }
    if "leftHp" in row:
        detail["leftHp"] = row["leftHp"]
    return detail


def opening_crisis_snapshot_response(player_data):
    snapshot = opening_crisis_snapshots(player_data)
    return {
        "simple": {
            season: {
                **_snapshot_wire_base(row),
                "squad": [
                    {"charId": member["charId"], "tmplId": member["currTmplId"]}
                    for member in row["squadCharList"] or ()
                    if isinstance(member, dict)
                    and isinstance(member.get("charId"), str)
                    and isinstance(member.get("currTmplId"), str)
                ],
                "assistSkinId": row["assistSkinId"],
            }
            for season, row in snapshot["simple"].items()
        },
        "detail": {season: _snapshot_wire_detail(row) for season, row in snapshot["detail"].items()},
    }
