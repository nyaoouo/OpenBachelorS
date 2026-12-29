"""干员 at graduation: every operator, and every owned one raised to the limits of the tables."""
from ..admin.operator_edit import raise_to_limits
from ..const.filepath import HANDBOOK_INFO_TABLE
from ..graduation import Graduation, keep_unique, raise_rows
from ..special_operator import is_special_operator
from ..util.const_json_loader import const_json_loader
from ..util.player_data import char_id_lst
from .char_template import repair_unlocked_patch_forms
from .handbook import meets_story_requirement, team_collection_reached, team_collection_rewards


def _operators(player_data, timestamp):
    keep_unique(player_data, [{"type": "CHAR", "id": char_id} for char_id in char_id_lst.copy()], timestamp)


def _met(char, row):
    return all(meets_story_requirement(char, condition) for _, condition in row["unlockParam"])


def _finish_archive(player_data, before, char, timestamp):
    """Read the 密录 and clear the 悖论模拟 the raised operator has unlocked; `before` is the operator as it was."""
    table = const_json_loader[HANDBOOK_INFO_TABLE]
    char_id = char["charId"]
    finished, rewards = {}, []
    addons = player_data["troop"]["addon"]
    own = addons[char_id].copy() if char_id in addons else {}
    if char_id in table["handbookDict"]:
        for _, story in table["handbookDict"][char_id]["handbookAvgList"]:
            story_id = story["storySetId"]
            if (
                story_id in own.get("story", {}) or story["storyGetTime"] > timestamp or not _met(char, story)
                # An unread story with a reward stays for the player to claim.
                or (len(story["rewardItem"]) and _met(before, story))
            ):
                continue
            finished.setdefault("story", {})[story_id] = {"fts": timestamp, "rts": timestamp}
            rewards += [reward.copy() for _, reward in story["rewardItem"]]
    if char_id in table["handbookStageData"]:
        stage = table["handbookStageData"][char_id]
        stage_id = stage["stageId"]
        cleared = stage_id in own.get("stage", {}) and own["stage"][stage_id]["rts"] > 0
        if not cleared and stage["stageGetTime"] <= timestamp and _met(char, stage):
            finished["stage"] = {
                stage_id: {"startTimes": 1, "completeTimes": 1, "state": 3, "fts": timestamp, "rts": timestamp},
            }
            rewards += [reward.copy() for _, reward in stage["rewardItem"]]
    if finished:
        keep_unique(player_data, rewards, timestamp)
        raise_rows(addons, {char_id: finished}, timestamp)


def _growth(player_data, timestamp):
    repair_unlocked_patch_forms(player_data, timestamp)
    reached = {
        reward_id for reward_id, _ in team_collection_rewards() if team_collection_reached(player_data, reward_id)
    }
    chars = player_data["troop"]["chars"]
    for inst_id, char in list(chars):
        before = char.copy()
        nodes = [node for _, node in char["tmpl"]] if "tmpl" in char and len(char["tmpl"]) else [char]
        chosen = [(node, node["currentEquip"]) for node in nodes if "currentEquip" in node and node["currentEquip"]]
        # A special operator is trained by 特勤培训 only.
        raise_to_limits(
            player_data, player_data.extra_save.save_obj, inst_id, trained=not is_special_operator(char["charId"]),
        )
        # A newly unlocked module equips itself; the player's choice goes back.
        for node, equip_id in chosen:
            if node["currentEquip"] != equip_id:
                node["currentEquip"] = equip_id
        _finish_archive(player_data, before, char, timestamp)
    for reward_id, definition in team_collection_rewards():
        if reward_id not in reached and team_collection_reached(player_data, reward_id):
            keep_unique(player_data, [definition["item"].copy()], timestamp)
            player_data["collectionReward"]["team"][reward_id] = 1


ENTRIES = (
    Graduation(id="operators", name="全部干员", note="不含自定义干员。", graduated=_operators),
    Graduation(
        id="growth",
        name="干员养成",
        note="只提升已拥有的干员；训练室里正在专精的技能不变。",
        graduated=_growth,
    ),
)
