"""Photos, live endings and mission order for act4fun."""
from ..const.filepath import ACTIVITY_TABLE
from ..util import run_random as random
from ..util.const_json_loader import const_json_loader


RULES = "data/act4fun_rules.json"


def _config():
    return const_json_loader[ACTIVITY_TABLE]["actFunData"]["act4FunData"]


def make_materials(stage_id: str, counters: dict) -> list[dict]:
    if not isinstance(counters, dict):
        return []

    def count(event):
        value = counters.get(f"SIMPLE,{event},MATERIAL")
        return value if type(value) is int and value > 0 else 0

    data = _config()
    photos = []
    normal = next((key for key, row in data["normalMatDict"] if row["stageId"] == stage_id), None)
    if normal and (amount := count("normal_event")):
        weights = {int(key): weight for key, weight in const_json_loader[RULES]["normalWeights"]}
        for addon in random.choices(list(weights), weights=list(weights.values()), k=amount):
            photos.append({
                "instId": len(photos) + 1, "materialId": normal, "materialType": 0,
                "normalEffect": {"sign": int(addon < 0), "addon": addon},
            })
    for key, row in data["spMatDict"]:
        if row["stageId"] == stage_id and count(row["spLiveEveId"]):
            photos.append({"instId": len(photos) + 1, "materialId": key, "materialType": 1})
    return photos


def _photo_effect(data, photo):
    key = photo["materialId"]
    rows = data["normalMatDict"] if photo["materialType"] == 0 else data["spMatDict"]
    if key not in rows or rows[key]["stageId"] == data["constant"]["studyStageId"]:
        return None
    if photo["materialType"] == 0:
        normal = photo["normalEffect"]
        sign = "NEG" if normal["sign"] else "POS"
        axis = rows[key]["effectInfos"][sign]["valueId"]
        return {axis: normal["addon"]}
    effect = rows[key]["valueEffectId"]
    return data["valueEffectInfoDict"][effect]["effectParams"].copy()


def resolve_ending(materials: list[dict], process: list[dict]) -> str | None:
    data = _config()
    rules = data["constant"]
    turns = rules["liveTurnUpperLimit"]
    if len(materials) < rules["liveMatAmtLowerLimit"] or not process or len(process) > turns:
        return None
    remaining = {item["instId"]: item for item in materials}
    axes = const_json_loader[RULES]["limitOrder"].copy()
    totals = dict.fromkeys(axes, 0)
    for turn, step in enumerate(process, 1):
        photo = remaining.pop(step.get("instId"), None)
        if photo is None or (effect := _photo_effect(data, photo)) is None:
            return None
        for axis, value in effect.items():
            totals[axis] += value
        # Chat clicks may be omitted. Eight shifts of 100 cannot change a crossing on the 10000 grid.
        for axis in axes:
            if abs(totals[axis]) >= rules["liveValueAbsLimit"]:
                if turn != len(process):
                    return None
                field = "highEndingId" if totals[axis] > 0 else "lowEndingId"
                return data["liveValueInfoDict"][axis][field]
    if len(process) == turns:
        return next(key for key, row in data["endingDict"] if row["isGoodEnding"])
    return None


def claimable(missions: dict) -> str | None:
    rule = const_json_loader[RULES]["claim"]
    rows = _config()["missionDatas"]
    ready = [key for key, state in missions.items() if key in rows and state["finished"] and not state["hasRecv"]]
    if not ready:
        return None
    ready.sort(key=lambda key: int(rows[key][rule["orderBy"]]))
    first, = ready[:rule["count"]]
    return first
