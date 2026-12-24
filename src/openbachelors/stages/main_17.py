"""main_17 相变临界: exceptions of chapter 17, the AMa-10 key item of 17-17."""
from ..const.filepath import STAGE_TABLE
from ..content.base import Content
from ..util.const_json_loader import const_json_loader
from ..quest.stage import has_cleared_opening_stage
from ..resource.stock_base import log_off
from .base import KeyItem
from .special_story import PASSED, STATE_KEY, condition_drop_items, grant_key_item


# 〔本地近似·偏宽：通关即给〕 AMa-10's firewall holes are in no battle upload (NS-K3); the first PASS grants it, even with a side standing.
AMA10_FIRST_PASS_GRANT = True
AMA10_ITEM = "main17_spitem_1"


def _first_pass_grant(battle):
    return AMA10_FIRST_PASS_GRANT


def repair_ama10(player_data, timestamp: int) -> bool:
    """Grants AMa-10 to a save that passed its stage without receiving it."""
    if not AMA10_FIRST_PASS_GRANT:
        log_off(f"special_story:{AMA10_ITEM}", "the firewall holes are in no battle upload; the item is unobtainable")
        return False
    granted = player_data.extra_save.save_obj.get(STATE_KEY, {}).get("items", {})
    inventory = player_data["inventory"]
    if AMA10_ITEM in granted or (AMA10_ITEM in inventory and inventory[AMA10_ITEM] > 0):
        return False
    changed = False
    for stage_id, _ in const_json_loader[STAGE_TABLE]["stages"]:
        if AMA10_ITEM in condition_drop_items(stage_id) and has_cleared_opening_stage(player_data, stage_id, PASSED):
            changed |= grant_key_item(player_data, AMA10_ITEM, None, timestamp)
    return changed


ENTRIES = (KeyItem(id=AMA10_ITEM, earned=_first_pass_grant),)
ENTRY = Content(id="main_17", synced=repair_ama10)
