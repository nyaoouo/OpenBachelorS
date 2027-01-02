"""The events opened here are entered from their cards in 乐章收录, not from the lists of the terminal."""
import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, StrictBool

from ..base import Feature, FeatureBuild, SettingSpec


CLIENT_SCRIPT = Path(__file__).with_name("client") / "index.js"
SETTING = "eventCards"
NEXT_CHANGE = SETTING + "NextChange"
SHOWN_STORIES = SETTING + "Stories"
SCOPE = "event-cards"
PICTURE_HUBS = "arts/ui/mixstory/common.ab"
STORIES = "story_review"
STORY_HUB = "arts/ui/storyreview/hubs/activity/pic_hub.ab"


class EventCardsInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: StrictBool


def _normalize(value):
    if type(value) is not bool:
        raise ValueError(f"资源设置 {SETTING} 必须是开关。")
    return value


def _now():
    from ...util.faketime import faketime

    return int(faketime())


def _client_tables(settings):
    from .cards import card_rows, opened_event

    return ("stage",) if card_rows(opened_event(settings, _now())) else ()


def _hidden_stories(settings):
    from .cards import card_stories, opened_event

    found = card_stories(opened_event(settings, now := _now()), now)
    return found[0] if found and not found[1] else None


def _added_event(settings):
    from .cards import card_rows, missing_card, opened_event

    event = opened_event(settings, _now())
    return event.id if card_rows(event) and missing_card(event.id) else None


def _stock_members(inputs):
    from ...resource.stock_base import StockError, log_unsupported

    members = [inputs.stock.index.by_logical(PICTURE_HUBS)] if _added_event(inputs.settings) else []
    if _hidden_stories(inputs.settings):
        try:
            members += inputs.stock.index.locate(STORIES), inputs.stock.index.by_logical(STORY_HUB)
        except StockError as error:
            log_unsupported("event-cards:stories", f"乐章收录卡片的剧情入口不可用：{error}")
    return tuple(members)


def _show_stories(inputs, read_member, group_id):
    """The edit that lists the group in the client's story archive, or None when its table cannot be read."""
    from ...resource.patch import FieldEdit
    from ...resource.patch_tables import TABLE_MODEL_COMPILER, read_model
    from ...resource.stock_base import StockError, log_unsupported
    from ...resource.table_data import TableDataError

    try:
        bundle = inputs.stock.index.locate(STORIES)
        starts = read_model(read_member(bundle), STORIES)["story_reviews"][group_id]["startShowTime"]
    except (StockError, TableDataError, KeyError) as error:
        log_unsupported("event-cards:stories", f"乐章收录卡片的剧情入口不可用：{error}")
        return None
    return FieldEdit(bundle, TABLE_MODEL_COMPILER, (STORIES, "story_reviews", group_id, "startShowTime"), starts, 0)


def _build(inputs, read_member):
    from ...resource.patch import AddBundle, AddressEdit, BundleIndexEdit, FieldEdit, Patch
    from ...resource.patch_hub import ENTRY_HUB_COMPILER
    from ...resource.patch_index import AssetRoute, BundleRoute
    from .cards import CARDS, PICTURES, card_rows, card_stories, next_change, opened_event, picture_name

    now = _now()
    event = opened_event(inputs.settings, now)
    stories, listed = card_stories(event, now) or (None, True)
    shown = None if listed else _show_stories(inputs, read_member, stories)
    effective = {NEXT_CHANGE: next_change(inputs.settings, now), SHOWN_STORIES: stories if shown else None}
    rows = card_rows(event, stories if listed or shown else None)
    rows = {"stage": rows} if rows else {}
    activity_id = _added_event(inputs.settings)
    if activity_id is None:
        return FeatureBuild(None, {}, effective, None, rows)
    bundle, hub = f"arts/ui/mixstory/local_{activity_id}.ab", inputs.stock.index.by_logical(PICTURE_HUBS)
    edits = [
        AddBundle(bundle, (CARDS / f"{activity_id}.ab").read_bytes()), BundleIndexEdit(bundle, None, BundleRoute(bundle)),
    ]

    def add_picture(hub, hub_address, key, address):
        name = address.rsplit("/", 1)[1]
        edits.append(AddressEdit(address, None, AssetRoute(address, bundle, name, f"dyn/{address}.png")))
        edits.append(FieldEdit(hub, ENTRY_HUB_COMPILER, (hub_address, key), None, address))

    for kind, (folder, hub_address) in PICTURES.items():
        name = picture_name(activity_id, kind)
        add_picture(hub, hub_address, name, f"arts/ui/mixstory/{folder}/{name}")
    if shown:
        # The official hub has no picture of a group its archive does not list.
        edits.append(shown)
        folder = STORY_HUB.rsplit("/", 1)[0]
        add_picture(inputs.stock.index.by_logical(STORY_HUB), f"dyn/{STORY_HUB.removesuffix('.ab')}.asset",
                    f"storyentrypic_{stories}", f"{folder}/{picture_name(activity_id, 'storyentrypic')}")
    return FeatureBuild(Patch(f"{SCOPE}:{activity_id}", tuple(edits)), {}, effective, None, rows)


def _resource_refresh_due(settings, timestamp):
    return (change := settings.get(NEXT_CHANGE)) is not None and change <= timestamp


def _story_group_shown(group_id):
    from ...resource.state import active_resources

    active = active_resources()
    return active is not None and active.settings.get(SETTING) is True and active.settings.get(SHOWN_STORIES) == group_id


def _client_script() -> bytes | None:
    from ...resource.state import active_resources
    from .cards import added_card_id, card_rows, official_card, opened_event

    active = active_resources()
    if active is None or active.settings.get(SETTING) is not True or not (event := opened_event(active.settings, _now())):
        return None
    card = official_card(event.id)
    if card_rows(event):
        reachable = "stage" in (active.settings.get("filledTables") or ())
    else:
        reachable = event.card_limit == 0 or card is not None and card[1]
    if not reachable:
        return None  # The lists stay the way in of an event whose card does not lead to it.
    data = {
        "events": {event.id: {
            "card": card[0] if card else added_card_id(event.id), "ownLimit": event.own_limit, "cardLimit": event.card_limit,
        }},
        "direct": {card[0]: event.id} if card and card[2] else {},
    }
    return b"const EVENT_CARDS = " + json.dumps(data).encode() + b";\n" + CLIENT_SCRIPT.read_bytes()


ENTRY = Feature(
    id="event_cards",
    setting=SettingSpec(SCOPE, SETTING, False, EventCardsInput, lambda data: data["enabled"], _normalize),
    generator_tables=("story_review_table.json",),
    client_tables=_client_tables,
    stock_members=_stock_members,
    build=_build,
    resource_refresh_due=_resource_refresh_due,
    client_script=_client_script,
    story_group_shown=_story_group_shown,
)
