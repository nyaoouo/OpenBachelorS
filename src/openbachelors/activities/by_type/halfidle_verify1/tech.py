"""Outpost technology grants beyond the battle runes applied by the client."""

from fastapi import Request

from ....content.requests import refused
from ....util.const_json_loader import const_json_loader
from ....util.player_data import player_data_decorator
from .state import RULES, grant, router, session, spend


@router.post("/unlockTech")
@player_data_decorator
async def activity_act1vhalfidle_unlockTech(player_data, request: Request):
    payload, data, state = await session(player_data, request)
    node_id = payload["techId"]
    unlocked = state["tech"]["unlock"].copy()
    if node_id in unlocked or node_id not in data["techTreeData"]:
        raise refused("无法重复解锁营建策略")
    node = data["techTreeData"][node_id]
    if any(key not in unlocked for _, key in node["prevNodeId"] or ()):
        raise refused("请先解锁前置策略")
    spend(state, data["constData"]["techCostItemId"], node["tokenCost"])
    state["tech"]["unlock"] = [*unlocked, node_id]
    effects = const_json_loader[RULES]["tech"]
    items, traps = [], []
    if node_id in effects:
        troop = state["troop"]
        effect = effects[node_id]
        if "plot" in effect:
            traps.append(effect["plot"])
            troop["trap"] = troop["trap"].copy() + traps
        if "itemId" in effect:
            grant(state, effect["itemId"], effect["count"])
            items.append(effect.copy())
        if "assistSlot" in effect:
            troop["assist"] = [*troop["assist"].copy(), None]
        if "extraAssist" in effect:
            troop["extraAssist"] = True
    return {"items": items, "traps": traps}
