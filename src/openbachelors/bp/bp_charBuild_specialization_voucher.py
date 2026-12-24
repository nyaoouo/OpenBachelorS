from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from ..const.filepath import RES_EXCEL_DIRPATH
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..building.facilities import TRAINING, active_skill_definition
from ..char_build.upgrade import meets_phase_level
from ..depot.item_use import ItemUseError, consume_opening_consumable
from ..mission.missions import record_opening_mission_progress
from ..util.player_data import player_data_decorator
from .bp_charBuild import get_owned_operator, opening_growth_error


router = APIRouter()
SPECIAL_OPERATOR_TABLE = RES_EXCEL_DIRPATH + "special_operator_table.json"
SPECIALIZATION_VOUCHER_RARITIES = {
    "voucher_skill_specialLevelMax_4": "TIER_4",
    "voucher_skill_specialLevelMax_5": "TIER_5",
    "voucher_skill_specialLevelMax_6": "TIER_6",
}
MAX_SPECIALIZATION = 3


def _specialization_target(player_data, char_inst_id, skill_index, rarity):
    char = get_owned_operator(player_data, char_inst_id)
    if char is None:
        raise ItemUseError("operator_not_owned")

    node, definition = active_skill_definition(char)
    if (
        definition["rarity"] != rarity
        or definition["isNotObtainable"]
        or char["mainSkillLvl"] < 7
        or (
            SPECIAL_OPERATOR_TABLE in const_json_loader
            and char["charId"] in const_json_loader[SPECIAL_OPERATOR_TABLE]["operatorBasicData"]
        )
    ):
        raise ItemUseError("operator_specialization_voucher_ineligible")

    skills = node["skills"].copy()
    definitions = definition["skills"]
    if not definitions or not 0 <= skill_index < min(len(skills), len(definitions)):
        raise ItemUseError("invalid_specialization_skill")
    skill = skills[skill_index]
    skill_definition = definitions[skill_index]
    conditions = skill_definition["levelUpCostCond"]
    if (
        skill["skillId"] != skill_definition["skillId"]
        or not skill["unlock"]
        or not conditions
        or len(conditions) < MAX_SPECIALIZATION
        or not meets_phase_level(char, conditions[MAX_SPECIALIZATION - 1]["unlockCond"])
    ):
        raise ItemUseError("operator_specialization_voucher_ineligible")
    if skill["specializeLevel"] >= MAX_SPECIALIZATION:
        raise ItemUseError("skill_specialization_cap")

    form = char["currentTmpl"] if "currentTmpl" in char else None
    pending = player_data.extra_save.save_obj.get(TRAINING, {})
    # Even finished training can still increase the rank when the player claims it.
    if any(
        str(training["trainee"]) == str(char_inst_id)
        and (training["form"] or None) == (form or None)
        and training["skillIndex"] == skill_index
        for training in pending.values()
    ):
        raise ItemUseError("skill_specialization_training_pending")
    return node, skills


@router.post("/charBuild/upgradeSpecializedSkillUseItem")
@player_data_decorator
async def charBuild_upgradeSpecializedSkillUseItem(player_data, request: Request):
    if not player_data.is_opening:
        return JSONResponse({"detail": "Not Found"}, status_code=404)

    payload = await request.json()
    if (
        not isinstance(payload, dict)
        or not isinstance(payload.get("itemId"), str)
        or payload["itemId"] not in SPECIALIZATION_VOUCHER_RARITIES
        or type(payload.get("charInsId")) is not int
        or type(payload.get("skillIndex")) is not int
        or type(payload.get("itemInsId")) is not int
    ):
        return opening_growth_error("invalid_specialization_voucher")

    item_id = payload["itemId"]
    skill_index = payload["skillIndex"]
    try:
        node, skills = _specialization_target(
            player_data, payload["charInsId"], skill_index, SPECIALIZATION_VOUCHER_RARITIES[item_id]
        )
        consume_opening_consumable(player_data, item_id, payload["itemInsId"], 1, int(faketime()))
    except ItemUseError as error:
        return opening_growth_error(str(error))

    skills[skill_index]["specializeLevel"] = MAX_SPECIALIZATION
    node["skills"] = skills
    record_opening_mission_progress(player_data, "UpgradeSpecialization")
    return {}
