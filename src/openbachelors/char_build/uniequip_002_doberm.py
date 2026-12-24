"""uniequip_002_doberm 军用望远镜: the two module missions of Dobermann (char_130_doberm)."""
from ..const.filepath import UNIEQUIP_TABLE
from ..util.const_json_loader import const_json_loader
from .base import ModuleMissions
from .equipment import add_module_mission_count, battle_member_definition, module_mission_target


LEGACY_DOBERMANN_MISSIONS = ("uniequip_002_doberm_1", "uniequip_002_doberm_2")


def record_dobermann_module_battle(player_data, attempt, squad):
    # This module's two objectives use the deployed operator and the submitted squad.
    char_id = "char_130_doberm"
    if attempt["usedAssist"] or any(
        value != char_id and battle_member_definition(value)["rarity"] != "TIER_3"
        for value in squad.values()
    ):
        return
    total, stage_mission = LEGACY_DOBERMANN_MISSIONS
    missions = const_json_loader[UNIEQUIP_TABLE]["missionList"]
    if total in missions:
        add_module_mission_count(
            player_data, total, attempt["settledBattleTimes"], module_mission_target(missions[total]),
        )
    if attempt["stageId"] == "main_01-12" and attempt["completeState"] == 3:
        add_module_mission_count(player_data, stage_mission, 1, 1)


ENTRY = ModuleMissions(
    id="uniequip_002_doberm", keys=("char_130_doberm",),
    missions=LEGACY_DOBERMANN_MISSIONS, operator_deployed=record_dobermann_module_battle,
)
