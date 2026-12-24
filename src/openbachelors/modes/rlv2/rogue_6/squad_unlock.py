"""rogue_6 沉沦者的黑流树海: silver seal unlock evidence."""
from re import match

from ..squad_unlock import BAND_PROGRESS
from .rules import BLACKFLOW_RULES, BLACKFLOW_SILVER_SEAL, BLACKFLOW_SILVER_SEAL_UNLOCKED


SILVER_SEAL_CONDITION = r"^在任意时刻拥有不小于(\d+)个可携带干员数$"


def _silver_seal_desc(detail):
    desc = detail["items"][BLACKFLOW_SILVER_SEAL]["unlockCondDesc"]
    return desc if desc and match(SILVER_SEAL_CONDITION, desc) else None


def silver_seal_recorded(extra, detail):
    """Whether an earlier settled run recorded the silver seal's capacity condition."""
    desc = _silver_seal_desc(detail)
    stored = extra[BAND_PROGRESS]["rogue_6"] if BAND_PROGRESS in extra and "rogue_6" in extra[BAND_PROGRESS] else {}
    return desc is not None and desc in stored.get("met", ())


def record_silver_seal(extra, detail, current, met):
    from ..game import RUN_PROGRESS

    desc = _silver_seal_desc(detail)
    run = extra.get(RUN_PROGRESS, {})
    if desc is None or desc in met or BLACKFLOW_SILVER_SEAL_UNLOCKED not in run.get(BLACKFLOW_RULES, {}):
        return
    if current["player"]["property"]["capacity"] >= int(match(SILVER_SEAL_CONDITION, desc).group(1)):
        met.append(desc)
