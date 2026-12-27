"""The draw of relics from a pool of mixed rarities."""
import re
from functools import cache

from ...const.filepath import CHARACTER_TABLE, ROGUELIKE_TOPIC_TABLE
from ...util.const_json_loader import const_json_loader
from ...util.run_random import weighted_sample
from ..run_economy import economy
from .recruit import ALL_PROFESSIONS


CLASSES = frozenset(name.lower() for name in ALL_PROFESSIONS)


@cache
def _classes_of_branches():
    return {row["subProfessionId"]: row["profession"].lower() for _, row in const_json_loader[CHARACTER_TABLE]}


@cache
def relic_classes(item_id):
    """The operator classes a relic is for, as the texts of its buffs name them; none for one which serves all."""
    details, found = const_json_loader[ROGUELIKE_TOPIC_TABLE]["details"], set()
    theme_id = "_".join(item_id.split("_")[:2])
    if theme_id not in details or item_id not in details[theme_id]["relics"]:
        return frozenset()
    for _, buff in details[theme_id]["relics"][item_id]["buffs"]:
        for _, row in buff["blackboard"]:
            # `type` names a system of the client, such as SPECIAL_ZONE.
            words = re.findall("[a-z]+", row["valueStr"].lower()) if row["valueStr"] and row["key"] != "type" else ()
            if row["key"] == "selector.sub_profession":
                words = [_classes_of_branches().get(word) for word in words]
            named = CLASSES.intersection(words)
            if named != CLASSES:
                found |= named
    return frozenset(found)


@cache
def relic_gains(item_id):
    """The resources a relic gives at once, such as gold or hp."""
    details, theme_id = const_json_loader[ROGUELIKE_TOPIC_TABLE]["details"], "_".join(item_id.split("_")[:2])
    if theme_id not in details or item_id not in details[theme_id]["relics"]:
        return frozenset()
    theme = details[theme_id]
    return frozenset(
        theme["items"][row["valueStr"]]["type"].lower()
        for _, buff in theme["relics"][item_id]["buffs"] if buff["key"] == "immediate_reward"
        for _, row in buff["blackboard"] if row["key"] == "id" and row["valueStr"] in theme["items"]
    )


def _take(rng, pool, favoured):
    """Take one relic out of the pool, evenly but for those of a favoured class or resource."""
    weights = [
        max((favoured[name] for name in relic_classes(relic[0]) | relic_gains(relic[0]) if name in favoured), default=1)
        for relic in pool
    ] if favoured else ()
    if any(weights):
        return pool.pop(rng.choices(range(len(pool)), weights)[0])
    return pool.pop(rng.randrange(len(pool)))


def draw_relics(rng, relics, count=1, weights=None) -> list:
    """Up to `count` different entries of `relics`, (id, rarity) pairs; without weights evenly over the pool."""
    if not relics or count <= 0:
        return []
    favoured = economy("relic.favoured_weights")
    if not weights:
        if not favoured:
            return rng.sample(relics, min(count, len(relics)))
        pool = list(relics)
        return [_take(rng, pool, favoured) for _ in range(min(count, len(pool)))]
    pools = {}
    for relic in relics:
        pools.setdefault(relic[1], []).append(relic)
    picked = []
    while pools and len(picked) < count:
        # Any rarity serves once the wanted ones are used up.
        wanted = {key: weights[key] for key in pools if weights.get(key, 0) > 0} or dict.fromkeys(pools, 1)
        rarity = weighted_sample(rng, wanted)[0]
        picked.append(_take(rng, pools[rarity], favoured))
        if not pools[rarity]:
            del pools[rarity]
    return picked
