"""rogue_6 沉沦者的黑流树海: keep unreviewed expansion rows out of runs."""
from functools import lru_cache

from ....util.const_json_loader import ConstJson, const_json_loader


SUPPORT = "data/blackflow_support.json"
LABELS = {"bandRef": "分队", "stages": "关卡", "endings": "结局", "difficulties": "难度"}


@lru_cache(maxsize=1)
def run_catalog(table):
    detail = table["details"]["rogue_6"]
    known = {key: set(values) for key, values in const_json_loader[SUPPORT].copy().items()}
    data = detail.json_obj
    issues = []
    for key, label in LABELS.items():
        if key == "difficulties":
            ids = {f"{row['modeDifficulty']}:{row['grade']}" for row in data[key]}
            ids.update(f"{row['modeId']}:{row['modeGrade']}" for row in data["init"])
        else:
            ids = set(data[key])
            if key == "bandRef":
                ids.update(band for row in data["init"] for band in row["initialBandRelic"])
        if extra := ids - known[key]:
            issues.append({"id": f"rlv2-catalog:rogue_6:{key}", "state": "off",
                           "reason": f"黑流树海以下{label}尚未适配，本地探索不使用：{'、'.join(sorted(extra))}。"})
    if not issues:
        return detail, issues

    # Keep all current values and their order, including changes to supported rows.
    usable = data.copy()
    for key in ("bandRef", "stages", "endings"):
        usable[key] = {k: v for k, v in data[key].items() if k in known[key]}
    usable["difficulties"] = [
        row for row in data["difficulties"] if f"{row['modeDifficulty']}:{row['grade']}" in known["difficulties"]
    ]
    usable["init"] = [
        {**row, "initialBandRelic": [band for band in row["initialBandRelic"] if band in known["bandRef"]]}
        for row in data["init"] if f"{row['modeId']}:{row['modeGrade']}" in known["difficulties"]
    ]
    return ConstJson(usable), issues
