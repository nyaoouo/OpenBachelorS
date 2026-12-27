"""rogue_6 沉沦者的黑流树海: life-game talents and squad payouts."""
from ..meta import _talent_config, _theme_config, roguelike_talent_ids
from ..progress import ordinary_map
from ..squads import squad_buff_fields
from .rules import BLACKFLOW_RULES


BLACKFLOW_LIFE_GAME = "blackflowLifeGame"
BLACKFLOW_WINGS = "rogue_6_outbuff_37"
BLACKFLOW_BEAK = "rogue_6_outbuff_33"
BLACKFLOW_EYE = "rogue_6_outbuff_9"
BLACKFLOW_FOREHEAD = "rogue_6_outbuff_11"
BLACKFLOW_SPINE = "rogue_6_outbuff_10"
BLACKFLOW_TONGUE = "rogue_6_outbuff_60"
BLACKFLOW_BLOOD = "rogue_6_outbuff_31"
BLOOD_LIFE = 3


def life_game_snapshot(player_data, game):
    talents = roguelike_talent_ids(player_data, "rogue_6", game)
    return [
        node_id for node_id, node in _talent_config("rogue_6")["developments"]
        if node_id in talents and node["nodeType"] in ("KEY", "DIFFICULTY")
    ]


def has_life_game_node(progress, node_id):
    return node_id in progress.get(BLACKFLOW_LIFE_GAME, ())


def extra_shop_slots(run):
    return 2 if has_life_game_node(run, "rogue_6_difficulty_2") else 0


def rest_life(run):
    """The life regained on entering 安全的角落."""
    return BLOOD_LIFE if has_life_game_node(run, BLACKFLOW_BLOOD) else 0


def starting_seeds(run):
    return sum(
        has_life_game_node(run, node)
        for node in ("rogue_6_outbuff_25", "rogue_6_outbuff_35")
    )


def apply_zone_change(current, run, previous_zone, *, via_exit):
    if BLACKFLOW_RULES not in run or not ordinary_map(current["game"]):
        return
    rules = run[BLACKFLOW_RULES]
    player = current["player"]
    destination = player["cursor"]["zone"]
    if destination == previous_zone or destination in rules.get("enteredZones", ()):
        return
    rules.setdefault("enteredZones", []).append(destination)
    prop = player["property"]
    if current["game"]["modeGrade"] >= 9:
        # zone_into_cost_ratio is 0.1. Round the cost down like other local Blackflow ingot adjustments.
        prop["gold"] -= prop["gold"] // 10
    if via_exit and has_life_game_node(run, "rogue_6_difficulty_3"):
        from ..items import apply_run_resource

        apply_run_resource(prop, "HPMAX", 2)


def apply_squad_battle_reward(current, run, earn):
    if BLACKFLOW_RULES not in run:
        return
    theme = _theme_config("rogue_6")
    prop = current["player"]["property"]
    for fields in squad_buff_fields(theme, current, "battle_extra_reward"):
        if fields["id"]["valueStr"] == "rogue_6_hp":
            hp = prop["hp"]
            healed = min(int(fields["count"]["value"]), max(0, hp["max"] - hp["current"]))
            hp["current"] += healed
            earn["hp"] += healed
    for fields in squad_buff_fields(theme, current, "battle_extra_drop"):
        if fields["id"]["valueStr"] == "rogue_6_shield" and prop["shield"] < fields["has_less"]["value"]:
            gained = int(fields["count"]["value"])
            prop["shield"] += gained
            earn["shield"] += gained
