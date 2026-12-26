"""rogue_2 水月与深蓝之树: 启示 (squadBuffData), held in buff.squadBuff as a list of ids."""
from ....util.run_random import Random, sample
from ...run_economy import economy
from ..game import RUN_PROGRESS, roguelike_theme, record_roguelike_fact
from ..items import available_run_relics
from ..relic_draw import draw_relics


# The "+" forms of the table belong to investigations 5 to 8.
VIRTUES = tuple(f"rogue_2_virtue_{number}" for number in range(1, 8))
# The effects of a 启示 which act in battle.
BATTLE_EFFECTS = ("global_buff_normal", "char_ability_new", "char_attribute_add")


def virtue_ids(current):
    """The 启示 of a run; an earlier build saved each as {"buffId": id}."""
    return [held if isinstance(held, str) else held["buffId"] for _, held in current["buff"]["squadBuff"]]


def repair_virtues(manager):
    """Login: the client reads squadBuff as a list of ids."""
    current = manager.player_data["rlv2"]["current"]
    if any(not isinstance(held, str) for _, held in current["buff"]["squadBuff"]):
        current["buff"]["squadBuff"] = virtue_ids(current)


def draw_virtue(current, theme):
    """One 启示 the run does not hold; the table names the one given when it holds all."""
    owned = virtue_ids(current)
    choices = [key for key in VIRTUES if key not in owned]
    return sample(choices, 1) if choices else [theme["gameConst"]["overflowUsageSquadBuff"]]


def _amounts(theme, virtue_id, key):
    return [
        int(row["value"])
        for _, buff in theme["squadBuffData"][virtue_id]["buffs"] if buff["key"] == key
        for _, row in buff["blackboard"] if row["key"] == "count"
    ]


def draw_virtue_relics(theme, current, virtue_id, seed):
    """The relics a 启示 hands over when it is gained."""
    count = sum(_amounts(theme, virtue_id, "immediate_reward"))
    if not count:
        return []
    pool = available_run_relics(
        theme, current["inventory"], troop=current["troop"], grade=current["game"]["modeGrade"],
    )
    rng = Random(f"{seed}:virtue-relic:{current['player']['cursor']['zone']}")
    return [item_id for item_id, _ in draw_relics(rng, pool, count, economy("free.relic_rarity"))]


def gain_virtue(route, current, virtue_id):
    """Take a 启示, and the relics it hands over at once."""
    theme = roguelike_theme(route.theme_id)
    owned = virtue_ids(current)
    if virtue_id not in owned:
        current["buff"]["squadBuff"] = [*owned, virtue_id]
    seed = route.player_data.extra_save.save_obj[RUN_PROGRESS]["map_seed"]
    picked = draw_virtue_relics(theme, current, virtue_id, seed)
    if not picked:
        return
    for item_id in picked:
        route.add_run_relic(item_id)
        record_roguelike_fact(route.player_data, "item_gain", itemId=item_id, count=1, source="dice")
    route.response.setdefault("pushMessage", []).append({"path": "rlv2GotRandRelic", "payload": {"idList": picked}})


def virtue_battle_buffs(current, theme):
    return [
        buff.copy()
        for virtue_id in virtue_ids(current)
        for _, buff in theme["squadBuffData"][virtue_id]["buffs"] if buff["key"] in BATTLE_EFFECTS
    ]


def virtue_battle_terms(current, theme):
    """What a 启示 adds to the pay of the next won battle, after which it is gone."""
    owned = virtue_ids(current)
    once = {
        virtue_id: sum(amounts)
        for virtue_id in owned if (amounts := _amounts(theme, virtue_id, "battle_extra_exp"))
    }
    if not once:
        return {}
    current["buff"]["squadBuff"] = [virtue_id for virtue_id in owned if virtue_id not in once]
    gain = sum(once.values())
    return {"prepare_earn": lambda *_: lambda experience, gold: (experience + gain, gold)}
