"""Quests, NPC dialogues, base residents and their messages, all derived from the saved progress."""
import re
from functools import lru_cache

from ..const.filepath import SANDBOX_PERM_TABLE, STORY_TABLE
from .const_json_loader import const_json_loader
from .faketime import faketime


STORY_KEY = "story"
QUEST_UNCOMPLETE = 0
QUEST_COMPLETE = 1
QUEST_BADGES = {"MAIN": 1, "SIDE": 2}
NPC_DIALOGS = {"BEFORE": 1, "REACT": 2, "AFTER": 3}
# LOCAL: no table links a map node to its NPC; the pairs follow the order of the quests and the rooms of the dialogues.
NODE_NPCS = {
    1: "main1_1", 2: "main1_2", 3: "main1_3b", 4: "main1_4b", 6: "main2_1", 7: "main2_2", 8: "main2_3", 9: "main2_4",
    11: "main3_1", 12: "main3_2", 13: "main3_3", 14: "main3_4", 16: "main4_1", 17: "main4_2", 18: "main4_3",
    19: "main4_4", 24: "xb2smy", 25: "xb2smy2", 26: "branch2_1", 27: "branch2_2", 28: "branch3_1", 29: "branch3_2",
}
# LOCAL: one resident joins per cleared main stage; the level files of the base hold their places from a base level on.
RESIDENTS = {
    2: ("basenpc_xb2cls", "basenpc_xbhung_enemy", "basenpc_trademan"),
    4: (
        "basenpc_xb2smy", "basenpc_xb2eltrsm_enemy", "basenpc_xb2mtr", "basenpc_xb2mdrock_enemy", "basenpc_xb2amy",
        "basenpc_xbshap_enemy",
    ),
    6: (
        "basenpc_xb2tex", "basenpc_xb2mcnd_enemy", "basenpc_xb2mcnelp_enemy", "basenpc_xb2mcnrhd_enemy",
        "basenpc_xb2mcnrsh_enemy",
    ),
    8: (
        "basenpc_xb2ach", "basenpc_xb2mcnist_enemy", "basenpc_xbblsk_enemy", "basenpc_xbmedc_enemy",
        "basenpc_xbswrd_enemy",
    ),
}
# The base tutorial plays while this quest is open. It cannot be skipped and names its cards by their position, so it
# only runs on an untouched base with one of each of these traps and nothing else.
TUTORIAL_QUEST = "mainline1_3a"
TUTORIAL_TRAPS = ("trap_622_xb2clr", "trap_638_xb2oafkp", "trap_635_xb2owdp", "trap_604_xb2ofb2")
_MESSAGES = (
    ("quest", "sandboxV3QuestFinish", "questId"),
    ("lineDone", "sandboxV3QuestLineFinish", "questLineId"),
    ("lineOpen", "sandboxV3QuestLineStart", "questLineId"),
    ("zone", "sandboxV3ZoneUnlock", "zoneId"),
    ("band", "sandboxV3UnlockBand", "bandId"),
    ("good", "sandboxV3HomeShopGoodUnlock", "goodId"),
    ("achievement", "sandboxV3Achievement", "achievementId"),
)


def resident_ids(theme, config):
    """The named and the walking residents of the base."""
    from .opening_reclamation_v3_settlement import node_cleared

    count = sum(
        node_cleared(theme, node_id) for node_id, node in config["mainMapData"]["nodes"]
        if node["stageId"] and re.fullmatch(r"RA-[0-9]+", config["stageData"][node["stageId"]]["code"])
    )
    order = [(npc_id, level) for level, group in RESIDENTS.items() for npc_id in group]
    joined = [npc_id for npc_id, level in order[:count] if level <= theme["base"]["level"]]
    return (
        [npc_id for npc_id in joined if npc_id in config["npcData"]],
        [npc_id for npc_id in joined if npc_id in config["enemyNpcData"]],
    )


@lru_cache
def _cutscenes(topic_id):
    """Story of each quest that a base cutscene closes."""
    trigger = re.compile(rf"{re.escape(topic_id)}_(\w+)_baseAvg")
    return {
        match[1]: story_id for story_id, story in const_json_loader[STORY_TABLE]
        if story["trigger"] and (match := trigger.fullmatch(story["trigger"]["key"] or ""))
    }


def _at_base(config, quest):
    return quest["questRouteParam"] == config["gameConst"]["basementNodeId"]


def _upgrade_target(quest):
    match = re.search(r"升级基地至([0-9]+)级", quest["questTargetDesc"] or "")
    return int(match[1]) if match else 0


def _is_talk(config, topic_id, quest):
    return _at_base(config, quest) and not _upgrade_target(quest) and quest["questId"] not in _cutscenes(topic_id)


def _tutorial_ready(theme, config, story):
    """Whether the base tutorial can be finished; LOCAL: the missing traps are handed out once."""
    base = theme["base"]
    if any(len(placements) for _, placements in base["building"]) or "debris" in base and len(base["debris"]):
        return False
    traps = {trap["itemId"]: trap["trapId"] for _, trap in config["baseTrapData"] if trap["trapLevel"] == 1}
    stock = theme["inventory"]["trap"]
    held = {item_id: count for item_id, count in stock if count}
    if any(count > 1 or traps.get(item_id) not in TUTORIAL_TRAPS for item_id, count in held.items()):
        return False
    missing = [item_id for item_id, trap in traps.items() if trap in TUTORIAL_TRAPS and item_id not in held]
    if missing and story.get("kit"):
        return False
    for item_id in missing:
        stock[item_id] = 1
    story["kit"] = True
    return True


def _quest_done(theme, config, topic_id, quest, flags, talks):
    from .opening_reclamation_v3_settlement import node_cleared

    if not _at_base(config, quest):
        return node_cleared(theme, quest["questRouteParam"])
    target = _upgrade_target(quest)
    if target:
        return theme["base"]["level"] >= target
    quest_id = quest["questId"]
    cutscenes = _cutscenes(topic_id)
    if quest_id in cutscenes:
        return cutscenes[quest_id] in flags and bool(flags[cutscenes[quest_id]])
    return quest_id in talks


def _chains(config):
    """The main quests as one chain, then one chain for each side line, in order."""
    chains = {}
    for _, quest in config["questData"]:
        line = quest["questLine"]
        badge = config["questLineData"][line]["questLineBadgeType"]
        if badge in QUEST_BADGES:
            chains.setdefault("MAIN" if badge == "MAIN" else line, []).append(quest)
    for quests in chains.values():
        quests.sort(key=lambda quest: quest["sortId"])
    return chains


def _project_quests(theme, config, topic_id, metadata, flags):
    """Publish the current quests of every chain and return them."""
    from .opening_reclamation_v3_progress import node_available
    from .opening_reclamation_v3_settlement import node_cleared

    if "quest" not in theme:
        theme["quest"] = {"pending": [], "complete": []}
    saved = theme["quest"]
    # An old save has no story record yet; it is not sent back to the base story of earlier stages.
    catch_up = STORY_KEY not in metadata
    story = metadata.setdefault(STORY_KEY, {})
    talks = story.get("talks", ())
    previous = saved["complete"].copy()
    done, current = set(previous), []
    lines = {}
    for quest_id, quest in config["questData"]:
        lines.setdefault(quest["questLine"], []).append(quest_id)
    # A graduated account starts with the lines alone.
    alone = {line for line, quests in lines.items() if line in done and done.isdisjoint(quests)}
    for key, chain in _chains(config).items():
        # A cleared stage closes the stages before it, and for an old save the base story too.
        reached = max((
            quest["sortId"] for quest in chain
            if not _at_base(config, quest) and node_cleared(theme, quest["questRouteParam"])
        ), default=0)
        first = chain[0]["questRouteParam"]
        shown = key == "MAIN" or node_available(theme, config, config["mainMapData"]["nodes"][first])
        upgrading = waiting = False
        for quest in chain:
            quest_id = quest["questId"]
            if quest_id in done:
                continue
            if quest["questLine"] in alone:
                done.add(quest_id)
                continue
            upgrade = _upgrade_target(quest)
            if (
                not upgrade and quest["sortId"] < reached and (catch_up or not _at_base(config, quest))
                or _quest_done(theme, config, topic_id, quest, flags, talks)
            ):
                done.add(quest_id)
                continue
            # The base story comes in order; the next stage and upgrade stay listed beside it.
            if _at_base(config, quest) and upgrading:
                break
            if _at_base(config, quest) and waiting and not upgrade:
                continue
            if shown:
                current.append(quest)
            if not _at_base(config, quest):
                break
            upgrading, waiting = bool(upgrade), True

    named, walking = resident_ids(theme, config)
    hidden = sorted(
        (quest for _, quest in config["questData"] if quest["questLine"] == "basenpcline"),
        key=lambda quest: quest["sortId"],
    )
    done.update(quest["questId"] for quest in hidden[:len(named) + len(walking)])
    done.update(line for line, quests in lines.items() if all(quest_id in done for quest_id in quests))
    order = [*(quest_id for quest_id, _ in config["questData"]), *lines]
    added = [key for key in order if key in done and key not in previous]
    if added:
        saved["complete"] = [*previous, *added]

    current.sort(key=lambda quest: quest["sortId"])
    # The client plays the tutorial only while its quest is not complete; the dialogue plays either way.
    tutorial = any(quest["questId"] == TUTORIAL_QUEST for quest in current) and _tutorial_ready(theme, config, story)
    rows = [{
        "id": quest["questId"],
        "state": QUEST_COMPLETE if quest["questId"] == TUTORIAL_QUEST and not tutorial else QUEST_UNCOMPLETE,
        "progress": [[theme["base"]["level"], target]] if (target := _upgrade_target(quest)) else [],
    } for quest in current]
    if saved["pending"].copy() != rows:
        saved["pending"] = rows
    return current


def _npc_row(config, npc_id, dialogs, badge):
    return {
        "id": npc_id, "instId": config["npcData"][npc_id]["sortId"], "enable": True, "badge": badge,
        "dialog": dialogs,
    }


def _npc_dialogs(config, npc_id):
    phases = config["npcData"][npc_id]["dialogIds"]
    return [value for phase, value in NPC_DIALOGS.items() if phase in phases]


def _normal_npcs(theme, config, topic_id, metadata, quests):
    """The NPC of each open story stage, and the one that waits in the base."""
    from .opening_reclamation_v3_progress import node_available
    from .opening_reclamation_v3_settlement import node_cleared

    nodes = config["mainMapData"]["nodes"]
    current = theme["current"] if "current" in theme else None
    talked = set(metadata.get("run", {}).get("talked", ()))
    result = {}
    for number, name in NODE_NPCS.items():
        node_id, npc_id = f"{topic_id}_node_{number:02d}", f"npc_{name}"
        if (
            node_id not in nodes or npc_id not in config["npcData"] or node_cleared(theme, node_id)
            or not node_available(theme, config, nodes[node_id])
        ):
            continue
        dialogs = _npc_dialogs(config, npc_id)
        if current is not None and current["nodeId"] == node_id:
            dialogs = [value for value in dialogs if value not in talked]
        if dialogs:
            badge = QUEST_BADGES["MAIN" if name.startswith("main") else "SIDE"]
            result[node_id] = [_npc_row(config, npc_id, dialogs, badge)]

    if theme["base"]["level"] >= config["gameConst"]["basementMapUnlockLevel"]:
        for quest in quests:
            npc_id = "npc_" + quest["questId"].replace("mainline", "main")
            if _is_talk(config, topic_id, quest) and npc_id in config["npcData"]:
                row = _npc_row(config, npc_id, _npc_dialogs(config, npc_id), QUEST_BADGES["MAIN"])
                result[config["gameConst"]["basementNodeId"]] = [row]
    return result


def _project_npcs(theme, config, topic_id, metadata, quests):
    if "npc" not in theme or theme["npc"] is None:
        theme["npc"] = {"normal": {}, "base": {"trap": [], "enemy": []}}
    npc = theme["npc"]
    normal = _normal_npcs(theme, config, topic_id, metadata, quests)
    saved = npc["normal"]
    previous = saved.copy()
    for node_id in previous:
        if node_id not in normal:
            del saved[node_id]
    for node_id, rows in normal.items():
        if previous.get(node_id) != rows:
            saved[node_id] = rows

    named, walking = resident_ids(theme, config)
    traps = [{"instId": config["npcData"][key]["sortId"], "id": key, "enable": True} for key in named]
    residents = npc["base"]
    if residents["trap"].copy() != traps:
        residents["trap"] = traps
    if residents["enemy"].copy() != walking:
        residents["enemy"] = walking

    current = theme["current"] if "current" in theme else None
    if current is not None:
        rows = normal.get(current["nodeId"])
        instance = rows[0]["instId"] if rows else -1
        game = current["game"]
        if "npcInstId" not in game or game["npcInstId"] != instance:
            game["npcInstId"] = instance


def project_story(theme, config, topic_id, metadata, flags):
    """Bring quests, NPCs and residents in line with the progress."""
    quests = _project_quests(theme, config, topic_id, metadata, flags)
    _project_npcs(theme, config, topic_id, metadata, quests)


def project_progress(theme, config, topic_id, metadata, flags):
    """Publish the story and the base numbers that depend on it."""
    from .opening_reclamation_v3_base import project_base_score, project_upgrade_conditions

    project_story(theme, config, topic_id, metadata, flags)
    project_base_score(theme, config, metadata)
    project_upgrade_conditions(theme, config, topic_id)


def record_home_talk(theme, config, topic_id, metadata):
    """A saved visit to the base ends the dialogue that waited there."""
    for row in theme["quest"]["pending"].copy() if "quest" in theme else ():
        quest_id = row["id"]
        if quest_id in config["questData"] and _is_talk(config, topic_id, config["questData"][quest_id]):
            talks = metadata.setdefault(STORY_KEY, {}).setdefault("talks", [])
            if quest_id not in talks:
                talks.append(quest_id)


def record_battle_talk(run, payload):
    """Do not replay a dialogue on a later day of the same expedition."""
    if payload.get("giveUp"):
        return
    talked = {*run.get("talked", ()), NPC_DIALOGS["BEFORE"]}
    output = payload.get("npcOutput")
    if isinstance(output, list) and any(
        isinstance(row, dict) and row.get("dialogue") == NPC_DIALOGS["AFTER"] for row in output
    ):
        talked.add(NPC_DIALOGS["AFTER"])
    run["talked"] = sorted(talked)


def story_snapshot(theme, config):
    """What the player has unlocked, to tell the client what an action added."""
    from .opening_reclamation_v3_base import _good_unlocked

    quest = theme["quest"]
    complete = set(quest["complete"].copy())
    pending = {row["id"] for row in quest["pending"].copy()}
    lines = {}
    for quest_id, row in config["questData"]:
        if config["questLineData"][row["questLine"]]["questLineBadgeType"] in QUEST_BADGES:
            lines.setdefault(row["questLine"], []).append(quest_id)
    nodes = config["mainMapData"]["nodes"]
    home_zone = nodes[config["gameConst"]["basementNodeId"]]["zoneId"]
    collected = theme["collect"]["complete"]
    goods = config["baseShopGoodExtraData"]
    return {
        "quest": {key for key in complete if key in config["questData"] and config["questData"][key]["isDisplay"]},
        "lineDone": {line for line, quests in lines.items() if complete.issuperset(quests)},
        "lineOpen": {line for line, quests in lines.items() if not (complete | pending).isdisjoint(quests)},
        "zone": {nodes[key]["zoneId"] for key in theme["map"]["node"].copy() if key in nodes} - {home_zone},
        # The bands appear with the first visit, which unlocks nothing.
        "band": {key for key, row in theme["band"] if row["level"] > 0} if "band" in theme else None,
        "good": {
            key for key, _ in config["baseShopGoodData"] if key in goods and _good_unlocked(theme, config, key)
        },
        "achievement": set(collected["achievement"].copy()) if "achievement" in collected else set(),
    }


def story_messages(before, theme, config, topic_id):
    after = story_snapshot(theme, config)
    return [
        {"path": path, "payload": {"topicId": topic_id, field: key}}
        for name, path, field in _MESSAGES if before[name] is not None
        for key in sorted(after[name] - before[name])
    ]


def finish_reclamation_story(player, story_id):
    """Close the quest whose base cutscene has ended and return the messages for the client."""
    from .opening_reclamation import opening_reclamation_available, opening_reclamation_topics
    from .opening_reclamation_medals import refresh_opening_reclamation_medals
    from .opening_reclamation_v3_dispatch import EXPEDITION_KEY

    topic_id = next((
        key for key, template in opening_reclamation_topics().items()
        if template == "SANDBOX_V3" and story_id in _cutscenes(key).values()
    ), None)
    if topic_id is None or "sandboxPerm" not in player or not opening_reclamation_available(player):
        return []
    sandbox = player["sandboxPerm"]
    templates = sandbox["template"] if "template" in sandbox else {}
    themes = templates["SANDBOX_V3"] if "SANDBOX_V3" in templates else {}
    if topic_id not in themes or "quest" not in themes[topic_id]:
        return []
    theme = themes[topic_id]
    config = const_json_loader[SANDBOX_PERM_TABLE]["detail"]["SANDBOX_V3"][topic_id]
    metadata = player.extra_save.save_obj.setdefault(EXPEDITION_KEY, {})
    before = story_snapshot(theme, config)
    project_progress(theme, config, topic_id, metadata, player["status"]["flags"])
    refresh_opening_reclamation_medals(player, int(faketime()), topic_id=topic_id)
    return story_messages(before, theme, config, topic_id)
