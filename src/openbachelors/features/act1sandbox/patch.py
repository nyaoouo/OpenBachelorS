"""Client resources of 沙中之火: rows of the table, the pages of 沙洲遗闻 under its id, its maps and music."""
from dataclasses import replace
import json
from pathlib import Path

from ...modes.sandbox_perm.act1sandbox.table import DONOR, ENDING_STORIES, TOPIC, add_topic, topic_data
from ...resource import patch_history, stock_base, table_data
from ...resource.flatbuffer_model import DICT, VECTOR
from ...resource.patch import AddressEdit, FieldEdit, Patch
from ...resource.patch_tables import model_edits, read_model, story_edits, story_member
from ..base import FeatureBuild
from . import MISSING


TABLE = "sandbox_perm"
RESOURCES = Path("data/act1sandbox_resources")
_PREVIEWS = "ui/sandboxv2/mappreview/"
_TABLE_PREFIX = f"gamedata/excel/{TABLE}_table"
_ITEM_HUB = "ui/sandboxperm/[uc]common/itemicon/item_hub"
# Pages of the donor without which the client cannot open the topic.
_PAGES = (
    f"ui/sandboxperm/topics/[uc]{DONOR}/home/home_view", f"ui/sandboxperm/topics/[uc]{DONOR}/topic_res_holder",
    f"ui/sandboxv2/topics/[uc]{DONOR}/dungeon/dungeon_view_config", _ITEM_HUB,
)


def _table_member(graph):
    return next((route.bundle for address, route in graph.addresses.items() if address.startswith(_TABLE_PREFIX)), None)


def _config_member(inputs):
    return inputs.stock.index.by_logical("config/common.ab")


def _closed(graph):
    """Why the present client resources cannot carry the topic, None when they can."""
    if _table_member(graph) is None or any(page not in graph.addresses for page in _PAGES):
        return "沙洲遗闻的页面在这个版本里改了位置，需要更新本地端。"
    return None


def stock_members(inputs):
    if _closed(inputs.graph):
        return ()
    members = _table_member(inputs.graph), _config_member(inputs), inputs.graph.addresses[_ITEM_HUB].bundle
    story = story_member(inputs.graph)
    return (*members, story) if story else members


def remote_inputs():
    _, receipts = patch_history.read_catalog(TOPIC, RESOURCES)
    return {path: patch_history.packaged_cdn_input(row) for path, row in receipts.items() if "cdnVersion" in row}


def _aliases(graph, detail):
    """Addresses of the donor's pages under the id of this topic; no file is copied."""
    folder, own = f"/topics/[uc]{DONOR}/", f"/topics/[uc]{TOPIC}/"
    for address, route in graph.addresses.items():
        name = address.rsplit("/", 1)[1]
        # What carries the id in its name as a prefix is found through a hub, under its old address.
        if folder in address and not name.startswith(DONOR):
            head, tail = address.split(folder)
            alias = head + own + tail.replace(DONOR, TOPIC)
            yield AddressEdit(alias, None, replace(route, address=alias))
    pictures = {row["name"]: key for key, row in detail[DONOR]["stageData"].items()}
    for stage_id, row in detail[TOPIC]["stageData"].items():
        route = graph.addresses.get(f"{_PREVIEWS}{DONOR}/{pictures.get(row['name'])}")
        if route is not None:
            alias = f"{_PREVIEWS}{TOPIC}/{stage_id}"
            yield AddressEdit(alias, None, replace(route, address=alias))


def _pictures(graph, read_member, own):
    """Show an item of which the first edition had no picture with that of the same thing in the later one."""
    bundle, asset = graph.addresses[_ITEM_HUB].bundle, f"dyn/{_ITEM_HUB}.asset"
    known = patch_history.hub_values(read_member(bundle), asset)
    for key, like in topic_data()["local"]["itemPictures"]:
        if key not in known and key not in own and like in known:
            yield FieldEdit(bundle, "entry-hub", (asset, key), None, known[like])


def _client_form(value, kind):
    """A value of the excel file in the form of the client's table, which holds some dictionaries and lists as rows."""
    if isinstance(value, dict) and kind.kind == VECTOR:
        fields = kind.elem.table.by_name
        return [{"key": key, "value": _client_form(row, fields["value"][2])} for key, row in value.items()]
    if isinstance(value, dict):
        fields = kind.table.by_name
        if kind.kind == DICT:
            return {key: _client_form(row, fields["value"][2]) for key, row in value.items()}
        return {key: _client_form(row, fields[key][2]) for key, row in value.items()}
    if isinstance(value, list) and kind.kind == VECTOR:
        rows = [{"values": row} if isinstance(row, list) else row for row in value]
        return [_client_form(row, kind.elem) for row in rows]
    return value


def _restored(inputs, read_member):
    directory, receipts = patch_history.read_catalog(TOPIC, RESOURCES)
    data = json.loads((RESOURCES / directory / "delta.json").read_bytes())
    delta = patch_history.Delta(TOPIC, RESOURCES / directory, receipts, inputs.remote_files, data)
    names = {"config": _config_member(inputs), _ITEM_HUB: inputs.graph.addresses[_ITEM_HUB].bundle}
    return patch_history.delta_operations(
        delta, inputs.stock.manifest.entries, inputs.stock.raw_index, inputs.stock.index, names,
        {name: read_member(name) for name in names.values()}, read_member,
    )


def _operations(inputs, read_member):
    member = _table_member(inputs.graph)
    before = read_model(read_member(member), TABLE)
    # Only what the topic adds is new; the rows of the other topics are shared, not copied.
    after = {**before, "basicInfo": dict(before["basicInfo"]), "itemData": dict(before["itemData"]), "detail": {
        key: dict(topics) for key, topics in before["detail"].items()
    }}
    add_topic(after)
    layout = table_data._layout(TABLE, table_data.BASE_REVISION).root
    after = {key: _client_form(rows, layout.by_name[key][2]) for key, rows in after.items()}
    operations, digests = _restored(inputs, read_member)
    # The pages with the art of the first edition go before those borrowed from the donor.
    own = {edit.address for edit in operations if isinstance(edit, AddressEdit)}
    icons = {edit.key[1] for edit in operations if isinstance(edit, FieldEdit)}
    operations.extend(edit for edit in _aliases(inputs.graph, after["detail"]["SANDBOX_V2"]) if edit.address not in own)
    operations.extend(_pictures(inputs.graph, read_member, icons))
    if story_member(inputs.graph):
        operations.extend(story_edits(inputs.graph, read_member, ENDING_STORIES))
    return [*model_edits(member, TABLE, before, after), *operations], digests


def build(inputs, read_member):
    """The patch of the topic; what an update of the game made impossible keeps it out and is reported."""
    reason = _closed(inputs.graph)
    if reason is None:
        try:
            operations, digests = _operations(inputs, read_member)
            return FeatureBuild(Patch("act1sandbox:topic", tuple(operations), inputs=digests), {}, {}, None)
        except stock_base.PARSE_ERRORS as error:
            reason = str(error)
    stock_base.log_off("sandbox-topic:act1sandbox", reason)
    return FeatureBuild(None, {}, {MISSING: reason}, None)
