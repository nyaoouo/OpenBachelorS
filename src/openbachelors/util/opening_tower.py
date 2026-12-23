from datetime import UTC, datetime, timedelta

from ..const.filepath import CLIMB_TOWER_TABLE
from .const_json_loader import const_json_loader
from .run_random import bind_mode, uuid4


TOWER_BATTLE = "opening_tower_battle"
TOWER_RUN = "opening_tower_run"
TOWER_SETTLEMENT = "opening_tower_settlement"
TOWER_SEASON_DISPATCH = "opening_tower_season_dispatch"
RESET_OFFSET = 4 * 3600
TOWER_MATERIAL_TIERS = (("low", "lower"), ("high", "higher"))


def opening_tower_term_end(timestamp):
    # Current dispatch announcements refresh the cap on the 16th at 04:00 CN.
    local = datetime.fromtimestamp(timestamp + RESET_OFFSET, UTC)
    start = local.replace(day=16, hour=0, minute=0, second=0, microsecond=0)
    if local < start:
        start = (start.replace(day=1) - timedelta(days=1)).replace(day=16)
    end = (start.replace(day=28) + timedelta(days=4)).replace(day=16)
    return int(end.timestamp()) - RESET_OFFSET


def refresh_opening_tower_period(player_data, timestamp):
    period = player_data["tower"]["season"]["period"]
    term_end = opening_tower_term_end(timestamp)
    expiration = period["termTs"]
    if expiration >= term_end:
        return

    details = const_json_loader[CLIMB_TOWER_TABLE]["detailConst"]
    period["termTs"] = term_end
    balance = period["items"]
    for _, field in TOWER_MATERIAL_TIERS:
        balance[details[field + "ItemId"]] = 0


def tower_game(tower_id="", level_ids=(), *, is_hard=False, start=0, state="NONE"):
    return {
        "status": {
            "state": state,
            "tower": tower_id,
            "coord": 0,
            "tactical": {
                profession: "" for profession in (
                    "PIONEER", "WARRIOR", "TANK", "SNIPER", "CASTER",
                    "SUPPORT", "MEDIC", "SPECIAL",
                )
            },
            "strategy": "OPTIMIZE",
            "start": start,
            "isHard": is_hard,
        },
        "layer": [{"id": stage_id, "try": 0, "pass": False} for stage_id in level_ids],
        "cards": {},
        "godCard": {"id": "", "subGodCardId": ""},
        "halftime": {"count": 0, "candidate": [], "canGiveUp": False},
        "trap": [],
    }


def tower_error(message):
    return {"result": 1, "error": message}


def bind_tower_draws(player_data):
    bind_mode(player_data, "tower", str(player_data["tower"]["current"]["status"]["coord"]))


def opening_tower_run(player_data, season):
    extra = player_data.extra_save.save_obj
    if TOWER_RUN not in extra:
        # A legacy game can resume before a sync. Keep its saved dispatch across the rollover.
        tower = player_data["tower"]
        saved_id = tower["season"]["id"] or season["id"]
        layers = tower["current"]["layer"]
        if layers and all(layer["pass"] for _, layer in layers):
            # A finished legacy game proves a career best, but not which dispatch earned the clear.
            saved_id = None
        extra[TOWER_RUN] = {
            "runId": str(uuid4()),
            "seasonId": saved_id,
            "usedAssist": None,
        }
        attempt = extra.get(TOWER_BATTLE)
        if attempt and attempt["coord"] == tower["current"]["status"]["coord"]:
            attempt.setdefault("runId", extra[TOWER_RUN]["runId"])
    run = extra[TOWER_RUN]
    if not run.get("dispatchId"):
        tower = player_data["tower"]
        saved = extra.get(TOWER_SEASON_DISPATCH, "")
        base, _, replay_start = saved.partition("@")
        start = tower["current"]["status"]["start"]
        # The same named dispatch can recur. A base season alone does not prove a replay.
        if (
            base == run["seasonId"] and replay_start.isdecimal()
            and int(replay_start) <= start <= tower["season"]["finishTs"]
        ):
            run["dispatchId"] = saved
        else:
            run["dispatchId"] = run["seasonId"]
    return run


def opening_tower_run_dispatch(run):
    for key in ("dispatchId", "seasonId"):
        value = run.get(key)
        if isinstance(value, str) and value:
            return value
    return None


def _settled_tower_materials(run, cleared_layers, training):
    if training:
        return {"items": {}, "allLayersRecorded": True}
    items = {}
    payments = run.get("layerMaterials", {})
    for payment in payments.values():
        for item_id, count in payment.items():
            items[item_id] = items.get(item_id, 0) + count
    # Legacy cleared layers already paid, but their exact amounts are unknown.
    all_layers_recorded = all(str(number) in payments for number in range(1, cleared_layers + 1))
    return {"items": items, "allLayersRecorded": all_layers_recorded}


def clear_opening_tower_cards(current):
    cards = current["cards"]
    # An empty dictionary assignment merges without removing old card instances.
    for index, _ in list(cards):
        del cards[index]


def finish_opening_tower_game(player_data, timestamp, season):
    tower = player_data["tower"]
    current = tower["current"]
    status = current["status"]
    extra = player_data.extra_save.save_obj
    if status["state"] == "NONE":
        clear_opening_tower_cards(current)
        finish_ts = extra.get(TOWER_SETTLEMENT, {}).get("finishTs", timestamp)
        return {"finishTs": finish_ts, "ts": finish_ts}

    from .opening_tower_records import opening_tower_cleared_layers

    run = opening_tower_run(player_data, season)
    towers = const_json_loader[CLIMB_TOWER_TABLE]["towers"]
    tower_id = status["tower"]
    stages = ()
    training = False
    if tower_id in towers:
        info = towers[tower_id]
        stages = info["hardLevels" if status["isHard"] else "levels"]
        training = info["towerType"] == "TRAINING"
    cleared_layers = opening_tower_cleared_layers(current["layer"], stages)
    extra[TOWER_SETTLEMENT] = {
        "runId": run["runId"],
        "seasonId": run["seasonId"],
        "dispatchId": opening_tower_run_dispatch(run),
        "usedAssist": run.get("usedAssist"),
        "tower": status["tower"],
        "isHard": status["isHard"],
        "clearedLayers": cleared_layers,
        "completed": bool(stages) and cleared_layers == len(stages),
        "godCardId": current["godCard"]["id"],
        "subGodCardId": current["godCard"]["subGodCardId"],
        "finishTs": timestamp,
        # Keep payment details local until the native settlement fields are verified.
        "materialRewards": _settled_tower_materials(run, cleared_layers, training),
    }
    extra.pop(TOWER_BATTLE, None)
    del extra[TOWER_RUN]
    clear_opening_tower_cards(current)
    tower["current"] = tower_game()
    return {"finishTs": timestamp, "ts": timestamp}


def apply_opening_tower_loadout(card, slot):
    if not any(key in slot for key in ("skillIndex", "currentEquip", "currentTmpl", "tmpl")):
        return None
    from .opening_equipment import active_equipment_node, select_opening_equipment

    template_id = slot.get("currentTmpl")
    if template_id is not None and not isinstance(template_id, str):
        return "Tower operator form is unavailable"
    node, form = active_equipment_node(card, template_id)
    if node is None:
        return "Tower operator form is unavailable"
    if card.get("tmpl"):
        card["currentTmpl"] = form

    form_slots = slot.get("tmpl") or {}
    if not isinstance(form_slots, dict) or not isinstance(form_slots.get(form) or {}, dict):
        return "Tower operator form is unavailable"
    selection = slot | (form_slots.get(form) or {})
    if "skillIndex" in selection:
        index = selection["skillIndex"]
        skills = node["skills"]
        if type(index) is not int or (
            index != -1 and (not 0 <= index < len(skills) or not skills[index]["unlock"])
        ):
            return "Tower skill is unavailable"
        node["defaultSkillIndex"] = index
    if "currentEquip" in selection:
        equip_id = selection["currentEquip"]
        if equip_id is not None and not isinstance(equip_id, str):
            return "Tower module is unavailable"
        if equip_id and not select_opening_equipment(card, equip_id):
            return "Tower module is unavailable"
        node["currentEquip"] = equip_id
    return None


def _apply_opening_tower_layer_loadouts(cards, slots):
    if not isinstance(slots, list):
        return "Tower squad is unavailable"

    seen = set()
    updates = {}
    for slot in slots:
        inst_id = slot.get("charInstId") if isinstance(slot, dict) else None
        if type(inst_id) is not int or str(inst_id) not in cards or inst_id in seen:
            return "Tower operator is unavailable"
        seen.add(inst_id)
        key = str(inst_id)
        original = cards[key]
        card = original.copy()
        if error := apply_opening_tower_loadout(card, slot):
            return error
        if card != original.copy():
            updates[key] = card

    for key, card in updates.items():
        cards[key] = card
    return None


def _playable_tower_layer(status, layers):
    towers = const_json_loader[CLIMB_TOWER_TABLE]["towers"]
    coord = status["coord"]
    if status["state"] != "STANDBY" or status["tower"] not in towers or not 0 <= coord < len(layers):
        return False
    stages = towers[status["tower"]]["hardLevels" if status["isHard"] else "levels"]
    return bool(stages) and len(stages) == len(layers) and all(
        layer["id"] == stages[index] and bool(layer["pass"]) == (index < coord)
        for index, layer in enumerate(layers)
    )


def start_opening_tower_layer(player_data, stage_id, season, *, squad=None):
    current = player_data["tower"]["current"]
    status = current["status"]
    layers = current["layer"].copy()
    coord = status["coord"]
    if not _playable_tower_layer(status, layers):
        return tower_error("Tower layer is unavailable")
    if stage_id is not None and layers[coord]["id"] != stage_id:
        return tower_error("Tower stage does not match the current layer")
    extra = player_data.extra_save.save_obj
    prior = extra.get(TOWER_BATTLE)
    run_id = extra.get(TOWER_RUN, {}).get("runId")
    if prior and prior["coord"] == coord and prior.get("runId") == run_id:
        return {"battleId": prior["battleId"]}

    if squad is not None:
        if not isinstance(squad, dict):
            return tower_error("Tower squad is unavailable")
        slots = squad.get("slots")
        if slots is not None and (error := _apply_opening_tower_layer_loadouts(current["cards"], slots)):
            return tower_error(error)

    bind_tower_draws(player_data)
    battle_id = str(uuid4())
    run = opening_tower_run(player_data, season)
    run.pop("initialSquad", None)
    extra[TOWER_BATTLE] = {"battleId": battle_id, "coord": coord, "runId": run["runId"]}
    layers[coord]["try"] += 1
    current["layer"] = layers
    return {"battleId": battle_id}


def accept_opening_tower_layer(player_data, summary):
    extra = player_data.extra_save.save_obj
    attempt = extra.get(TOWER_BATTLE)
    current = player_data["tower"]["current"]
    coord = current["status"]["coord"]
    run_id = extra.get(TOWER_RUN, {}).get("runId")
    if (
        not attempt or not isinstance(summary, dict)
        or attempt.get("runId") != run_id
        or attempt["coord"] != coord
        or summary.get("battleId") != attempt["battleId"]
        or type(summary.get("completeState")) is not int or summary["completeState"] not in (1, 2, 3)
        or not _playable_tower_layer(current["status"], current["layer"].copy())
    ):
        return None
    layer = current["layer"][coord]
    stage_id = layer["id"]
    if summary.get("stageId", stage_id) != stage_id:
        return None
    del extra[TOWER_BATTLE]
    if run_id and summary["completeState"] == 3:
        if "try" in layer and layer["try"] == 1:
            extra[TOWER_RUN].setdefault("perfectLayers", []).append(coord)
    return summary["completeState"] >= 2


def opening_tower_material_budget(player_data, layer_numbers, timestamp, *, is_hard):
    data = const_json_loader[CLIMB_TOWER_TABLE]
    detail = data["detailConst"]
    rewards = data["rewardInfoListHardMode" if is_hard else "rewardInfoList"]
    layers = set(layer_numbers)
    rows = [row for _, row in rewards if row["stageSort"] in layers]
    period = player_data["tower"]["season"]["period"]
    balance = period["items"] if period["termTs"] >= opening_tower_term_end(timestamp) else {}
    amounts = {}
    for _, field in TOWER_MATERIAL_TIERS:
        item_id = detail[field + "ItemId"]
        before = balance[item_id] if item_id in balance else 0
        earned = sum(row[field + "ItemCount"] for row in rows)
        amounts[item_id] = min(earned, max(0, detail[field + "ItemLimit"] - before))
    return amounts


def grant_opening_tower_materials(player_data, amounts, timestamp):
    refresh_opening_tower_period(player_data, timestamp)
    detail = const_json_loader[CLIMB_TOWER_TABLE]["detailConst"]
    balance = player_data["tower"]["season"]["period"]["items"]
    inventory = player_data["inventory"]
    changes = {}
    for key, field in TOWER_MATERIAL_TIERS:
        item_id = detail[field + "ItemId"]
        before = balance[item_id] if item_id in balance else 0
        count = amounts[item_id]
        if count:
            inventory[item_id] = (inventory[item_id] if item_id in inventory else 0) + count
            balance[item_id] = before + count
        changes[key] = {"from": before, "to": before + count}
    return changes


def award_opening_tower_tokens(player_data, coord, timestamp):
    hard = player_data["tower"]["current"]["status"]["isHard"]
    layers = () if coord is None else (coord + 1,)
    amounts = opening_tower_material_budget(player_data, layers, timestamp, is_hard=hard)
    changes = grant_opening_tower_materials(player_data, amounts, timestamp)
    if coord is not None:
        run = player_data.extra_save.save_obj[TOWER_RUN]
        run.setdefault("layerMaterials", {})[str(coord + 1)] = {
            item_id: count for item_id, count in amounts.items() if count
        }
    return changes
