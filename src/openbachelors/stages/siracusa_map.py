"""siracusaMap (act21side 叙拉古人): the permanent map of the story."""
import copy
import re
from collections.abc import Iterable
from functools import cache

from fastapi import APIRouter, Depends, HTTPException, Request

from ..const.filepath import ACTIVITY_TABLE, RETRO_TABLE, STAGE_TABLE
from ..content.base import Content
from ..graduation import keep_unique
from ..limit_reset import LimitReset, set_back
from ..push_message import message, push
from ..content.requests import json_payload, refused, checked_payload, require_opening_mode
from ..features import notify_retro_progress
from ..util.player_data import player_data_decorator
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..char_build.equipment import battle_stats
from ..mission.missions import mission_day
from ..quest.stage import COMPLETE, PASSED, _new_opening_stage_record, has_cleared_opening_stage
from ..resource.stock_base import log_off, log_unsupported


GROUP_ID = "permanent_sidestory_17_Il_Siracusano"
CONTENT_KEY = "opening_content"
FEATURE_KEY = "siracusa_map"
CARD_NEW, CARD_DOING, CARD_COMPLETED = 1, 2, 3
RING_DOING, RING_TAKE_REWARD, RING_COMPLETED = 1, 2, 3
TASK_DOING, TASK_COMPLETED = 1, 2
ITEM_UNUSED = 1
OPERA_RELEASED = 1
CARD_STATE_PUSH = "siracusaMapCardState"
AREA_UNLOCK_PUSH = "siracusaMapAreaUnlock"
BATTLE_TASK_PUSH = "siracusaMapBattleTask"
# 〔本地近似〕 likes start at 10 and refill +operaDailyNum a day, capped at 10 (别传 has no official rule).
LIKE_CAP = 10
# 〔本地近似〕 the four 「在X的个人行动中解锁」 cards, gained at the first task their source's script features.
TASK_CARD_GAINS = {
    "task_Texas_5_1": "char_card_Sora",
    "task_Lappland_1_1": "char_card_Danbrown",
    "task_Agenir_1_1": "char_card_Ben",
    "task_Leontuzzo_3_1": "char_card_Demetri",
}
_GAIN_TEXT = re.compile(r"^通关(\S+)后解锁$")
_OPTION_TASK = re.compile(r"^option_(\w+?)_(\d+)_(\d+)_")
_SCRIPT_TASK = re.compile(r"/text_([A-Za-z]+)_(\d+)_(\d+)_")
COUNTER_NAMES = ("HP_ZERO", "FALLDOWN", "REACH_EXIT", "ENCOUNTER", "DEADLIKE_REACH_EXIT")
KILLED_COUNTERS = ("HP_ZERO", "FALLDOWN")
EXIT_COUNTERS = ("REACH_EXIT", "DEADLIKE_REACH_EXIT")
FINISHED_COUNTERS = ("HP_ZERO", "FALLDOWN", "REACH_EXIT", "DEADLIKE_REACH_EXIT")
# Guard battle rules by task: (least completeState, (counter kind, enemy id, count)).
# Source: 13-1 re/siracusa.md § F, protocol steps 1-2; "kill" = at least N finished by HP_ZERO or FALLDOWN,
# "summon_at_most" = at most N rows of the summoned 家族灭迹人 (each 【清算时刻】 spawns exactly one),
# "protect" = at least N 叙拉古平民 reach the exit (sample NS-1).
GUARD_RULES = {
    "task_Texas_3_3": (PASSED, ("kill", "enemy_1055_ganman", 5)),
    "task_Texas_4_1": (PASSED, ("kill", "enemy_1281_sgcar", 2)),
    "task_Texas_5_3": (PASSED, ("kill", "enemy_1278_sgbow", 5)),
    "task_Lappland_1_2": (COMPLETE, ("kill", "enemy_1283_sgkill", 1)),
    "task_Lappland_2_1": (PASSED, ("summon_at_most", "enemy_1283_sgkill", 1)),
    "task_Lappland_2_2": (COMPLETE, ("kill", "enemy_1285_sgwlf", 1)),
    "task_Lappland_4_2": (COMPLETE, ("kill", "enemy_1285_sgwlf", 1)),
    "task_Giovanna_2_2": (PASSED, ("summon_at_most", "enemy_1283_sgkill", 1)),
    "task_Danbrown_1_2": (PASSED, ("summon_at_most", "enemy_1283_sgkill", 1)),
    "task_Danbrown_5_2": (PASSED, ("kill", "enemy_1285_sgwlf", 1)),
    "task_Demetri_3_2": (COMPLETE, ("kill", "enemy_1280_sgmag", 2)),
    "task_Texas_1_2": (COMPLETE, ("protect", "enemy_3004_speople", 1)),
    "task_Texas_7_2": (PASSED, ("protect", "enemy_3004_speople", 5)),
    "task_Lavinia_1_2": (COMPLETE, ("protect", "enemy_3004_speople", 3)),
}


@cache
def siracusa_map_tables():
    data = const_json_loader[ACTIVITY_TABLE]["siracusaData"].copy()
    points = data["pointDataMap"]
    tasks_by_lower = {task_id.lower(): task_id for task_id in data["taskInfoMap"]}
    rings = {
        ring_id: {
            "card": ring["charCardId"], "logic": ring["logicType"], "tasks": ring["taskIdList"], "item": ring["item"],
        }
        for ring_id, ring in data["taskRingMap"].items()
    }
    battles = data["battleTaskMap"]
    tasks = {
        task_id: {
            "ring": task["taskRingId"],
            "card": data["taskRingMap"][task["taskRingId"]]["charCardId"],
            "type": task["taskType"],
            "area": points[task["placeId"]]["areaId"],
            "stage": battles[task_id]["stageId"] if task_id in battles else None,
        }
        for task_id, task in data["taskInfoMap"].items()
    }
    options = {}
    for option_id, option in data["optionInfoMap"].items():
        match = _OPTION_TASK.match(option_id)
        options[option_id] = {
            "task": f"task_{match[1]}_{match[2]}_{match[3]}" if match else None,
            "leave": option["isLeaveOption"],
            "like": option["needCommentLike"],
        }
    item_cards = {}
    for item_id, item in data["itemCardInfoMap"].items():
        match = _SCRIPT_TASK.search(item["optionScript"])
        item_cards[item_id] = tasks_by_lower.get(f"task_{match[1]}_{match[2]}_{match[3]}".lower()) if match else None
    gains = {}
    for card_id, card in data["charCardMap"].items():
        match = _GAIN_TEXT.match(card["gainDesc"])
        found = [
            stage_id for stage_id, stage in const_json_loader[STAGE_TABLE]["stages"]
            if match and stage_id.startswith("act21side_") and stage["code"] == match[1]
        ]
        if len(found) == 1:
            gains[card_id] = found[0]
        elif card_id not in TASK_CARD_GAINS.values():
            log_unsupported(f"siracusa_map:gain/{card_id}", f"角色卡的获得条件不是关卡通关，本地不会发放：{card['gainDesc']}")
    areas = {area_id: (area["unlockType"], area["unlockStage"]) for area_id, area in data["areaDataMap"].items()}
    return {
        "cards": {card_id: card["taskRingList"] for card_id, card in data["charCardMap"].items()},
        "rings": rings,
        "tasks": tasks,
        "stage_task": {task["stage"]: task_id for task_id, task in tasks.items() if task["stage"]},
        "options": options,
        "item_cards": item_cards,
        "gains": gains,
        "watched": {*gains.values(), *(stage for kind, stage in areas.values() if kind == "STAGE_UNLOCK" and stage)},
        "areas": areas,
        "comments": {
            comment_id: (comment["referenceOperaId"], comment["commentCharId"])
            for comment_id, comment in data["operaCommentInfoMap"].items()
        },
        "opera_ids": [opera_id for opera_id, _ in data["operaInfoMap"].items()],
        "daily_likes": data["constData"]["operaDailyNum"],
    }


def _store(player_data):
    return player_data.extra_save.save_obj.setdefault(CONTENT_KEY, {}).setdefault(FEATURE_KEY, {})


def _is_int(value) -> bool:
    return type(value) is int


def _fresh_state():
    tables = siracusa_map_tables()
    return {
        "select": None,
        "card": {},
        "opera": {
            "total": LIKE_CAP,
            "show": None,
            "release": {opera_id: OPERA_RELEASED for opera_id in tables["opera_ids"]},
            "like": {},
        },
        "area": {
            area_id: 1 for area_id, (kind, stage) in tables["areas"].items() if kind == "STAGE_UNLOCK" and stage is None
        },
    }


def _doing_task(task):
    if task["type"] == "BATTLE":
        return {"state": TASK_DOING, "progress": {"value": 0, "target": 1}}
    return {"state": TASK_DOING, "option": []}


class _Map:
    """The profile's map as a plain view plus the writes that keep the overlay in step with it."""

    def __init__(self, player_data):
        self.player_data = player_data
        self.overlay = player_data["siracusaMap"]
        self.view = self.overlay.copy()
        self.pushes = []
        self.changed = False

    def valid(self):
        view = self.view
        return isinstance(view, dict) and all(isinstance(view.get(key), dict) for key in ("card", "opera", "area"))

    def put(self, path, value):
        view, overlay = self.view, self.overlay
        for key in path[:-1]:
            view, overlay = view[key], overlay[key]
        view[path[-1]] = copy.deepcopy(value)
        overlay[path[-1]] = value
        self.changed = True

    def task_record(self, task_id):
        info = siracusa_map_tables()["tasks"][task_id]
        node = self.view["card"]
        for key in (info["card"], "taskRing", info["ring"], "task", task_id):
            node = node.get(key) if isinstance(node, dict) else None
        return node if isinstance(node, dict) else None

    def task_path(self, task_id):
        info = siracusa_map_tables()["tasks"][task_id]
        return ("card", info["card"], "taskRing", info["ring"])

    def cleared(self, stage_id):
        return has_cleared_opening_stage(self.player_data, stage_id, PASSED)

    def open_area(self, area_id):
        if area_id not in self.view["area"]:
            self.put(("area", area_id), 1)
            self.pushes.append(message(AREA_UNLOCK_PUSH, {"areaId": area_id}))

    def ensure_stage_record(self, stage_id):
        stages = self.player_data["dungeon"]["stages"]
        if stage_id not in stages:
            stages[stage_id] = _new_opening_stage_record(stage_id)
            self.changed = True

    def on_task_doing(self, task_id):
        info = siracusa_map_tables()["tasks"][task_id]
        # 〔本地近似〕 a TASK_UNLOCK area opens when a task located in it first turns DOING.
        if siracusa_map_tables()["areas"][info["area"]][0] == "TASK_UNLOCK":
            self.open_area(info["area"])
        if info["stage"]:
            self.ensure_stage_record(info["stage"])

    def open_task(self, task_id):
        self.put((*self.task_path(task_id), "task", task_id), _doing_task(siracusa_map_tables()["tasks"][task_id]))
        self.on_task_doing(task_id)

    def open_ring(self, card_id, ring_id):
        ring = siracusa_map_tables()["rings"][ring_id]
        first = ring["tasks"][:1] if ring["logic"] == "LINEAR" else ring["tasks"]
        tasks = {task_id: _doing_task(siracusa_map_tables()["tasks"][task_id]) for task_id in first}
        self.put(("card", card_id, "taskRing", ring_id), {"task": tasks, "state": RING_DOING})
        for task_id in first:
            self.on_task_doing(task_id)

    def gain_card(self, card_id):
        if card_id in self.view["card"]:
            return
        self.put(("card", card_id), {"item": {}, "taskRing": {}, "state": CARD_NEW})
        self.open_ring(card_id, siracusa_map_tables()["cards"][card_id][0])
        self.pushes.append(message(CARD_STATE_PUSH, {"cardId": card_id, "state": CARD_NEW}))

    def derive(self):
        tables = siracusa_map_tables()
        for card_id, stage_id in tables["gains"].items():
            if card_id not in self.view["card"] and self.cleared(stage_id):
                self.gain_card(card_id)
        for area_id, (kind, stage_id) in tables["areas"].items():
            if kind == "STAGE_UNLOCK" and (stage_id is None or self.cleared(stage_id)):
                self.open_area(area_id)

    def complete_task(self, task_id):
        info = siracusa_map_tables()["tasks"][task_id]
        ring = siracusa_map_tables()["rings"][info["ring"]]
        path = self.task_path(task_id)
        self._finish_task(task_id)
        if task_id in TASK_CARD_GAINS:
            self.gain_card(TASK_CARD_GAINS[task_id])
        tasks = self.view["card"][info["card"]]["taskRing"][info["ring"]]["task"]
        ids = ring["tasks"]
        if ring["logic"] == "LINEAR":
            index = ids.index(task_id)
            if index + 1 < len(ids):
                if ids[index + 1] not in tasks:
                    self.open_task(ids[index + 1])
                return
        elif ring["logic"] == "AND":
            if not all(self._state(tasks, other) == TASK_COMPLETED for other in ids):
                return
        else:
            # 〔本地近似〕 the unchosen tasks of an OR ring become COMPLETED, as the template holds them.
            for other in ids:
                if other != task_id and self._state(tasks, other) not in (None, TASK_COMPLETED):
                    self._finish_task(other)
        self.put((*path, "state"), RING_TAKE_REWARD)

    @staticmethod
    def _state(tasks, task_id):
        return tasks[task_id].get("state") if isinstance(tasks.get(task_id), dict) else None

    def _finish_task(self, task_id):
        record = self.task_record(task_id)
        path = (*self.task_path(task_id), "task", task_id)
        self.put((*path, "state"), TASK_COMPLETED)
        if siracusa_map_tables()["tasks"][task_id]["type"] == "BATTLE":
            progress = record.get("progress")
            if isinstance(progress, dict) and _is_int(progress.get("target")):
                self.put((*path, "progress", "value"), progress["target"])
            else:
                self.put((*path, "progress"), {"value": 1, "target": 1})

    def flush(self, response):
        from ..activities.act21side import map_medals

        push(response, *self.pushes)
        if self.changed:
            map_medals(self.player_data, int(faketime()))


def _open_map(player_data):
    if "siracusaMap" not in player_data:
        return None
    siracusa = _Map(player_data)
    return siracusa if siracusa.valid() else None


def _graduated(player_data) -> bool:
    ids = [stage_id for stage_id, stage in const_json_loader[RETRO_TABLE]["stageList"] if stage["code"] == "IS-QT"]
    stages = player_data["dungeon"]["stages"]
    for stage_id in ids:
        record = stages[stage_id].copy() if stage_id in stages else None
        if not isinstance(record, dict) or record.get("state") != COMPLETE:
            return False
    return bool(ids)


def _template_complete(state) -> bool:
    cards = state["card"]
    return bool(cards) and all(
        isinstance(card, dict)
        and card.get("state") == CARD_COMPLETED
        and isinstance(card.get("taskRing"), dict)
        and all(isinstance(ring, dict) and ring.get("state") == RING_COMPLETED for ring in card["taskRing"].values())
        for card in cards.values()
    )


def repair_siracusa_map_template_state(player_data, timestamp) -> bool:
    store = _store(player_data)
    if "template_checked" in store:
        return False
    siracusa = _open_map(player_data)
    if siracusa is not None and not _graduated(player_data) and _template_complete(siracusa.view):
        del player_data["siracusaMap"]
        player_data["siracusaMap"] = _fresh_state()
        _open_map(player_data).derive()
    store["template_checked"] = timestamp
    return True


def _refill_likes(siracusa, store, timestamp) -> bool:
    day = mission_day(timestamp)
    last = store.get("like_day")
    if last == day:
        return False
    opera = siracusa.view["opera"]
    if _is_int(last) and day > last and _is_int(opera.get("total")) and opera["total"] < LIKE_CAP:
        gain = siracusa_map_tables()["daily_likes"] * (day - last)
        siracusa.put(("opera", "total"), min(LIKE_CAP, opera["total"] + gain))
    store["like_day"] = day
    return True


def _reset_likes(player_data, timestamp) -> None:
    # The next sync refills the likes of one day.
    store = player_data.extra_save.save_obj.get(CONTENT_KEY, {}).get(FEATURE_KEY, {})
    set_back(store, "like_day", mission_day(timestamp))


def sync_siracusa_map(player_data, timestamp: int) -> bool:
    if "siracusaMap" not in player_data:
        log_off("siracusa_map:profile", "siracusaMap is missing")
        return False
    changed = repair_siracusa_map_template_state(player_data, timestamp)
    siracusa = _open_map(player_data)
    if siracusa is None:
        log_off("siracusa_map:profile", "siracusaMap is malformed")
        return changed
    changed = _refill_likes(siracusa, _store(player_data), timestamp) or changed
    siracusa.derive()
    for task_id, info in siracusa_map_tables()["tasks"].items():
        record = siracusa.task_record(task_id) if info["stage"] else None
        if record is not None and record.get("state") == TASK_DOING:
            siracusa.ensure_stage_record(info["stage"])
    return siracusa.changed or changed


def fresh_siracusa_map_template(template: dict, timestamp: int) -> None:
    if "siracusaMap" not in template:
        log_off("siracusa_map:template", "siracusaMap is absent from the template")
        return
    template["siracusaMap"] = _fresh_state()


def _counter_name(counter):
    if isinstance(counter, str):
        return counter
    return COUNTER_NAMES[counter] if _is_int(counter) and 0 <= counter < len(COUNTER_NAMES) else None


def _enemy_counts(summary):
    """{(enemy id, counter name): total}; None when the finish carries no well-formed enemy row."""
    rows = battle_stats(summary).get("enemyStats")
    if not isinstance(rows, list):
        return None
    counts = {}
    well_formed = False
    for row in rows:
        key = row.get("Key") if isinstance(row, dict) else None
        if not isinstance(key, dict) or not isinstance(key.get("enemyId"), str):
            continue
        well_formed = True
        name, value = _counter_name(key.get("counterType")), row.get("Value")
        if name is not None and _is_int(value) and value > 0:
            counts[(key["enemyId"], name)] = counts.get((key["enemyId"], name), 0) + value
    return counts if well_formed else None


def _guard_met(task_id, complete_state, summary) -> bool:
    least, rule = GUARD_RULES[task_id]
    if complete_state < least:
        return False
    counts = _enemy_counts(summary)
    if counts is None:
        return False
    kind, enemy_id, count = rule
    if kind == "kill":
        return sum(counts.get((enemy_id, name), 0) for name in KILLED_COUNTERS) >= count
    if kind == "protect":
        return sum(counts.get((enemy_id, name), 0) for name in EXIT_COUNTERS) >= count
    return sum(counts.get((enemy_id, name), 0) for name in FINISHED_COUNTERS) <= count


def record_siracusa_map_battle(player_data, attempt: dict, summary: dict, response: dict, timestamp: int) -> None:
    stage_id = attempt["stageId"]
    tables = siracusa_map_tables()
    task_id = tables["stage_task"].get(stage_id)
    if attempt["practice"] or (task_id is None and stage_id not in tables["watched"]):
        return
    siracusa = _open_map(player_data)
    if siracusa is None:
        return
    if task_id is not None:
        record = siracusa.task_record(task_id)
        if (
            record is not None and record.get("state") == TASK_DOING
            and _guard_met(task_id, attempt["completeState"], summary)
        ):
            siracusa.complete_task(task_id)
            siracusa.pushes.insert(0, message(BATTLE_TASK_PUSH, {"taskId": task_id}))
    elif attempt["completeState"] >= PASSED:
        siracusa.derive()
    siracusa.flush(response)


def record_siracusa_map_story(player_data, stage_id: str, response: dict, timestamp: int) -> None:
    siracusa = _open_map(player_data) if stage_id in siracusa_map_tables()["watched"] else None
    if siracusa is not None:
        siracusa.derive()
        siracusa.flush(response)


def siracusa_map_stage_allowed(player_data, stage_id: str) -> bool | None:
    task_id = siracusa_map_tables()["stage_task"].get(stage_id)
    if task_id is None:
        return None
    siracusa = _open_map(player_data)
    record = siracusa.task_record(task_id) if siracusa is not None else None
    return record is not None and record.get("state") == TASK_DOING


def siracusa_map_furniture_rewards(timestamp: int) -> Iterable[dict]:
    for ring in siracusa_map_tables()["rings"].values():
        if ring["item"]["type"] == "FURN":
            yield {"type": "FURN", "id": ring["item"]["id"], "count": ring["item"]["count"]}


def _require_map(player_data):
    siracusa = _open_map(player_data)
    if siracusa is None:
        raise ValueError("The map is unavailable")
    return siracusa


def _require_doing_avg(siracusa, task_id, replay=False):
    info = siracusa_map_tables()["tasks"].get(task_id) if isinstance(task_id, str) else None
    record = siracusa.task_record(task_id) if info is not None else None
    states = (TASK_DOING, TASK_COMPLETED) if replay else (TASK_DOING,)
    if info is None or info["type"] != "AVG" or record is None or record.get("state") not in states:
        raise ValueError("Task is not in progress")
    return info, record


def _response(siracusa, **fields):
    response = dict(fields)
    siracusa.flush(response)
    return response


def avg_item_card_gain(player_data, task_id, item_card_id) -> dict:
    siracusa = _require_map(player_data)
    info, record = _require_doing_avg(siracusa, task_id, replay=True)
    if not isinstance(item_card_id, str) or siracusa_map_tables()["item_cards"].get(item_card_id) != task_id:
        raise ValueError("Invalid item card")
    items = siracusa.view["card"][info["card"]].get("item")
    if record.get("state") == TASK_COMPLETED:
        return _response(siracusa)
    if not isinstance(items, dict) or item_card_id in items:
        raise ValueError("Invalid item card")
    siracusa.put(("card", info["card"], "item", item_card_id), ITEM_UNUSED)
    return _response(siracusa)


def avg_option_select(player_data, task_id, option_id) -> dict:
    siracusa = _require_map(player_data)
    info, record = _require_doing_avg(siracusa, task_id, replay=True)
    option = siracusa_map_tables()["options"].get(option_id) if isinstance(option_id, str) else None
    if option is None or option["task"] != task_id or option["leave"]:
        raise ValueError("Invalid option")
    chosen = record.get("option")
    if record.get("state") == TASK_COMPLETED:
        return _response(siracusa)
    if (
        not isinstance(chosen, list) or option_id in chosen
        or (option["like"] and info["card"] not in siracusa.view["opera"].get("like", {}))
    ):
        raise ValueError("Invalid option")
    siracusa.put((*siracusa.task_path(task_id), "task", task_id, "option"), [*chosen, option_id])
    return _response(siracusa)


def avg_task_finish(player_data, task_id) -> dict:
    siracusa = _require_map(player_data)
    _require_doing_avg(siracusa, task_id)
    siracusa.complete_task(task_id)
    return _response(siracusa)


def opera_comment_like(player_data, opera_id, comment_id) -> dict:
    siracusa = _require_map(player_data)
    opera = siracusa.view["opera"]
    comment = siracusa_map_tables()["comments"].get(comment_id) if isinstance(comment_id, str) else None
    likes, total = opera.get("like"), opera.get("total")
    if (
        comment is None or comment[0] != opera_id or not isinstance(likes, dict) or not _is_int(total)
        or not _is_int(opera.get("release", {}).get(opera_id)) or opera["release"][opera_id] < OPERA_RELEASED
        or comment[1] in likes or total - len(likes) <= 0
    ):
        raise ValueError("Invalid comment like")
    siracusa.put(("opera", "like", comment[1]), opera_id)
    return _response(siracusa)


def claim_task_ring(player_data, ring_id) -> dict:
    from ..retro.rewards import grant_retro_reward

    siracusa = _require_map(player_data)
    ring = siracusa_map_tables()["rings"].get(ring_id) if isinstance(ring_id, str) else None
    card = siracusa.view["card"].get(ring["card"]) if ring is not None else None
    held = card.get("taskRing", {}).get(ring_id) if isinstance(card, dict) else None
    if not isinstance(held, dict) or held.get("state") != RING_TAKE_REWARD:
        raise ValueError("Task ring has no reward to take")
    card_id = ring["card"]
    siracusa.put(("card", card_id, "taskRing", ring_id, "state"), RING_COMPLETED)
    items = []
    grant_retro_reward(player_data, ring["item"], items, int(faketime()))
    rings = siracusa_map_tables()["cards"][card_id]
    index = rings.index(ring_id)
    # 〔本地近似〕 the next ring opens when the previous ring's reward is claimed.
    if index + 1 < len(rings):
        if rings[index + 1] not in card["taskRing"]:
            siracusa.open_ring(card_id, rings[index + 1])
    else:
        siracusa.put(("card", card_id, "state"), CARD_COMPLETED)
        siracusa.pushes.append(message(CARD_STATE_PUSH, {"cardId": card_id, "state": CARD_COMPLETED}))
    return _response(siracusa, items=items)


def select_siracusa_card(player_data, card_id) -> None:
    siracusa = _require_map(player_data)
    if card_id is not None:
        card = siracusa.view["card"].get(card_id) if isinstance(card_id, str) else None
        if not isinstance(card, dict) or not _is_int(card.get("state")) or card["state"] < CARD_NEW:
            raise ValueError("Invalid cardId")
        # NEW becomes DOING on the first select: nothing else clears the NEW mark (inferred).
        if card["state"] == CARD_NEW:
            siracusa.put(("card", card_id, "state"), CARD_DOING)
    siracusa.put(("select",), card_id)


def _finished_task(task, held):
    record = {**(held or _doing_task(task)), "state": TASK_COMPLETED}
    if task["type"] == "BATTLE":
        target = record["progress"]["target"]
        record["progress"] = {"value": target, "target": target}
    return record


def graduate_siracusa_map(player_data, retro_id: str, timestamp: int) -> None:
    """Finishes every card and ring; a ring whose reward can be taken stays claimable."""
    if retro_id != GROUP_ID:
        return
    siracusa = _open_map(player_data)
    if siracusa is None:
        return
    tables = siracusa_map_tables()
    for card_id, ring_ids in tables["cards"].items():
        if card_id not in siracusa.view["card"]:
            siracusa.put(("card", card_id), {"item": {}, "taskRing": {}, "state": CARD_NEW})
        for ring_id in ring_ids:
            held = siracusa.view["card"][card_id]["taskRing"].get(ring_id)
            if held and held["state"] in (RING_TAKE_REWARD, RING_COMPLETED):
                continue
            ring = tables["rings"][ring_id]
            done = held["task"] if held else {}
            tasks = {task_id: _finished_task(tables["tasks"][task_id], done.get(task_id)) for task_id in ring["tasks"]}
            siracusa.put(("card", card_id, "taskRing", ring_id), {"task": tasks, "state": RING_COMPLETED})
            keep_unique(player_data, [ring["item"]], timestamp)
        card = siracusa.view["card"][card_id]
        finished = all(ring["state"] == RING_COMPLETED for ring in card["taskRing"].values())
        state = CARD_COMPLETED if finished else CARD_DOING
        if card["state"] < state:
            siracusa.put(("card", card_id, "state"), state)
    for item_id, task_id in tables["item_cards"].items():
        card_id = tables["tasks"][task_id]["card"] if task_id else None
        if card_id and item_id not in siracusa.view["card"][card_id]["item"]:
            siracusa.put(("card", card_id, "item", item_id), ITEM_UNUSED)
    for area_id in tables["areas"]:
        siracusa.open_area(area_id)
    # The map is the player's own from here on: no login resets it.
    _store(player_data)["template_checked"] = timestamp


router = APIRouter()
opening_router = APIRouter(dependencies=[Depends(require_opening_mode)])


@router.post("/siracusaMap/cardSelect")
@player_data_decorator
async def siracusaMap_cardSelect(player_data, request: Request):
    payload = await checked_payload(request, "groupId", nullable=("cardId",))
    try:
        select_siracusa_card(player_data, payload["cardId"])
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    return {}


@opening_router.post("/siracusaMap/avgItemCardGain")
@player_data_decorator
async def siracusaMap_avgItemCardGain(player_data, request: Request):
    payload = await json_payload(request)
    try:
        return avg_item_card_gain(player_data, payload.get("taskId"), payload.get("itemCardId"))
    except ValueError as error:
        raise refused(error)


@opening_router.post("/siracusaMap/avgOptionSelect")
@player_data_decorator
async def siracusaMap_avgOptionSelect(player_data, request: Request):
    payload = await json_payload(request)
    try:
        return avg_option_select(player_data, payload.get("taskId"), payload.get("optionId"))
    except ValueError as error:
        raise refused(error)


@opening_router.post("/siracusaMap/avgTaskFinish")
@player_data_decorator
async def siracusaMap_avgTaskFinish(player_data, request: Request):
    payload = await json_payload(request)
    try:
        response = avg_task_finish(player_data, payload.get("taskId"))
    except ValueError as error:
        raise refused(error)
    notify_retro_progress(player_data, GROUP_ID, int(faketime()))
    return response


@opening_router.post("/siracusaMap/operaCommentLike")
@player_data_decorator
async def siracusaMap_operaCommentLike(player_data, request: Request):
    payload = await json_payload(request)
    try:
        response = opera_comment_like(player_data, payload.get("operaId"), payload.get("commentId"))
    except ValueError as error:
        raise refused(error)
    notify_retro_progress(player_data, GROUP_ID, int(faketime()))
    return response


@opening_router.post("/siracusaMap/taskRingGainReward")
@player_data_decorator
async def siracusaMap_taskRingGainReward(player_data, request: Request):
    payload = await json_payload(request)
    try:
        response = claim_task_ring(player_data, payload.get("taskRingId"))
    except ValueError as error:
        raise refused(error)
    notify_retro_progress(player_data, GROUP_ID, int(faketime()))
    return response


router.include_router(opening_router)


LIMIT_RESET = LimitReset(id="siracusa_map", name="叙拉古人点赞次数", day=_reset_likes)


ENTRY = Content(
    id="siracusa_map",
    fresh_template=fresh_siracusa_map_template,
    synced=sync_siracusa_map,
    stage_unlockable=siracusa_map_stage_allowed,
    battle_settled=record_siracusa_map_battle,
    story_finished=record_siracusa_map_story,
    furniture_rewards=siracusa_map_furniture_rewards,
    retro_graduated=graduate_siracusa_map,
    router=router,
)
