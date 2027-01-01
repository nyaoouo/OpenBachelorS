"""act12d6 刻俄柏的灰蕈迷境: the switch which puts the theme into the client, off by default for its 145 MB."""
from pydantic import BaseModel, ConfigDict, StrictBool

from ..base import Feature, FeatureBuild, SettingSpec


SETTING = "act12d6"
SCOPE = "act12d6-theme"
MISSING = SETTING + "Missing"
PREPARATION = SETTING + "Preparation"
ENDINGS = {
    f"activities/act12d6/level_act12d6_ending_{number}": f"act12d6_ro_ending_{number}" for number in (1, 2, 3)
}


class Act12D6Input(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: StrictBool


def _normalize(value):
    if type(value) is not bool:
        raise ValueError("刻俄柏的灰蕈迷境必须是开关。")
    return value


def _stock_members(inputs):
    from ...resource.patch_tables import story_member

    member = story_member(inputs.graph)
    return (member,) if member else ()


def _build(inputs, read_member):
    from ...resource.patch import Patch
    from ...resource.patch_tables import story_edits
    from ...resource.state import record_warning

    stories = {path: key for path, key in ENDINGS.items() if f"gamedata/story/{path}" in inputs.graph.addresses}
    if not _stock_members(inputs):
        stories = {}
    for path in ENDINGS.keys() - stories.keys():
        record_warning(f"story:{path}", "缺少结局剧情或剧情表，仍可查看结局画面。")
    edits = story_edits(inputs.graph, read_member, stories) if stories else []
    patch = Patch("act12d6-endings", tuple(edits)) if edits else None
    return FeatureBuild(patch, {}, {PREPARATION: True}, None)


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
    stock_members=_stock_members,
    build=_build,
    admin_view=_admin_view,
)
