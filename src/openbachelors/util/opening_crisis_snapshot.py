from .opening_crisis import CRISIS_BEST_SNAPSHOTS, opening_crisis_catalog, opening_crisis_scores
from .opening_crisis_comments import opening_crisis_comment_ids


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
        _selected_assist(attempt.get("assistFriend")), summary or {},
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


def opening_crisis_squad_snapshot(player_data, squad, assist):
    roster = player_data["troop"]["chars"]
    squad = squad if isinstance(squad, dict) else {}
    members = []
    for slot in squad.get("slots") or ():
        if not isinstance(slot, dict):
            continue
        inst_id = str(slot.get("charInstId", ""))
        if inst_id not in roster:
            continue
        char = roster[inst_id]
        tmpl_id = slot.get("currentTmpl") or slot.get("tmplId")
        if not tmpl_id and "currentTmpl" in char:
            tmpl_id = char["currentTmpl"]
        members.append({"charId": char["charId"], "currTmplId": tmpl_id or char["charId"]})
    # Older snapshots used the first skin for display. It is not evidence of squad membership.
    assist_char = _selected_assist(assist, default_index=0)
    return {
        "squadCharList": members,
        "assistSkinId": (assist_char.get("skinId") or "") if isinstance(assist_char, dict) else "",
    }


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
            group = {**opening_crisis_squad_snapshot(player_data, squad, assist), **group}
        simple[season_id] = {**base, **group}
        detail[season_id] = {
            **base,
            "scoreRecord": maxima,
            "squad": squad if squad is not None else {"slots": []},
            "assistFriend": assist,
        }
        if type(snapshot.get("leftHp")) is int:
            detail[season_id]["leftHp"] = snapshot["leftHp"]
    return {"simple": simple, "detail": detail}
