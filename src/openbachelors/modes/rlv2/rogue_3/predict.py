from . import chaos as collapse


DEFAULT_PREDICT = "rogue_3_feature_predict_1"
PREDICT_PENDING = {"index": "e_20", "type": "PREDICT", "content": {"predict": {}}}


def default_division(theme):
    for _, buff in theme["relics"][DEFAULT_PREDICT]["buffs"]:
        if buff["key"] == "predict_totem_or_chaos":
            return next(int(field["value"]) for _, field in buff["blackboard"] if field["key"] == "division")
    return 3


def roll_foresight(chaos, division, pool, rng):
    """Totem below the division level, else the next paradigm; None when nothing is foreseen."""
    level = chaos["level"]
    if level < division:
        return {"kind": "totem", "itemId": rng.choice(pool)} if pool else None
    if level < collapse.max_level():
        paradigm = chaos["predict"] or collapse.predict_next(list(chaos["chaosList"]), rng)
        return {"kind": "chaos", "itemId": paradigm} if paradigm else None
    return None
