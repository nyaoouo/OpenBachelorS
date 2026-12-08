from fastapi import APIRouter
from fastapi import HTTPException
from fastapi import Request
from fastapi.responses import JSONResponse

from ..util.const_json_loader import const_json_loader
from ..util.helper import client_bool
from ..util.opening_profile_cosmetics import player_owns_opening_cosmetic
from ..util.player_data import player_data_decorator

router = APIRouter()

_PRESET_COSMETICS = {"background": "HOME_BACKGROUND", "homeTheme": "HOME_THEME"}
_SECRETARY_FIELDS = {"profile", "profileInst", "profileSp"}


def _supports_random_presets():
    # The random toggle's success message arrived with the new preset DTO.
    return "COMMON_BOARD_RANDOM_ON_TOAST" in const_json_loader["res/excel/main_text.json"]["strings"]


def _preset_edit_error(info):
    return JSONResponse(
        {"code": 5847, "msg": "invalid parameter", "info": info, "message": "server error"},
        status_code=400,
    )


def _preset_cosmetics_are_owned(player_data, values, *, partial=False):
    for field, item_type in _PRESET_COSMETICS.items():
        if partial and field not in values:
            continue
        if field not in values or not player_owns_opening_cosmetic(
            player_data, item_type, values[field]
        ):
            return False
    return True


def _preset_selection_error(player_data, preset_id):
    presets = player_data["charRotation"]["preset"]
    if preset_id not in presets:
        return _preset_edit_error("home preset does not exist")
    if player_data.is_opening and not _preset_cosmetics_are_owned(player_data, presets[preset_id]):
        return _preset_edit_error("home preset contains unavailable cosmetics")
    return None


def update_player_data_based_on_preset(player_data, changes=None):
    preset_id = player_data["charRotation"]["current"]
    preset = player_data["charRotation"]["preset"][preset_id]

    if (
        not _supports_random_presets()
        and (changes is None or _SECRETARY_FIELDS.intersection(changes))
        and "profileInst" in preset
        and "profile" in preset
    ):
        char_inst_id = preset["profileInst"]
        char_id = player_data["troop"]["chars"][str(char_inst_id)]["charId"]
        player_data["status"]["secretary"] = char_id
        player_data["status"]["secretarySkinId"] = preset["profile"]
        player_data["status"]["secretarySkinSp"] = (
            bool(preset["profileSp"]) if "profileSp" in preset else False
        )

    for field in _PRESET_COSMETICS:
        if changes is None or field in changes:
            player_data[field]["selected"] = preset[field]


def _set_current_preset(player_data, preset_id):
    player_data["charRotation"]["current"] = preset_id
    update_player_data_based_on_preset(player_data)


@router.post("/charRotation/createPreset")
@player_data_decorator
async def charRotation_createPreset(player_data, request: Request):
    max_preset_id = 1
    for i, _ in player_data["charRotation"]["preset"]:
        i = int(i)
        max_preset_id = max(max_preset_id, i)

    max_preset_id += 1
    player_data["charRotation"]["preset"][str(max_preset_id)] = {
        "name": "未命名界面配置",
        "background": "bg_rhodes_day",
        "homeTheme": "tm_rhodes_day",
        # The 2.7.91 rollback handler reads these fields when selecting a preset.
        "profile": "char_002_amiya#1",
        "profileInst": 2,
        "profileSp": False,
        "slots": [
            {
                "charId": "char_002_amiya",
                "skinId": "char_002_amiya#1",
                "skinSp": False,
            }
        ],
    }

    return {}


@router.post("/charRotation/setCurrent")
@player_data_decorator
async def charRotation_setCurrent(player_data, request: Request):
    request_json = await request.json()
    preset_id = request_json["instId"]
    supports_random_presets = _supports_random_presets()
    if supports_random_presets or player_data.is_opening:
        error = _preset_selection_error(player_data, preset_id)
        if error is not None:
            return error
    _set_current_preset(player_data, preset_id)
    if supports_random_presets:
        player_data["charRotation"]["presetRandom"] = False
    return {}


@router.post("/charRotation/setPresetRandom")
@player_data_decorator
async def charRotation_setPresetRandom(player_data, request: Request):
    if not _supports_random_presets():
        raise HTTPException(status_code=404)

    request_json = await request.json()
    enabled = client_bool(request_json.get("enabled"))
    preset_id = request_json.get("instId", "")
    if enabled is None or not isinstance(preset_id, str):
        return _preset_edit_error("invalid random preset selection")

    rotation = player_data["charRotation"]
    # The client picks presets locally and sends its displayed ID when stopping.
    if enabled or not preset_id:
        preset_id = rotation["current"]
    error = _preset_selection_error(player_data, preset_id)
    if error is not None:
        return error
    if not enabled:
        _set_current_preset(player_data, preset_id)
    rotation["presetRandom"] = enabled
    return {}


@router.post("/charRotation/deletePreset")
@player_data_decorator
async def charRotation_deletePreset(player_data, request: Request):
    request_json = await request.json()
    preset_id = request_json["instId"]
    rotation = player_data["charRotation"]
    presets = rotation["preset"]
    if _supports_random_presets():
        if preset_id not in presets:
            return _preset_edit_error("home preset does not exist")
        if preset_id == rotation["current"]:
            if "presetRandom" not in rotation or not rotation["presetRandom"]:
                return _preset_edit_error("home preset is active")
            # While rotating, the client can display a different preset from the fallback.
            fallback_id = next((
                other_id for other_id, _ in presets
                if other_id != preset_id and _preset_selection_error(player_data, other_id) is None
            ), None)
            if fallback_id is None:
                return _preset_edit_error("no available home preset")
            _set_current_preset(player_data, fallback_id)
    del presets[preset_id]
    return {}


@router.post("/charRotation/updatePreset")
@player_data_decorator
async def charRotation_updatePreset(player_data, request: Request):
    request_json = await request.json()

    preset_id = request_json["instId"]
    supports_random_presets = _supports_random_presets()
    changes = {
        key: int(value) if key == "profileInst" else value
        for key, value in request_json["data"].items()
        if value is not None and not (supports_random_presets and key in _SECRETARY_FIELDS)
    }
    rotation = player_data["charRotation"]
    if supports_random_presets or player_data.is_opening:
        if preset_id not in rotation["preset"]:
            return _preset_edit_error("home preset does not exist")
    if player_data.is_opening and not _preset_cosmetics_are_owned(player_data, changes, partial=True):
        return _preset_edit_error("home preset contains unavailable cosmetics")

    preset = rotation["preset"][preset_id]
    for key, value in changes.items():
        preset[key] = value

    if not supports_random_presets and not player_data.is_opening:
        update_player_data_based_on_preset(player_data)
    elif preset_id == rotation["current"]:
        update_player_data_based_on_preset(player_data, changes)

    return {}
