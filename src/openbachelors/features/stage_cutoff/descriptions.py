import logging
from collections.abc import Mapping

from ...util import gacha_bundle
from ...util.resource_patch import FieldEdit, ResourcePatchError
from ...util.resource_patch_fields import SIGN_HEADER_SIZE, text_assets
from ...util.resource_patch_tables import TABLE_MODEL_COMPILER, read_model
from ...util.stock_base import PARSE_ERRORS, field, string, target, uint, vector_slots
from ...util.table_data import TableDataError

logger = logging.getLogger(__name__)

LIST_SLOT = 0
KEY_SLOT = 0
VALUE_SLOT = 1
DESCRIPTION_SLOT = 10
NO_ROW = "关卡表无此行"
EMPTY = "描述为空"
MISMATCH = "描述与服务端表不一致"
UNREADABLE = "关卡表格式不支持"


def _description(data, position, start, end):
    if not start <= position <= end - 4:
        return None
    text = target(data, position)
    if text + 4 > end or text + 4 + uint(data, text) > end:
        return None
    return string(data, position)


def _rows(data, root, slot):
    stages = field(data, root, slot)
    if stages is None:
        raise ValueError("stage list is absent")
    return list(vector_slots(data, stages))


def description_edits(
    bundle: str, member: bytes, texts: Mapping[str, tuple[str, str]],
) -> tuple[list[FieldEdit], dict[str, str]]:
    try:
        _, _, data = gacha_bundle.read_bundle(member)
    except PARSE_ERRORS as error:
        raise ResourcePatchError(f"Cannot decode {bundle}") from error
    assets = text_assets(data)
    if len(assets) != 1:
        raise ResourcePatchError(f"{bundle} does not hold exactly one TextAsset")
    start, end = assets[0].body + SIGN_HEADER_SIZE, assets[0].end
    try:
        root = start + uint(data, start)
        rows = _rows(data, root, LIST_SLOT)
    except PARSE_ERRORS as error:
        raise ResourcePatchError(f"Cannot walk the stage list of {bundle}") from error
    found = {}
    for row in rows:
        try:
            row = target(data, row)
            stage_id = string(data, field(data, row, KEY_SLOT))
            if stage_id not in texts or stage_id in found:
                continue
            value = field(data, row, VALUE_SLOT)
            position = None if value is None else field(data, target(data, value), DESCRIPTION_SLOT)
            found[stage_id] = (position, None if position is None else _description(data, position, start, end))
        except PARSE_ERRORS:
            continue
    edits, problems = [], {}
    for stage_id, (current, new) in sorted(texts.items()):
        position, text = found.get(stage_id, (None, None))
        if stage_id not in found:
            problems[stage_id] = NO_ROW
        elif position is None:
            problems[stage_id] = EMPTY
        elif text != current:
            problems[stage_id] = MISMATCH
        else:
            edits.append(FieldEdit(bundle, "flatbuffer-i64", (position, "utf8"), current, new))
    return edits, problems


def retro_description_edits(
    bundle: str, member: bytes, texts: Mapping[str, tuple[str, str]],
) -> tuple[list[FieldEdit], dict[str, str]]:
    try:
        rows = read_model(member, "retro")["stageList"]
    except TableDataError as error:
        logger.error("Stage operator cutoff cannot read the retro table", exc_info=error)
        return [], dict.fromkeys(texts, UNREADABLE)
    edits, problems = [], {}
    for stage_id, (current, new) in sorted(texts.items()):
        row = rows.get(stage_id)
        if row is None:
            problems[stage_id] = NO_ROW
        elif row["description"] != current:
            problems[stage_id] = MISMATCH
        else:
            key = ("retro", "stageList", stage_id, "description")
            edits.append(FieldEdit(bundle, TABLE_MODEL_COMPILER, key, current, new))
    return edits, problems
