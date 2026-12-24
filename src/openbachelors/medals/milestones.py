"""The medal templates that are met or not, read from the save."""
from ..const.filepath import STORY_REVIEW_TABLE
from ..util.const_json_loader import const_json_loader
from .base import Milestone


def _has_chars(data, params):
    return set(params[0].split(";")) <= data.chars.keys()


def _has_evolve_phase(data, params):
    char = data.chars.get(params[0])
    return char is not None and char["evolvePhase"] >= int(params[1])


def _have_potential(data, params):
    return all(char_id in data.chars and data.chars[char_id]["potentialRank"] >= int(params[1])
               for char_id in params[0].split(";"))


def _completed_stages(data, params):
    stage_ids, stages = set(params[0].split(";")), data.player_data["dungeon"]["stages"]
    return sum(stage_id in stages and stages[stage_id]["state"] >= 3 for stage_id in stage_ids) >= int(params[1])


def _story_group_unlocked(data, params):
    group_id, groups = params[0], data.player_data["storyreview"]["groups"]
    definitions = const_json_loader[STORY_REVIEW_TABLE]
    if group_id not in definitions or group_id not in groups:
        return False
    required = {
        story["storyId"] for _, story in definitions[group_id]["infoUnlockDatas"] if story["storyCanShow"]
    }
    unlocked = {story["id"] for _, story in groups[group_id]["stories"] if story["uts"] > 0}
    return bool(required) and required <= unlocked


ENTRIES = (
    Milestone(id="GotChars", met=_has_chars),
    Milestone(id="CharEvolvePhase", met=_has_evolve_phase),
    Milestone(id="CharPotential", met=_have_potential),
    Milestone(id="UnlockStoryGroup", met=_story_group_unlocked),
    Milestone(id="PassStoryStageSome", met=_completed_stages),
)
