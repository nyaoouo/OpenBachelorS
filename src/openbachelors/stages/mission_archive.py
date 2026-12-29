"""mainline.charVoiceRecord 尘封密室: the voice records of a chapter and their rewards."""
import re

from fastapi import APIRouter, Depends, HTTPException, Request

from ..const.filepath import ACTIVITY_TABLE, STAGE_TABLE
from ..content.base import Content
from ..graduation import keep_unique
from ..content.requests import json_payload, require_opening_mode
from ..util.player_data import player_data_decorator
from ..util.const_json_loader import ConstJson, ConstJsonLike, const_json_loader
from ..util.faketime import faketime
from ..mission.missions import grant_mission_reward
from ..quest.stage import COMPLETE, PASSED, has_cleared_opening_stage
from ..user.operator_reward import award_opening_operator
from ..resource.stock_base import log_unsupported
from . import explore

REWARDS = "data/opening_mission_archive_rewards.json"
UNLOCKED, CLAIMED = 1, 2  # LOCKED (0) is a missing node key
_TAGS = re.compile(r"<[^>]*>")
_TOPIC_RULE = re.compile(r"^通关(?P<code>\S+?)后解锁$")
_EXPLORE_RULE = re.compile(r"^在【隐秘战线】中，完成(?P<count>\d+)个战线任务$")
# (pattern, minimum stage state, the stage must be story-only)
_STAGE_RULES = (
    (_TOPIC_RULE, PASSED, False),
    (re.compile(r"^以3星评价完成(?P<code>\S+)$"), COMPLETE, False),
    (re.compile(r"^观看(?P<code>\S+)$"), COMPLETE, True),
)


def _topics():
    return const_json_loader[ACTIVITY_TABLE]["missionArchives"]


def _is_map(value):
    if isinstance(value, ConstJson):
        return value.is_dict
    return isinstance(value, (dict, ConstJsonLike))


def _stage_index(topics):
    """{(zone id, stage code): [(stage id, story-only)]} for the zones the topics name."""
    zones = {zone for _, topic in topics for _, zone in topic["zones"]}
    index = {}
    for stage_id, stage in const_json_loader[STAGE_TABLE]["stages"]:
        if stage["zoneId"] in zones:
            index.setdefault((stage["zoneId"], stage["code"]), []).append((stage_id, stage["isStoryOnly"]))
    return index


def _stage_condition(index, zones, code, state, story_only):
    found = [
        stage_id for zone in zones for stage_id, story in index.get((zone, code), ()) if story or not story_only
    ]
    if len(found) != 1:
        return None
    stage_id = found[0]
    return lambda player_data: has_cleared_opening_stage(player_data, stage_id, state), stage_id


def _condition(index, zones, text):
    """(predicate over player_data, stage id it reads or None) for a table text, or None if no strict rule fits."""
    text = _TAGS.sub("", text) if isinstance(text, str) else ""
    match = _EXPLORE_RULE.match(text)
    if match:
        needed = int(match["count"])
        return lambda player_data: explore.explore_completed_mission_count(player_data) >= needed, None
    for pattern, state, story_only in _STAGE_RULES:
        match = pattern.match(text)
        if match:
            return _stage_condition(index, zones, match["code"], state, story_only)
    return None


def _compile():
    """Per topic: (id, table row, open condition, [(node id, node row, condition)])."""
    topics = _topics()
    index = _stage_index(topics)
    compiled = []
    for topic_id, topic in topics:
        zones = [zone for _, zone in topic["zones"]]
        nodes = [
            (node["nodeId"], node, _condition(index, zones, node["unlockDesc"])) for _, node in topic["nodes"]
        ]
        compiled.append((topic_id, topic, _condition(index, zones, topic["unlockDesc"]), nodes))
    return compiled


def _report(topic_id, topic, opening, nodes):
    if opening is None:
        log_unsupported(f"mission_archive:{topic_id}", f"解锁文字无法识别，不会解锁：{topic['unlockDesc']}")
    for node_id, node, condition in nodes:
        if condition is None:
            log_unsupported(f"mission_archive:{topic_id}/{node_id}", f"解锁文字无法识别，不会解锁：{node['unlockDesc']}")


def _refresh_topic(player_data, topic_id, opening, nodes):
    records = player_data["mainline"]["charVoiceRecord"]
    changed = False
    if topic_id not in records or not _is_map(records[topic_id]):
        records[topic_id] = {"isOpen": False, "confirmEnterReward": False, "nodes": {}}
        changed = True
    entry = records[topic_id]
    for key in ("isOpen", "confirmEnterReward"):
        if key not in entry:
            entry[key] = False
            changed = True
    # The client throws on a null nodes.
    if "nodes" not in entry or not _is_map(entry["nodes"]):
        entry["nodes"] = {}
        changed = True
    if not entry["isOpen"] and opening is not None and opening[0](player_data):
        entry["isOpen"] = True
        changed = True
    states = entry["nodes"]
    for node_id, _, condition in nodes:
        held = node_id in states and type(states[node_id]) is int and states[node_id] in (UNLOCKED, CLAIMED)
        if not held and condition is not None and condition[0](player_data):
            states[node_id] = UNLOCKED
            changed = True
    return changed


def sync_mission_archive(player_data, timestamp: int) -> bool:
    changed = False
    for topic_id, topic, opening, nodes in _compile():
        _report(topic_id, topic, opening, nodes)
        changed |= _refresh_topic(player_data, topic_id, opening, nodes)
    return changed


def graduate_mission_archive(player_data, timestamp: int) -> None:
    """Opens every topic and node; node rewards (potential tokens, not paid here) stay claimable."""
    records = player_data["mainline"]["charVoiceRecord"]
    # A topic that was open before the graduation keeps its unclaimed entry reward.
    opened = {topic_id for topic_id, entry in records if "isOpen" in entry and entry["isOpen"]}
    sync_mission_archive(player_data, timestamp)
    for topic_id, _, _, nodes in _compile():
        entry = records[topic_id]
        if topic_id not in opened:
            entry["isOpen"] = True
            if not entry["confirmEnterReward"] and (rewards := _rewards_of(topic_id, "entry")) is not None:
                keep_unique(player_data, rewards, timestamp)
                entry["confirmEnterReward"] = True
        for node_id, _, _ in nodes:
            if node_id not in entry["nodes"] or not entry["nodes"][node_id]:
                entry["nodes"][node_id] = UNLOCKED


def _refresh_for_stage(player_data, stage_id, timestamp):
    for _, _, opening, nodes in _compile():
        conditions = (opening, *(condition for _, _, condition in nodes))
        if any(condition is not None and condition[1] == stage_id for condition in conditions):
            sync_mission_archive(player_data, timestamp)
            return


def record_mission_archive_battle(player_data, attempt: dict, summary: dict, response: dict, timestamp: int) -> None:
    _refresh_for_stage(player_data, attempt["stageId"].removesuffix("#s"), timestamp)


def record_mission_archive_story(player_data, stage_id: str, response: dict, timestamp: int) -> None:
    _refresh_for_stage(player_data, stage_id, timestamp)


def _grant(player_data, rewards):
    items = []
    for reward in rewards:
        if reward["type"] == "CHAR":
            for _ in range(reward["count"]):
                items.append({**reward.copy(), "count": 1, "charGet": award_opening_operator(player_data, reward["id"])})
        else:
            grant_mission_reward(player_data, reward, items)
    return items


def _open_topic(player_data, topic_id):
    """The stored entry of an open topic after a sync, or None."""
    if not isinstance(topic_id, str) or topic_id not in _topics():
        return None
    sync_mission_archive(player_data, int(faketime()))
    entry = player_data["mainline"]["charVoiceRecord"][topic_id]
    return entry if entry["isOpen"] is True else None


def _rewards_of(topic_id, part, node_id=None):
    data = const_json_loader[REWARDS]
    topic = data[topic_id] if topic_id in data else {}
    if node_id is None:
        rewards = topic[part] if part in topic else None
    else:
        rewards = topic[part][node_id] if part in topic and node_id in topic[part] else None
    if rewards is None:
        log_unsupported(f"mission_archive:{topic_id}/{node_id or part}", "没有有依据的奖励，未发放。")
        return None
    return rewards.copy()


def claim_entry_reward(player_data, topic_id):
    """Pay the entry reward once and return its items, or None for a refused claim."""
    entry = _open_topic(player_data, topic_id)
    if entry is None or entry["confirmEnterReward"]:
        return None
    rewards = _rewards_of(topic_id, "entry")
    if rewards is None:
        return None
    entry["confirmEnterReward"] = True
    return _grant(player_data, rewards)


def claim_node_reward(player_data, topic_id, node_id):
    """Pay an UNLOCKED node once and return its items, or None for a refused claim."""
    entry = _open_topic(player_data, topic_id)
    if entry is None or not isinstance(node_id, str) or node_id not in entry["nodes"]:
        return None
    if type(entry["nodes"][node_id]) is not int or entry["nodes"][node_id] != UNLOCKED:
        return None
    rewards = _rewards_of(topic_id, "nodes", node_id)
    if rewards is None:
        return None
    entry["nodes"][node_id] = CLAIMED
    return _grant(player_data, rewards)


router = APIRouter(dependencies=[Depends(require_opening_mode)])


@router.post("/mainline/enterCharVoiceRecord")
@player_data_decorator
async def mainline_enterCharVoiceRecord(player_data, request: Request):
    items = claim_entry_reward(player_data, (await json_payload(request)).get("topicId"))
    if items is None:
        raise HTTPException(status_code=400, detail="Archive entry is unavailable")
    return {"reward": items}


@router.post("/mainline/confirmCharVoiceRecordReward")
@player_data_decorator
async def mainline_confirmCharVoiceRecordReward(player_data, request: Request):
    payload = await json_payload(request)
    items = claim_node_reward(player_data, payload.get("topicId"), payload.get("nodeId"))
    if items is None:
        raise HTTPException(status_code=400, detail="Archive node is unavailable")
    return {"reward": items}


ENTRY = Content(
    id="mission_archive",
    synced=sync_mission_archive,
    battle_settled=record_mission_archive_battle,
    story_finished=record_mission_archive_story,
    graduated=graduate_mission_archive,
    router=router,
)
