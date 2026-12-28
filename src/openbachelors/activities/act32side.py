"""act32side 水晶箭行动 tactical devices."""
from ..const.filepath import ACTIVITY_TABLE
from ..user.guide import STAGE_STATES
from ..util.const_json_loader import const_json_loader
from .base import SideStoryPlay


# The client gives the unlock stages as CR codes in trapUnlockDesc.
TRAP_STAGES = {"trap_rnfcar": "act32side_03", "trap_ads": "act32side_04", "trap_edd": "act32side_05"}


def refresh(player_data, activity_id, timestamp):
    table = const_json_loader[ACTIVITY_TABLE]
    domain_id = table["basicInfo"][activity_id]["trapDomainId"]
    config = table["activityTraps"][domain_id]
    domains = player_data["templateTrap"]["domains"]
    if domain_id not in domains:
        domains[domain_id] = {"traps": {}, "squad": []}
    domain = domains[domain_id]
    traps = domain["traps"]
    stages = player_data["dungeon"]["stages"]
    # Opening profiles inherit all three devices and an oversized squad from the template.
    for key, stage in TRAP_STAGES.items():
        if key in config["templateTraps"] and stage in stages and stages[stage]["state"] >= STAGE_STATES["PASS"]:
            if key not in traps:
                traps[key] = {"count": 1}
        elif key in traps:
            del traps[key]
    squad = domain["squad"].copy()
    selected = [key for key in squad if key in traps][:config["trapConstData"]["trapMaximum"]]
    if selected != squad:
        domain["squad"] = selected


ENTRY = SideStoryPlay(id="act32side", refresh=refresh)
