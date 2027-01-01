"""act1sandbox 沙中之火: the switch that puts the topic into the client, off by default for its 230 MB."""
from pydantic import BaseModel, ConfigDict, StrictBool

from ..base import Feature, SettingSpec


SETTING = "act1sandbox"
SCOPE = "act1sandbox"
MISSING = SETTING + "Missing"


class TopicInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: StrictBool


def _normalize(value):
    if type(value) is not bool:
        raise ValueError("沙中之火必须是开关。")
    return value


def _state():
    """(switched on in the resources which the client loads, why they lack the topic nevertheless)"""
    from ...resource.state import active_resources

    settings = getattr(active_resources(), "settings", {})
    return settings.get(SETTING) is True, settings.get(MISSING)


def published():
    active, missing = _state()
    return active and not missing


def _stock_members(inputs):
    from .patch import stock_members

    return stock_members(inputs)


def _remote_inputs():
    from .patch import remote_inputs

    return remote_inputs()


def _build(inputs, read_member):
    from .patch import build

    return build(inputs, read_member)


def _admin_view(desired, active_settings):
    settings = active_settings or {}
    active, missing = settings.get(SETTING) is True, settings.get(MISSING)
    return {
        "enabled": desired[SETTING], "active": active, "effective": active and not missing,
        "reason": f"主题未写入客户端：{missing}" if active and missing else None,
    }


def _overlay_items():
    active, missing = _state()
    return [{"id": "sandbox-topic:act1sandbox", "state": "off", "reason": f"沙中之火未开放：{missing}"}] if active and missing else []


ENTRY = Feature(
    id="act1sandbox",
    setting=SettingSpec(SCOPE, SETTING, False, TopicInput, lambda data: data["enabled"], _normalize),
    generator_tables=("sandbox_perm_table.json", "story_table.json"),
    stock_members=_stock_members,
    remote_inputs=_remote_inputs,
    build=_build,
    admin_view=_admin_view,
    overlay_items=_overlay_items,
)
