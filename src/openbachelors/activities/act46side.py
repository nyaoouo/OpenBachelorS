"""TYPE_ACT46SIDE, act46sre 雪山降临1101·复刻: the board of 喀兰贸易技术研发部 and the devices of 积雪清理系统."""
from random import choice, choices, randint, randrange, sample, shuffle

from fastapi import APIRouter, Depends, Request

from ..const.filepath import ACTIVITY_TABLE
from ..const.json_const import null
from ..content.requests import json_payload, refused, require_opening_missions
from ..mission.missions import grant_mission_reward, refresh_opening_missions
from ..push_message import message, push
from ..side_story.events import (
    current_side_story_battle_end,
    refresh_side_story_entry,
    side_story_battle_activity,
    side_story_can_enter,
    side_story_local_rewards,
    side_story_shop_id,
    side_story_wallet,
    sync_side_story_coin,
)
from ..side_story.local_reopen import local_reopen_ids, local_reopen_record
from ..user.guide import STAGE_STATES
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..util.player_data import player_data_decorator
from .base import SideStoryPlay


ACTIVITY_TYPE = "TYPE_ACT46SIDE"
ACTIVITY_IDS = tuple(key for key in local_reopen_ids() if local_reopen_record(key).type == ACTIVITY_TYPE)
BOARD = "data/act46side_monopoly.json"
RECORD = "opening_act46side_monopoly"
# The client reads the state as a number.
STAGE_LOCKED, STAGE_UNLOCKED, STAGE_PASSED = range(3)
PASS_MEDAL = "Act46sidePassMonopolyStage"
TRAP_DOMAIN = "template_trap_46side"
# trapUnlockDesc names these stages by their code only.
TRAP_STAGES = {"trap_267_xdmac1": "act46side_02", "trap_268_xdmac2": "act46side_04", "trap_269_xdmac3": "act46side_07"}

router = APIRouter(dependencies=[Depends(require_opening_missions)])


def _config(activity_id):
    return const_json_loader[ACTIVITY_TABLE]["activity"][ACTIVITY_TYPE][activity_id]


def _passed(player_data, stage_id):
    stages = player_data["dungeon"]["stages"]
    return stage_id in stages and stages[stage_id]["state"] >= STAGE_STATES["PASS"]


def _unlock_traps(player_data):
    domain = player_data["templateTrap"]["domains"][TRAP_DOMAIN]
    gained = [key for key, stage in TRAP_STAGES.items() if key not in domain["traps"] and _passed(player_data, stage)]
    for key in gained:
        domain["traps"][key] = {"count": 1}
    if gained and not domain["squad"].copy():
        domain["squad"] = gained[:1]


def refresh(player_data, activity_id: str, timestamp: int) -> None:
    coin = side_story_wallet(player_data, side_story_shop_id(activity_id))["coin"]
    state = sync_side_story_coin(player_data, coin, activity_id)
    config = _config(activity_id)
    if "monoStages" not in state:
        state["favorList"] = side_story_local_rewards(activity_id)["favorOperators"].copy()
        state["outerOpen"] = False
        state["game"] = null
        state["monoStages"] = {}
        # Opening profiles inherit every device from the full-unlock template.
        domains = player_data["templateTrap"]["domains"]
        chosen = domains[TRAP_DOMAIN]["squad"].copy() if TRAP_DOMAIN in domains else []
        if TRAP_DOMAIN in domains:
            del domains[TRAP_DOMAIN]
        domains[TRAP_DOMAIN] = {
            "traps": {}, "squad": [key for key in chosen if _passed(player_data, TRAP_STAGES[key])],
        }
    _unlock_traps(player_data)
    if not state["outerOpen"] and _passed(player_data, config["constData"]["entryRequirement"]):
        state["outerOpen"] = True
    _unlock_board(state["monoStages"], config, timestamp)


def _unlock_board(records, config, timestamp):
    open_next = True
    for _, stage in sorted(config["monopolyStageDataMap"], key=lambda row: row[1]["sortId"]):
        stage_id = stage["stageId"]
        if stage_id not in records:
            records[stage_id] = {"state": STAGE_LOCKED, "highScore": 0}
        if records[stage_id]["state"] == STAGE_LOCKED and open_next and stage["startTs"] <= timestamp:
            records[stage_id]["state"] = STAGE_UNLOCKED
        open_next = records[stage_id]["state"] == STAGE_PASSED


class Board:
    """One rebuild in progress: `game` as the client keeps it, `record` with what it never sees."""

    def __init__(self, config, game, record):
        self.combo = config["constData"]["comboTaskProgressCount"]
        self.stage = config["monopolyStageDataMap"][game["stageId"]].copy()
        self.values = const_json_loader[BOARD]["stages"][game["stageId"]].copy()
        # An effect of a combined stage has an id of its own; its icon is that of the plain effect with the same rule.
        self.effects = {
            config["buffDataMap"][key]["buffIconId"]: const_json_loader[BOARD]["effects"][key].copy()
            for key in self.stage["buffIdList"]
        }
        self.game = game
        self.record = record
        self.progressed = False

    @classmethod
    def start(cls, config, stage_id, timestamp):
        game = {"stageId": stage_id, "startTs": timestamp, "round": 0, "step": 0}
        stage = config["monopolyStageDataMap"][stage_id]
        board = cls(config, game, {"tasks": 0, "resource": dict.fromkeys(stage["validResourceIdList"].copy(), 0)})
        first = board.values["resource"] + board.effects.get("station_rebuild_buff_4", {"start": 0})["start"]
        game["nodeList"] = [
            {"type": kind, "resource": first, "buffRate": 1, "lock": False, "crate": False}
            for kind in board._kinds()
        ]
        game["task"] = {"longList": [board._task("long")], "shortList": [board._task("short"), board._task("short")], "score": 0}
        game["buff"] = [
            {"id": buff_id, "process": {"value": 0, "target": effect["every"]} if "every" in effect else null}
            for buff_id, effect in zip(board.stage["buffIdList"], board.effects.values())
        ]
        board._deal()
        board._charge()
        return board

    def _kinds(self):
        count, kinds = len(self.stage["nodeIconStyleIndexList"]), self.stage["validResourceIdList"].copy()
        shuffle(kinds)
        row = [kinds[index % len(kinds)] for index in range(count)]
        shuffle(row)
        return row

    def _task(self, size):
        plan = const_json_loader[BOARD]["tasks"][size]
        self.record["tasks"] += 1
        kinds = sample(self.stage["validResourceIdList"], plan["kinds"])
        return {
            "id": f"{size}_{self.record['tasks']}", "point": plan["point"],
            "process": [{"type": kind, "value": 0, "target": randint(*self.values[size])} for kind in kinds],
        }

    def _deal(self):
        count = const_json_loader[BOARD]["handSize"]
        if (plan := self.effects.get("station_rebuild_buff_6")) is not None:
            count += plan["start"] + min(self.game["task"]["score"] // plan["score"], plan["most"])
        self.game["cardList"] = choices(range(1, self.values["maxPoint"] + 1), k=count)
        self.game["lastCard"] = 0

    def _charge(self):
        """One round more for the timed effects; a full one acts and starts again."""
        for buff in self.game["buff"]:
            process = buff["process"]
            if process is null:
                continue
            process["value"] = (process["value"] + 1) % process["target"]
            if process["value"] == 0:
                self._act()

    def _act(self):
        nodes = self.game["nodeList"]
        if (boost := self.effects.get("station_rebuild_buff_1")) is not None:
            first = randrange(len(nodes))
            for index, node in enumerate(nodes):
                node["buffRate"] = boost["rate"] if (index - first) % len(nodes) < boost["areas"] else 1
        if "station_rebuild_buff_2" in self.effects:
            for node, kind in zip(nodes, self._kinds()):
                node["type"] = kind
        if (lock := self.effects.get("station_rebuild_buff_3")) is not None:
            closed = sample(range(len(nodes)), lock["areas"])
            for index, node in enumerate(nodes):
                node["lock"] = index in closed
                node["resource"] = self.values["resource"] + (0 if node["lock"] else lock["resource"])
        if (chest := self.effects.get("station_rebuild_buff_5")) is not None:
            found = sample(range(len(nodes)), chest["areas"])
            for index, node in enumerate(nodes):
                node["crate"] = index in found

    def _gain(self, amounts, bonus=0):
        """Give gathered amounts to every open task and replace the finished ones."""
        for kind in self.record["resource"]:
            self.record["resource"][kind] += amounts.get(kind, 0) + bonus
        tasks = self.game["task"]
        for size in ("long", "short"):
            for index, task in enumerate(tasks[f"{size}List"]):
                for row in task["process"]:
                    value = min(row["value"] + amounts.get(row["type"], 0) + bonus, row["target"])
                    self.progressed |= value != row["value"]
                    row["value"] = value
                if all(row["value"] == row["target"] for row in task["process"]):
                    tasks["score"] += task["point"]
                    tasks[f"{size}List"][index] = self._task(size)

    def _spend(self, index, after=0):
        cards = self.game["cardList"]
        if not cards[index] or after and cards[index] != after + 1:
            raise refused("不能使用这张修缮规划")
        # The client counts a used plan as 0 and keeps the others in their places.
        card, cards[index] = cards[index], 0
        return card

    def move(self, index):
        nodes, lap = self.game["nodeList"], self.effects.get("station_rebuild_buff_4")
        for _ in range(self._spend(index)):
            self.game["step"] += 1
            node = nodes[self.game["step"] % len(nodes)]
            if lap is not None and node is nodes[0]:
                for area in nodes:
                    area["resource"] += lap["lap"]
            if node["crate"]:
                node["crate"] = False
                self._gain({choice(self.stage["validResourceIdList"]): self.effects["station_rebuild_buff_5"]["resource"]})
        self.game["lastCard"] = 0

    def mine(self, index):
        if all(self.game["cardList"]):
            raise refused("需先前进才能收集资源")
        last = self.game["lastCard"]
        self.game["lastCard"] = card = self._spend(index, last)
        node = self.game["nodeList"][self.game["step"] % len(self.game["nodeList"])]
        if node["lock"]:
            return False
        self._gain({node["type"]: node["resource"] * node["buffRate"] * card}, self.combo if last else 0)
        return last > 0

    def end_round(self):
        if self.game["round"] + 1 >= self.stage["maxTurn"]:
            raise refused("已是最后一回合")
        self.game["round"] += 1
        self._deal()
        self._charge()


def _open_state(player_data, payload):
    activity_id = payload.get("activityId")
    timestamp = int(faketime())
    if activity_id in ACTIVITY_IDS and side_story_can_enter(player_data):
        end = current_side_story_battle_end(activity_id)
        if end is not None and timestamp <= end:
            refresh_side_story_entry(player_data, timestamp)
            state = player_data["activity"][ACTIVITY_TYPE][activity_id]
            if state["outerOpen"]:
                return activity_id, state, timestamp
    raise refused("当前活动未开放")


def _records(player_data, activity_id):
    return player_data.extra_save.save_obj.setdefault(RECORD, {}).setdefault(activity_id, {"passes": 0})


def _board(player_data, activity_id, state):
    if state["game"] is null:
        raise refused("没有进行中的重建")
    return Board(_config(activity_id), state["game"].copy(), _records(player_data, activity_id)["game"])


async def _turn(player_data, request, action):
    """Run one action on the saved board and answer as the three routes of a turn do."""
    payload = await json_payload(request)
    activity_id, state, _ = _open_state(player_data, payload)
    board = _board(player_data, activity_id, state)
    tasks = board.game["task"]
    before = [task["id"] for task in (*tasks["longList"], *tasks["shortList"])]
    combo = action(board, payload)
    state["game"] = board.game
    return {"taskProgressed": board.progressed, "combo": combo is True, "beforeTaskIdList": before}


@router.post("/activity/act46side/startGame")
@player_data_decorator
async def activity_act46side_startGame(player_data, request: Request):
    payload = await json_payload(request)
    activity_id, state, timestamp = _open_state(player_data, payload)
    stage_id = payload.get("stageId")
    records = state["monoStages"]
    if stage_id not in records or records[stage_id]["state"] == STAGE_LOCKED or state["game"] is not null:
        raise refused("可重建区域尚未解锁，或仍有进行中的重建")
    board = Board.start(_config(activity_id), stage_id, timestamp)
    _records(player_data, activity_id)["game"] = board.record
    state["game"] = board.game
    return {}


@router.post("/activity/act46side/move")
@player_data_decorator
async def activity_act46side_move(player_data, request: Request):
    return await _turn(player_data, request, lambda board, payload: board.move(payload.get("index")))


@router.post("/activity/act46side/mining")
@player_data_decorator
async def activity_act46side_mining(player_data, request: Request):
    return await _turn(player_data, request, lambda board, payload: board.mine(payload.get("index")))


@router.post("/activity/act46side/endRound")
@player_data_decorator
async def activity_act46side_endRound(player_data, request: Request):
    return await _turn(player_data, request, lambda board, payload: board.end_round())


def _count_pass(player_data, activity_id, timestamp):
    from ..medals.activity import award_opening_side_story_medal, medal_activity_basic
    from ..medals.activity_battle import battle_medal_rules, publish_counter_progress

    record = _records(player_data, activity_id)
    record["passes"] += 1
    activity = medal_activity_basic(activity_id)
    for rule in battle_medal_rules(activity, {PASS_MEDAL}):
        target = int(rule["unlockParam"][1])
        if record["passes"] < target:
            publish_counter_progress(player_data, activity, rule, timestamp, record["passes"], target)
        else:
            award_opening_side_story_medal(player_data, rule, timestamp, activity_id=activity_id)


@router.post("/activity/act46side/settleGame")
@player_data_decorator
async def activity_act46side_settleGame(player_data, request: Request):
    activity_id, state, timestamp = _open_state(player_data, await json_payload(request))
    board = _board(player_data, activity_id, state)
    score, target = board.game["task"]["score"], board.stage["taskRequiredAmount"]
    record = state["monoStages"][board.stage["stageId"]]
    is_high_score = score > record["highScore"]
    if is_high_score:
        record["highScore"] = score
    state["game"] = null
    del _records(player_data, activity_id)["game"]
    rewards = []
    if score >= target:
        if record["state"] != STAGE_PASSED:
            record["state"] = STAGE_PASSED
            for reward in board.stage["rewardList"]:
                grant_mission_reward(player_data, reward, rewards)
            _unlock_board(state["monoStages"], _config(activity_id), timestamp)
        _count_pass(player_data, activity_id, timestamp)
        # The set medal follows its parts at the medal refresh.
        refresh_opening_missions(player_data)
    return {
        "stageId": board.stage["stageId"], "resource": board.record["resource"], "score": score, "target": target,
        "isHighScore": is_high_score, "rewards": rewards,
    }


def _announce(player_data, attempt, summary, response, first_complete):
    """Tell what the first clear of a stage opened; the devices are shared with the permanent version."""
    if attempt["practice"] or attempt["completeState"] < STAGE_STATES["PASS"] or not attempt["firstClear"]:
        return
    stage_id, activity_id = attempt["stageId"], side_story_battle_activity(attempt)
    if activity_id in ACTIVITY_IDS and stage_id == _config(activity_id)["constData"]["entryRequirement"]:
        push(response, message("act46sideOuterOpen", {"actId": activity_id}))
    for index, (trap_id, trap_stage) in enumerate(TRAP_STAGES.items()):
        if stage_id == trap_stage:
            _unlock_traps(player_data)
            push(response, message(
                "templateTrapUnlock", {"domainId": TRAP_DOMAIN, "trapId": trap_id, "isFirst": index == 0},
            ))


ENTRY = SideStoryPlay(
    id=ACTIVITY_TYPE, keys=ACTIVITY_IDS, refresh=refresh, router=router, battle_counted=_announce,
    medal_templates=frozenset({PASS_MEDAL}),
)
