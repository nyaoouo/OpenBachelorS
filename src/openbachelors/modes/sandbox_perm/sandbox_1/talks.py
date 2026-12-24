from ....util.helper import client_bool


_PHASES = {1: "BEFORE", 2: "REACT", 3: "AFTER"}


def read_talks(detail, output):
    """Return the NPC talks of a battle report as (npc id, phase, choices, finished)."""
    npcs, dialogs = detail["npcData"], detail["dialogData"]
    talks = []
    for row in output.get("npcOutput") or ():
        npc, phase = row.get("npcId"), _PHASES.get(row.get("dialogue"))
        if npc not in npcs or phase not in npcs[npc]["dialogIds"]:
            continue
        # The client writes a choice as "<avgId>-1.2" and the opened dialog itself as "<avgId>".
        prefix = dialogs[npcs[npc]["dialogIds"][phase]]["avgId"] + "-"
        choices = [key[len(prefix):] for key in row.get("choice") or () if key.startswith(prefix)]
        talks.append((npc, phase, choices, client_bool(row.get("isFinished")) is True))
    return talks
