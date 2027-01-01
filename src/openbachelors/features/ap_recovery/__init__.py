"""理智恢复: one interval shared by the published client table and the opening server."""
from struct import unpack_from
from zipfile import BadZipFile

from pydantic import BaseModel, ConfigDict, StrictInt, field_validator

from ...const.filepath import GAMEDATA_CONST
from ...resource.state import active_resources, record_warning
from ...util.const_json_loader import const_json_loader
from ..base import Feature, FeatureBuild, SettingSpec


KEY = "apRecoveryMinutes"
SCOPE = "ap-recovery"
OFFICIAL = 6
SLOT = 8  # CN 2.8.01 GameDataConst.playerApRegenSpeed (i32)


def _normalize(minutes):
    if type(minutes) is not int or minutes not in (6, 3, 2, 1):
        raise ValueError("理智恢复时间只可选 6、3、2 或 1 分钟。")
    return minutes


class RecoveryInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    minutes: StrictInt

    _minutes = field_validator("minutes")(_normalize)


def recovery_minutes():
    settings = getattr(active_resources(), "settings", {})
    if settings.get(KEY + "Effective") is True:
        return settings[KEY]
    return const_json_loader[GAMEDATA_CONST]["playerApRegenSpeed"]


def _stock_members(inputs):
    from ...resource.stock_base import StockError

    try:
        return (inputs.stock.index.locate("gamedata_const"),)
    except StockError:
        return ()


def _build(inputs, read_member):
    from ...resource import stock_base as stock
    from ...resource.gacha_bundle import read_bundle
    from ...resource.patch import FieldEdit, Patch, ResourcePatchError
    from ...resource.patch_growth import COMPILER, _table_flatbuffer

    patch = reason = None
    try:
        name = inputs.stock.index.locate("gamedata_const")
        start, fb = _table_flatbuffer(read_bundle(read_member(name))[2])
        pos = stock.field(fb, stock.target(fb, 0), SLOT)
        if pos is None or unpack_from("<i", fb, pos)[0] != OFFICIAL or (
            const_json_loader[GAMEDATA_CONST]["playerApRegenSpeed"] != OFFICIAL
        ):
            reason = "理智恢复时间与基础数据不符，沿用原值。"
        else:
            edit = FieldEdit(name, COMPILER, (start + pos, "i32"), OFFICIAL, inputs.settings[KEY])
            patch = Patch(SCOPE, (edit,))
    except (stock.StockError, ResourcePatchError, *stock.PARSE_ERRORS, UnicodeDecodeError, IndexError, BadZipFile):
        reason = "无法读取游戏常量表，理智恢复时间沿用原值。"
    if reason:
        record_warning(SCOPE, reason)
    return FeatureBuild(patch, {}, {KEY + "Effective": patch is not None, KEY + "Reason": reason}, None)


def _admin_view(desired, active_settings):
    settings = active_settings or {}
    active = settings.get(KEY, OFFICIAL)
    return {
        "minutes": desired[KEY], "active": active,
        "effective": active == OFFICIAL or settings.get(KEY + "Effective") is True,
        "reason": settings.get(KEY + "Reason"),
    }


ENTRY = Feature(
    id=SCOPE,
    setting=SettingSpec(SCOPE, KEY, OFFICIAL, RecoveryInput, lambda data: data["minutes"], _normalize),
    stock_members=_stock_members,
    build=_build,
    admin_view=_admin_view,
)
