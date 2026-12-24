import re
from math import gcd

from ..const.filepath import OPENING_STAGE_DROP_CALIBRATION
from ..util.const_json_loader import const_json_loader


HAND_SECTIONS = ("firstClearTokens", "stageGold", "defaultRules")
BAND_NAMES = ("ALMOST", "USUAL", "OFTEN", "SOMETIMES")
_CHANNELS = ("NORMAL", "ADDITIONAL", "SPECIAL")
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def hand_section(name):
    if not isinstance(name, str) or name not in HAND_SECTIONS:
        raise ValueError(f"Unknown hand section: {name}")
    return const_json_loader[OPENING_STAGE_DROP_CALIBRATION][name]


def fixed_gold_row_present(stage):
    """True when the stage pays a fixed GOLD 4001 NORMAL ALWAYS row and has no completeRewards override."""
    drops = stage["stageDropInfo"]
    return bool(drops) and drops["completeRewards"] is None and any(
        drop["type"] == "GOLD" and drop["id"] == "4001"
        and drop["dropType"] == "NORMAL" and drop["occPercent"] == "ALWAYS"
        for _, drop in drops["displayDetailRewards"] or ()
    )


def _object(value, keys, optional=()):
    if not isinstance(value, dict):
        raise ValueError("not an object")
    extra = sorted(map(str, value.keys() - set(keys) - set(optional)))
    missing = sorted(set(keys) - value.keys())
    if extra or missing:
        raise ValueError(f"keys differ (unknown {extra}, missing {missing})")
    return value


def _text(value, what):
    if not isinstance(value, str) or not value:
        raise ValueError(f"{what}: not a non-empty string")


def _integer(value, what, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError(f"{what}: not an int >= {minimum}")


def _date(value, what):
    if not isinstance(value, str) or not _DATE.fullmatch(value):
        raise ValueError(f"{what}: not a YYYY-MM-DD date")


def _number_map(value, what, key_minimum, minimum=0):
    if not isinstance(value, dict):
        raise ValueError(f"{what}: not an object")
    for key, count in value.items():
        if not isinstance(key, str) or not key.isascii() or not key.isdigit() or str(int(key)) != key or int(key) < key_minimum:
            raise ValueError(f"{what}: bad key {key!r}")
        _integer(count, f"{what}[{key}]", minimum)


def _pair(value, what):
    if not isinstance(value, list) or len(value) != 2:
        raise ValueError(f"{what}: not a [num, den] pair")
    num, den = value
    _integer(num, what)
    _integer(den, what, 1)
    if num > den or gcd(num, den) != 1:
        raise ValueError(f"{what}: not a reduced fraction in [0, 1]")


def _common(section):
    _text(section["provenance"], "provenance")
    source = section["source"]
    if isinstance(source, dict):
        if not source:
            raise ValueError("source: empty")
        for key, text in source.items():
            _text(key, "source key")
            _text(text, f"source[{key}]")
    else:
        _text(source, "source")
    if section["retrievedAt"] is not None:
        _date(section["retrievedAt"], "retrievedAt")
    confirmed = section["confirmed"]
    if not isinstance(confirmed, list):
        raise ValueError("confirmed: not a list")
    seen = set()
    for record in confirmed:
        _object(record, ("id", "date", "note"))
        _text(record["id"], "confirmed id")
        _date(record["date"], "confirmed date")
        _text(record["note"], "confirmed note")
        if record["id"] in seen:
            raise ValueError(f"confirmed: duplicate id {record['id']!r}")
        seen.add(record["id"])


def _first_clear_tokens(section):
    _object(section, (
        "provenance", "source", "retrievedAt", "checkedEvents", "skippedEvents", "rule", "inferred",
        "apMismatches", "stages", "confirmed",
    ))
    _common(section)
    if not isinstance(section["checkedEvents"], dict):
        raise ValueError("checkedEvents: not an object")
    for key, event in section["checkedEvents"].items():
        if not isinstance(key, str):
            raise ValueError("checkedEvents: a key is not a string")
        if not isinstance(event, str):
            raise ValueError(f"checkedEvents[{key}]: not a string")
    if not isinstance(section["skippedEvents"], dict):
        raise ValueError("skippedEvents: not an object")
    for key, skipped in section["skippedEvents"].items():
        _object(skipped, ("event", "reason"))
        if not isinstance(skipped["event"], str) or not isinstance(skipped["reason"], str):
            raise ValueError(f"skippedEvents[{key}]: not strings")
    rule = _object(section["rule"], ("byApCost", "perAp", "raidPerAp", "bigEvent", "zeroAp", "miniStory"))
    _number_map(rule["byApCost"], "rule.byApCost", 1)
    _integer(rule["perAp"], "rule.perAp")
    _integer(rule["raidPerAp"], "rule.raidPerAp")
    big = _object(rule["bigEvent"], ("minNormalStages", "minSStages", "ladder", "afterLadder"))
    _integer(big["minNormalStages"], "bigEvent.minNormalStages", 1)
    _integer(big["minSStages"], "bigEvent.minSStages")
    if not isinstance(big["ladder"], list) or not big["ladder"]:
        raise ValueError("bigEvent.ladder: not a non-empty list")
    for count in big["ladder"]:
        _integer(count, "bigEvent.ladder")
    _integer(big["afterLadder"], "bigEvent.afterLadder")
    mini = _object(rule["miniStory"], ("byApCost",))
    _number_map(mini["byApCost"], "miniStory.byApCost", 1)
    zero = _object(rule["zeroAp"], ("MO", "pBase", "pStep", "other"))
    for key, count in zero.items():
        _integer(count, f"zeroAp.{key}")
    if not isinstance(section["inferred"], dict):
        raise ValueError("inferred: not an object")
    for key, stage_ids in section["inferred"].items():
        if not isinstance(key, str) or not isinstance(stage_ids, list) or not all(isinstance(x, str) for x in stage_ids):
            raise ValueError(f"inferred[{key}]: not a list of strings")
    if not isinstance(section["apMismatches"], dict):
        raise ValueError("apMismatches: not an object")
    for key, mismatch in section["apMismatches"].items():
        _object(mismatch, ("code", "prtsAp", "clientAp"))
        if not isinstance(mismatch["code"], str):
            raise ValueError(f"apMismatches[{key}]: code is not a string")
        if type(mismatch["prtsAp"]) is not int or type(mismatch["clientAp"]) is not int:
            raise ValueError(f"apMismatches[{key}]: AP is not an int")
    if not isinstance(section["stages"], dict):
        raise ValueError("stages: not an object")
    for stage_id, entry in section["stages"].items():
        _text(stage_id, "stages key")
        _object(entry, ("code", "count", "event"))
        if not isinstance(entry["code"], str) or not isinstance(entry["event"], str):
            raise ValueError(f"stages[{stage_id}]: code or event is not a string")
        _integer(entry["count"], f"stages[{stage_id}].count", 1)


def _stage_gold(section):
    _object(section, ("provenance", "source", "retrievedAt", "rule", "stages", "confirmed"))
    _common(section)
    rule = _object(section["rule"], ("byApCost", "goldGainBonus"))
    _number_map(rule["byApCost"], "rule.byApCost", 1)
    _number_map(rule["goldGainBonus"], "rule.goldGainBonus", 0)
    if not isinstance(section["stages"], dict):
        raise ValueError("stages: not an object")
    for stage_id, entry in section["stages"].items():
        _text(stage_id, "stages key")
        _object(entry, ("code", "total"), ("zoneId",))
        if not isinstance(entry["code"], str):
            raise ValueError(f"stages[{stage_id}].code: not a string")
        _integer(entry["total"], f"stages[{stage_id}].total", 1)
        if "zoneId" in entry and not isinstance(entry["zoneId"], str):
            raise ValueError(f"stages[{stage_id}].zoneId: not a string")


def _default_rules(section):
    _object(section, (
        "provenance", "source", "retrievedAt", "bandChance", "sometimesByChannel", "repeatTokensPerAp", "confirmed",
    ))
    _common(section)
    bands = _object(section["bandChance"], BAND_NAMES)
    for band, pair in bands.items():
        _pair(pair, f"bandChance[{band}]")
    channels = section["sometimesByChannel"]
    if not isinstance(channels, dict) or not channels.keys() <= set(_CHANNELS):
        raise ValueError("sometimesByChannel: unknown channel")
    for channel, pair in channels.items():
        _pair(pair, f"sometimesByChannel[{channel}]")
    _integer(section["repeatTokensPerAp"], "repeatTokensPerAp")


_CHECKS = {"firstClearTokens": _first_clear_tokens, "stageGold": _stage_gold, "defaultRules": _default_rules}


def validate_hand_sections(table):
    if not isinstance(table, dict):
        raise ValueError("table: not an object")
    for name in HAND_SECTIONS:
        if name not in table:
            raise ValueError(f"{name}: missing")
        try:
            _CHECKS[name](table[name])
        except ValueError as error:
            raise ValueError(f"{name}: {error}") from None
        except (KeyError, TypeError, AttributeError, OverflowError) as error:
            raise ValueError(f"{name}: malformed ({type(error).__name__}: {error})") from error
