from struct import unpack_from

from . import gacha_bundle
from ..quest import weekly_supply
from .resource_patch import FieldEdit, Patch


def weekly_patch(index, read_member, *, enabled):
    if not enabled:
        return None
    name = index.locate("stage")
    _, _, data = gacha_bundle.read_bundle(read_member(name))
    offset = weekly_supply.locate_row(data)
    expected = unpack_from("<qq", data, offset)
    edits = tuple(
        FieldEdit(name, "flatbuffer-i64", (offset + 8 * slot,), old, new)
        for slot, (old, new) in enumerate(zip(expected, weekly_supply.OPEN_WINDOW))
    )
    return Patch("weekly-supply", edits)
