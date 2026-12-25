from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from ..const.filepath import CHARACTER_TABLE
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from ..char_build.upgrade import promote_opening_operator, update_operator_skills_and_skin
from ..depot.item_use import ItemUseError, consume_opening_consumable
from ..mission.missions import (
    record_opening_mission_progress,
    refresh_opening_missions,
)
from ..util.player_data import player_data_decorator
from ..special_operator import TRAINING_ONLY, is_special_operator
from .bp_charBuild import get_owned_operator, growth_error


router = APIRouter()
LEVEL_MAX_VOUCHER_RARITIES = {
    "voucher_levelmax_4": "TIER_4",
    "voucher_levelmax_5": "TIER_5",
    "voucher_levelmax_6": "TIER_6",
}
ELITE_II_VOUCHER_RARITIES = {
    "voucher_elite_II_4": "TIER_4",
    "voucher_elite_II_5": "TIER_5",
    "voucher_elite_II_6": "TIER_6",
}


def _training_target(player_data, payload, voucher_rarities, char_key, instance_key):
    if (
        not isinstance(payload, dict)
        or not isinstance(payload.get("itemId"), str)
        or payload["itemId"] not in voucher_rarities
        or type(payload.get(char_key)) is not int
        or type(payload.get(instance_key)) is not int
    ):
        raise ItemUseError("invalid_training_voucher")

    char = get_owned_operator(player_data, payload[char_key])
    if char is None:
        raise ItemUseError("operator_not_owned")
    if is_special_operator(char["charId"]):
        raise ItemUseError(TRAINING_ONLY)
    definition = const_json_loader[CHARACTER_TABLE][char["charId"]]
    if definition["rarity"] != voucher_rarities[payload["itemId"]] or len(definition["phases"]) <= 2:
        raise ItemUseError("operator_training_voucher_ineligible")
    return char, payload[instance_key], definition["phases"][2]["maxLevel"]


@router.post("/charBuild/upgradeCharLevelMaxUseItem")
@player_data_decorator
async def charBuild_upgradeCharLevelMaxUseItem(player_data, request: Request):
    if not player_data.is_opening:
        return JSONResponse({"detail": "Not Found"}, status_code=404)

    payload = await request.json()
    try:
        char, inst_id, max_level = _training_target(
            player_data, payload, LEVEL_MAX_VOUCHER_RARITIES, "charInsId", "itemInsId"
        )
        if char["evolvePhase"] != 2:
            raise ItemUseError("operator_elite_phase_required")
        if char["level"] >= max_level:
            raise ItemUseError("operator_level_cap")
        consume_opening_consumable(
            player_data, payload["itemId"], inst_id, 1, int(faketime())
        )
    except ItemUseError as error:
        return growth_error(str(error))

    char["level"] = max_level
    char["exp"] = 0
    update_operator_skills_and_skin(char)
    record_opening_mission_progress(player_data, "UpgradeChar")
    return {}


@router.post("/charBuild/evolveCharUseItem")
@player_data_decorator
async def charBuild_evolveCharUseItem(player_data, request: Request):
    if not player_data.is_opening:
        return JSONResponse({"detail": "Not Found"}, status_code=404)

    payload = await request.json()
    try:
        char, inst_id, _ = _training_target(
            player_data, payload, ELITE_II_VOUCHER_RARITIES, "charInstId", "instId"
        )
        if char["evolvePhase"] not in (0, 1):
            raise ItemUseError("invalid_evolve_phase")
        consume_opening_consumable(
            player_data, payload["itemId"], inst_id, 1, int(faketime())
        )
    except ItemUseError as error:
        return growth_error(str(error))

    promote_opening_operator(player_data, char, 2)
    refresh_opening_missions(player_data)
    return {}
