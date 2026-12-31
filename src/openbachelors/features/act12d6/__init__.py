"""act12d6 刻俄柏的灰蕈迷境: the switch which puts the theme into the client, off by default for its 145 MB."""
from pydantic import BaseModel, ConfigDict, StrictBool

from ..base import Feature, SettingSpec


SETTING = "act12d6"
SCOPE = "act12d6-theme"
MISSING = SETTING + "Missing"


class Act12D6Input(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: StrictBool


def _normalize(value):
    if type(value) is not bool:
        raise ValueError("刻俄柏的灰蕈迷境必须是开关。")
    return value


def _admin_view(desired, active_settings):
    settings = active_settings or {}
    active, missing = settings.get(SETTING) is True, settings.get(MISSING)
    return {
        "enabled": desired[SETTING], "active": active, "effective": active and not missing,
        "reason": f"主题未写入客户端：{missing}。请联网后关闭再打开。" if active and missing else None,
    }


ENTRY = Feature(
    id="act12d6",
    setting=SettingSpec(SCOPE, SETTING, False, Act12D6Input, lambda data: data["enabled"], _normalize),
    generator_tables=("roguelike_topic_table.json",),
    admin_view=_admin_view,
)
