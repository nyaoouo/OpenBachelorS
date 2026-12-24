"""rogue_6 沉沦者的黑流树海: month squads and month tasks."""
from ..base import Monthly
from ..month_mission import specific_enemy_kills
from ..progress import opening_roguelike_grade_available
from .residents import BLACKFLOW_RESIDENTS, RESIDENT_MIN_GRADE, RESIDENT_STRONGHOLD_CLEAR


INCIDENT_TASK = "rogue_6_task_15"
BOSS_KILL_TASK = "rogue_6_task_20"
RESIDENT_TASK = "rogue_6_task_21"
ACTIVE_TOOL_TASK = "rogue_6_task_17"


def _any_row(row):
    return True


def _task_open(row, progress, route_tasks):
    if row["id"] == INCIDENT_TASK:
        # Blackflow incidents start on the first difficulty with weather.
        grade = 2
    elif row["id"] == RESIDENT_TASK:
        grade = RESIDENT_MIN_GRADE
    else:
        return True
    return (
        route_tasks and "collect" in progress and "modeGrade" in progress["collect"]
        and opening_roguelike_grade_available(progress, "NORMAL", grade)
    )


def _task_counted(task_id, game, progress, run_progress):
    return (
        (task_id != INCIDENT_TASK or game["modeGrade"] >= 2)
        and (task_id != RESIDENT_TASK or BLACKFLOW_RESIDENTS in run_progress)
        and (task_id != ACTIVE_TOOL_TASK or game["mode"] == "NORMAL")
    )


def _task_started(player_data, board):
    if not any(slot["mission"]["tmpl"] == "AccelerateLevel" for slot in board["list"]):
        return {}
    return {"startLevel": player_data["rlv2"]["current"]["player"]["property"]["level"]}


def _task_count(row, facts, detail):
    template = row["template"]
    if template == "KillCerternEnemy":
        # Only the catalogue's stages count, and for the boss task only its boss stages.
        stages, boss_only = detail["stages"], row["id"] == BOSS_KILL_TASK
        return specific_enemy_kills(
            row, facts, lambda stage_id: stage_id in stages and (not boss_only or stages[stage_id]["isBoss"] == 1),
        )
    if template == "BuyItemInStore":
        # The two merchant types share shop_purchase with EMPLOY operator hires.
        items = detail["items"]
        return sum(
            fact["count"] for fact in facts if fact["kind"] == "shop_purchase"
            and fact["itemId"] in items and items[fact["itemId"]]["type"] != "CHARACTER"
        )
    if template == "PassNodeType":
        if row["id"] == RESIDENT_TASK:
            return len({
                (fact["zoneIndex"], fact["nodeId"]) for fact in facts
                if fact["kind"] == RESIDENT_STRONGHOLD_CLEAR
            })
        node_type = row["paramList"][1]
        if node_type in ("EMPLOY", "INCIDENT"):
            return len({
                (fact["zoneIndex"], fact["nodeId"]) for fact in facts
                if fact["kind"] == "node_enter" and fact["nodeType"] == node_type
            })
    if template == "GainCharacter":
        # Zone-entry grants share the hire fact without using an EMPLOY node.
        return sum(fact["kind"] == "recruit" and not fact["isUpgrade"] for fact in facts) + sum(
            fact["kind"] == "employ_hire" and fact.get("source") != "zone_into_reward" for fact in facts
        )
    return None


MONTHLY = Monthly(
    squad_relics=("legacy_21", "fight_25", "legacy_79", "hand_5", "fight_1", "legacy_56"),
    route_tasks={
        **dict.fromkeys((
            "AccelerateCharacter", "UseGold", "AccelerateLevel", "FreeGainCharacter", "CntBattlePawn",
            "PerfectBattle", "GrowSeed", "HelpfulGainCharacter", "KillCerternEnemy", "MoveByScrap",
        ), _any_row),
        "PassBattleStage": lambda row: row["id"] == "rogue_6_task_29",
        "SoldItemInStore": lambda row: row["id"] == "rogue_6_task_14" and row["paramList"][1] == "SCRAP",
        "GainItem": lambda row: row["paramList"][1] == "ACTIVE_TOOL",
        "PassNodeType": lambda row: (
            row["paramList"][1] in ("EMPLOY", "INCIDENT")
            or (row["id"] == RESIDENT_TASK and row["paramList"][1] == "BATTLE_SAVAGE")
        ),
    },
    route_tasks_open=lambda detail, progress: True,
    task_open=_task_open,
    task_counted=_task_counted,
    task_started=_task_started,
    task_count=_task_count,
)
