from math import isfinite

from ...run_economy import economy, floor_value
from ....util import run_random as random
from ....const.filepath import SANDBOX_TMPL_JSON
from ....util.const_json_loader import const_json_loader
from ....util.helper import client_bool
from .progress import ASSESSMENT_KEY, _record_v2_craft_units, record_v2_decisions, v2_counter
from .race_rewards import select_race_rewards
from .special import reveal_v2_neighbors, side_outcome, side_state, special_error
from ....util.run_random import uuid4


RACE_CLAIMS = "opening_reclamation_v2_race_claims"
RACE_CATCHES = "opening_reclamation_v2_race_catches"
LEGACY_RACE_TOKEN = "opening_reclamation_v2_pre_prize_token"
RACE_ZONE = "z_1_5"
RACES = {
    "nEB55": (4, None), "nACB1": (4, 1), "n06C5": (4, 2), "n36A1": (5, 3),
    "n7EF6": (9, 4), "nEF76": (9, 5), "n8594": (9, 6), "n4BD8": (9, 7),
}


def refresh_v2_racing(theme):
    capacity = floor_value(economy("racing.bag_capacity"), theme["base"]["baseLv"])
    if "racing" not in theme or theme["racing"] is None:
        theme["racing"] = {
            "unlock": False, "token": 0, "bag": {"racer": {}, "cap": capacity},
            "bagTmp": {"racer": {}, "cap": 100},
        }
    racing = theme["racing"]
    if racing["bag"]["cap"] != capacity:
        racing["bag"]["cap"] = capacity
    if racing["unlock"] or "main" not in theme or theme["main"] is None:
        return
    main = theme["main"]
    if "map" not in main or "zone" not in main["map"]:
        return
    zones = main["map"]["zone"]
    if RACE_ZONE in zones and zones[RACE_ZONE]["state"] == 1:
        racing["unlock"] = True


def _racer_name(table):
    names = table["racerNameInfo"]
    return {
        key: random.choice([name for name, row in names if row["nameType"] == kind])
        for key, kind in (("prefix", "PREFIX"), ("suffix", "SUFFIX"))
    }


def _born_talents():
    template = const_json_loader[SANDBOX_TMPL_JSON]["template"]["SANDBOX_V2"]["sandbox_1"]
    return {row["id"]: row["skill"]["born"] for _, row in template["racing"]["bag"]["racer"]}


def _capture_rows(world, reported):
    table = world.detail["racingData"]
    source = table["enemyItemMap"]
    items = {row["itemId"]: row for _, row in table["racerBasicInfo"]}
    for item, count in reported.items():
        item = source[item] if item in source else item
        if item in items and type(count) is int and count > 0:
            yield items[item], count


def racing_catches(world):
    if RACE_CATCHES in world.extra:
        return world.extra[RACE_CATCHES]
    if "racing" not in world.theme or world.theme["racing"] is None:
        return 0
    racing = world.theme["racing"]
    return sum(len(racing[key]["racer"]) for key in ("bag", "bagTmp") if key in racing)


def capture_racers(world, reported):
    if not isinstance(reported, dict) or not reported:
        return
    racing = world.theme["racing"]
    temporary = racing["bagTmp"]
    racers = temporary["racer"]
    available = temporary["cap"] - len(racers)
    if available <= 0:
        return
    side = side_state(world.extra)
    next_id = max(
        [side.get("next_racer", 1) - 1, *(int(key) for key, _ in racers),
         *(int(key) for key, _ in racing["bag"]["racer"])],
    ) + 1
    born = _born_talents()
    previous = racing_catches(world)
    first = next_id
    for row, count in _capture_rows(world, reported):
        for _ in range(min(count, available)):
            racers[str(next_id)] = {
                "inst": next_id, "id": row["racerId"], "level": 3,
                "attrib": row["attributeMaxValue"].copy(),
                "skill": {"born": born.get(row["racerId"]), "learned": None},
                "name": None, "mark": False, "medal": [],
            }
            next_id += 1
            available -= 1
    if next_id > first:
        world.extra[RACE_CATCHES] = previous + next_id - first
        # Runs of older versions counted only in the run itself.
        earlier = 0 if v2_counter(world, "slugs") else previous
        _record_v2_craft_units(world, "slugs", earlier + next_id - first)
        side["next_racer"] = next_id


def _racing_error(world):
    error = world._require_day_transition()
    if error:
        return error
    if not world.theme["racing"]["unlock"]:
        return special_error("Reclamation racing is locked")


def _inst_key(value):
    return str(value) if type(value) is int or isinstance(value, str) else ""


def register_racer(world, request):
    error = _racing_error(world)
    if error:
        return error
    racing = world.theme["racing"]
    temporary = racing["bagTmp"]["racer"]
    saved = racing["bag"]["racer"]
    key = _inst_key(request.get("instId"))
    if key in saved:
        return {"name": saved[key]["name"].copy()}
    if key not in temporary:
        return special_error("Unknown captured racer")
    if len(saved) >= racing["bag"]["cap"]:
        return special_error("Reclamation racing box is full")
    racer = temporary[key].copy()
    name = _racer_name(world.detail["racingData"])
    racer["name"] = name
    saved[key] = racer
    del temporary[key]
    return {"name": name}


def release_racers(world, request):
    error = _racing_error(world)
    if error:
        return error
    ids, temporary = request.get("instIds"), client_bool(request.get("tmp"))
    if not isinstance(ids, list) or temporary is None:
        return special_error("Invalid racer release")
    keys = [_inst_key(value) for value in ids]
    if not all(keys):
        return special_error("Invalid racer release")
    racers = world.theme["racing"]["bagTmp" if temporary else "bag"]["racer"]
    world.extra.setdefault(RACE_CATCHES, racing_catches(world))
    for key in dict.fromkeys(keys):
        if key in racers:
            del racers[key]
    return {}


def mark_racer(world, request):
    error = _racing_error(world)
    if error:
        return error
    key = _inst_key(request.get("instId"))
    racers = world.theme["racing"]["bag"]["racer"]
    marked = client_bool(request.get("mark"))
    if key not in racers or marked is None:
        return special_error("Invalid Reclamation racer mark")
    racers[key]["mark"] = marked
    return {"instId": key, "mark": marked}


def learn_racer_talent(world, request):
    error = _racing_error(world)
    if error:
        return error
    key = _inst_key(request.get("instId"))
    racing = world.theme["racing"]
    racers = racing["bag"]["racer"]
    if key not in racers:
        return special_error("Unknown saved racer")
    if racing["token"] < 1:
        return special_error("No learning inducer available")
    skill = racers[key]["skill"]
    catalogue = world.detail["racingData"]["racerTalentInfo"]
    talent = random.choice([
        name for name, entry in catalogue
        if entry["talentType"] == "LEARNED" and name != skill["learned"]
    ])
    skill["learned"] = talent
    racing["token"] -= 1
    return {"instId": key, "talent": talent}


def _talent(talent_id):
    """The blackboard of a learned talent: the client's ability for it by `key`, and the numbers that ability reads."""
    ability, numbers = economy("race.talents").get(talent_id, (None, None))
    if ability is None:
        return None
    pairs = [{"key": "key", "value": 0, "valueStr": ability}]
    return pairs + [{"key": key, "value": value, "valueStr": None} for key, value in numbers.items()]


def _race_response(start):
    # Saves hold talent ids. The enemies of the client have the inborn talents already.
    racers = [
        dict(row, skill={"born": None, "learned": _talent(row["skill"]["learned"])}) for row in start["racers"]
    ]
    return dict(start, racers=racers)


def start_race(world, request):
    node_id, key = request.get("nodeId"), _inst_key(request.get("instId"))
    side = side_state(world.extra)
    attempt = side.get("race")
    if attempt and "finish" not in attempt and (attempt["node"], attempt["racer"]) == (node_id, key):
        return _race_response(attempt["start"])
    error = _racing_error(world)
    if error:
        return error
    nodes = world.theme["main"]["map"]["node"]
    racers = world.theme["racing"]["bag"]["racer"]
    if not isinstance(node_id, str) or node_id not in RACES or node_id not in nodes:
        return special_error("Unknown Reclamation race")
    node = nodes[node_id]
    if node["state"] < 2 or key not in racers:
        return special_error("Reclamation race or racer is unavailable")
    cost = world.detail["stageData"][node["stageId"]]["actionCost"]
    game = world._game()
    if game["ap"] < cost:
        return special_error("Not enough Reclamation Algorithm decisions")
    catalogue = world.detail["racingData"]["racerBasicInfo"]
    count, _ = RACES[node_id]
    opponents = random.choices([race_id for race_id, _ in catalogue], k=count)
    born = _born_talents()
    entries = [
        {"inst": f"rr_{index}", "id": race_id, "attrib": catalogue[race_id]["attributeMaxValue"].copy(),
         "skill": {"born": born.get(race_id), "learned": None}}
        for index, race_id in enumerate(opponents)
    ]
    racer = racers[key]
    names = {row["inst"]: _racer_name(world.detail["racingData"]) for row in entries}
    names[key] = racer["name"].copy()
    entries.append({"inst": key, "id": racer["id"], "attrib": racer["attrib"].copy(), "skill": racer["skill"].copy()})
    random.shuffle(entries)
    payload = {"battleId": str(uuid4()), "myRacer": key, "racers": entries, "extraRunes": []}
    game["ap"] -= cost
    record_v2_decisions(world, cost)
    world.leave_interrupted_battle()
    side["race"] = {
        "id": payload["battleId"], "node": node_id, "racer": key, "day": game["day"],
        "names": names, "start": payload,
    }
    return _race_response(payload)


def _ranks(record, attempt):
    if not isinstance(record, dict):
        return None
    ranks = []
    for row in attempt["start"]["racers"]:
        racer = row["inst"]
        reported = record.get(racer)
        time = reported.get("time") if isinstance(reported, dict) else None
        if type(time) not in (int, float) or not isfinite(time) or (time < 0 and time != -1):
            return None
        ranks.append({"inst": racer, "id": row["id"], "name": attempt["names"][racer], "time": time})
    ranks.sort(key=lambda row: (row["time"] == -1, row["time"]))
    return ranks


def _remember_legacy_tokens(world, tokens):
    snapshots = list(world.checkpoints.get("assessments", {}).values())
    daily = world.checkpoints.get("daily")
    if daily is not None:
        snapshots.append(daily)
    recorded = {
        snapshot["main"]["game"]["day"]: snapshot["racing"]["token"]
        for snapshot in snapshots if "racing" in snapshot and snapshot["racing"] is not None
    }
    for snapshot in snapshots:
        if "racing" not in snapshot:
            day = snapshot["main"]["game"]["day"]
            # Freeze the existing fallback before prizes can change it.
            snapshot.setdefault(LEGACY_RACE_TOKEN, recorded.get(day, tokens))


def _award_race_prizes(world, node_id, place, *, practice, valid_finish):
    from .economy import add_balance, add_food

    claimed = world.extra.get(RACE_CLAIMS, {}).get(node_id, ())
    bundle, claim = select_race_rewards(place, practice=practice, valid_finish=valid_finish, claimed_places=claimed)
    if not bundle:
        return []

    theme = world.theme
    racing = theme["racing"]
    rewards = []
    for item_id, kind, count in bundle:
        if kind == "SLUGITEM":
            _remember_legacy_tokens(world, racing["token"])
            racing["token"] += count
        elif kind == "COIN":
            add_balance(theme["bank"]["coin"], item_id, count)
        elif kind == "FOOD":
            add_food(theme["cook"], item_id, count)
        else:
            add_balance(theme["bag"]["material"], item_id, count)
        rewards.append({"id": item_id, "count": count, "type": kind})
    if claim is not None:
        world.extra.setdefault(RACE_CLAIMS, {}).setdefault(node_id, []).append(claim)
    return rewards


def finish_race(world, request):
    side = side_state(world.extra)
    attempt = side.get("race")
    result = side_outcome(world, request, attempt)
    if result is None:
        return special_error("Invalid or unrecognized Reclamation race")
    if "finish" in attempt:
        return dict(attempt["finish"])
    if world._game() is None or world._game()["day"] != attempt["day"]:
        return special_error("Reclamation race is no longer active")
    racing_data = request.get("racingData")
    times = racing_data.get("record") if isinstance(racing_data, dict) else None
    # Leaving before a racer is in sends no times.
    give_up = result.get("giveUp") == 1 or times == {}
    ranks = [] if give_up else _ranks(times, attempt)
    if ranks is None:
        return special_error("Incomplete Reclamation racing times")
    racer, node_id = attempt["racer"], attempt["node"]
    record = side.setdefault("race_best", {})
    best = record.get(node_id, -1)
    place, mine = next(
        ((place, rank["time"]) for place, rank in enumerate(ranks, start=1) if rank["inst"] == racer),
        (None, -1),
    )
    new_best = mine >= 0 and (best == -1 or mine < best)
    if new_best:
        best = record[node_id] = mine
    medal = None
    if mine >= 0 and any(row["inst"] == racer for row in ranks[:5]):
        stage = world.theme["main"]["stage"]["node"][node_id]
        if stage["state"] < 2:
            days = world.checkpoints["battle_days"]
            days[str(attempt["day"])]["firstNodes"].append(node_id)
            world.extra[ASSESSMENT_KEY] = world.checkpoints
        stage["state"] = 2
        reveal_v2_neighbors(world.theme["main"]["map"], node_id)
    _, medal_index = RACES[node_id]
    if medal_index is not None and not give_up:
        _record_v2_craft_units(world, "races", 1)
        if place == 1 and mine >= 0:
            _record_v2_craft_units(world, "raceWins", 1)
    if mine >= 0 and ranks[0]["inst"] == racer and medal_index is not None:
        medal = f"sandbox_1_racing_medal_{medal_index}"
        winner = world.theme["racing"]["bag"]["racer"][racer]
        medals = winner["medal"].copy()
        if medal not in medals:
            winner["medal"] = [*medals, medal]
    prizes = _award_race_prizes(world, node_id, place, practice=medal_index is None, valid_finish=mine >= 0)
    finished = {
        "giveUp": give_up, "myRacer": racer, "rankList": ranks, "bestTime": best,
        "myMedalId": medal, "isNewBest": new_best, "rewards": prizes,
    }
    attempt["finish"] = finished
    return dict(finished)
