"""rogue_3 探索者的银凇止境: 险路恶敌 in their second form from 难度12 on."""
from random import Random

from ..game import opening_roguelike_theme


_FEATURE_RELIC = "rogue_3_feature_enroll2_d12"
_ENROLL = "rogue_3_enroll_2"
_MIN_GRADE = 12


def base_form(stage_id):
    return stage_id.removesuffix("_b")


def _rows(theme):
    """Per stage id the forms it may take and their weights, from the table's reroll_stage_id rows."""
    rows = {}
    for _, buff in theme["relics"][_FEATURE_RELIC]["buffs"]:
        if buff["key"] == "reroll_stage_id":
            fields = {field["key"]: field for _, field in buff["blackboard"]}
            rows.setdefault(fields["from"]["valueStr"], []).append(
                (fields["to"]["valueStr"], fields["weight"]["value"])
            )
    return rows


def swap_boss_forms(run, current, zone_index):
    """Draw the form of every boss on a floor of the map; a second call changes nothing."""
    game = current["game"]
    theme = opening_roguelike_theme(run.theme_id)
    if game["modeGrade"] < _MIN_GRADE or game["start"] < theme["enrolls"][_ENROLL]["enrollTime"]:
        return
    rows = _rows(theme)
    seed = run.procedural_seed()
    for _, node in current["map"]["zones"][str(zone_index)]["nodes"]:
        if "stage" in node and node["stage"] in rows:
            stages, weights = zip(*rows[node["stage"]])
            node["stage"] = Random(f"{seed}:boss-form:{zone_index}").choices(stages, weights)[0]
