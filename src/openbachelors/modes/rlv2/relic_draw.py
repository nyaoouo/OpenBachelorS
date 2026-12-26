"""The draw of relics from a pool of mixed rarities."""
from ...util.run_random import weighted_sample


def draw_relics(rng, relics, count=1, weights=None) -> list:
    """Up to `count` different entries of `relics`, (id, rarity) pairs; without weights evenly over the pool."""
    if not relics or count <= 0:
        return []
    if not weights:
        return rng.sample(relics, min(count, len(relics)))
    pools = {}
    for relic in relics:
        pools.setdefault(relic[1], []).append(relic)
    picked = []
    while pools and len(picked) < count:
        # Any rarity serves once the wanted ones are used up.
        wanted = {key: weights[key] for key in pools if weights.get(key, 0) > 0} or dict.fromkeys(pools, 1)
        rarity = weighted_sample(rng, wanted)[0]
        picked.append(pools[rarity].pop(rng.randrange(len(pools[rarity]))))
        if not pools[rarity]:
            del pools[rarity]
    return picked
