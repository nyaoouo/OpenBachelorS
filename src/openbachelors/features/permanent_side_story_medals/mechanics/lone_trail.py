from ....util.opening_quest import COMPLETE
from ..store import NAMESPACE


TEMPLATES = frozenset({"PassStoryStageSome"})


def record_story_finish(player_data, retro_id, stage_id, timestamp):
    """Receipt of a story finish resolved to this permanent source; the caller writes it before awarding."""
    finishes = player_data.extra_save.save_obj.setdefault(NAMESPACE, {}).setdefault("storyFinishes", {})
    finishes.setdefault(retro_id, {}).setdefault(stage_id, timestamp)


def qualifying_medals(player_data, suite):
    finished = player_data.extra_save.save_obj.get(NAMESPACE, {}).get("storyFinishes", {}).get(suite.retro_id, {})
    stages = player_data["dungeon"]["stages"]
    done = {
        stage_id for stage_id in finished
        if stage_id in stages and stages[stage_id]["state"] >= COMPLETE
    }
    qualified = set()
    for rule in suite.medals:
        if rule["template"] not in TEMPLATES:
            continue
        stage_ids, count = rule["unlockParam"].copy()
        required = set(stage_ids.split(";"))
        if 0 < int(count) <= len(required & done) and required <= suite.stage_ids:
            qualified.add(rule["medalId"])
    return qualified
