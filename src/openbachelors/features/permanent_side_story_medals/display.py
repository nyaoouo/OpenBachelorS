import re

from ...medals.battle_rules import supported_medals
from . import mechanics
from .catalog import permanent_medal_catalog
from .progress import stage_clear_rules


def shown_medals(phases):
    """The ids of a suite's medals to show with their real conditions, beside its stage-reward medals."""
    suite = permanent_medal_catalog()[phases.retro_id]
    rewards = {medal_id for row in phases.rows for medal_id in row.granted_ids}
    shown = supported_medals(suite) | {rule["medalId"] for rule in stage_clear_rules(suite)}
    judged = mechanics.templates()
    shown |= {rule["medalId"] for rule in suite.medals if rule["template"] in judged}
    shown -= {
        rule["medalId"] for rule in suite.medals
        if rule["originMedal"] and rule["originMedal"] not in shown | rewards
    }
    shown |= {
        rule["medalId"] for rule in suite.medals
        if rule["template"] is None and rule["preMedalIdList"]
        and {medal_id for _, medal_id in rule["preMedalIdList"]} <= shown | rewards
    }
    return shown - rewards


def permanent_text(official, retro_name):
    """The official getMethod with an opening that names the event period made permanent; a total has none (None)."""
    opening = rf"^在?(?:{re.escape(retro_name)})?活动(?:期间内?|中(?!的))[，,]?"
    return official and re.sub(opening, lambda _: f"在『{retro_name}』常驻版中，", official)
