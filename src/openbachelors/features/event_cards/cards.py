"""The card in 乐章收录 behind an event this server opens, and its place beside the official editions of the event."""
import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from ...const.filepath import ACTIVITY_TABLE, STAGE_TABLE, STORY_REVIEW_TABLE
from ...side_story.local_reopen import local_reopen_record
from ...side_story.reopen import effective_reopen_id
from ...storyreview.review import story_group_listed
from ...util.const_json_loader import const_json_loader


CARDS = Path("data/event_cards")
LINE = "ssLine_12"
PICTURES = {
    "kv": ("kvs", "dyn/arts/ui/mixstory/kvs/kv_sprite_hub.asset"),
    "title": ("titles", "dyn/arts/ui/mixstory/titles/title_sprite_hub.asset"),
    "storybg": ("retrobkgs", "dyn/arts/ui/mixstory/retrobkgs/retrobkg_sprite_hub.asset"),
}


@dataclass(frozen=True)
class Opened:
    """An event open only because of this server; each limit is the next official start, 0 while one runs, or None."""

    id: str
    own_limit: int | None
    card_limit: int | None


@cache
def added_cards():
    """Cards for events without an official one, by event id."""
    return json.loads(CARDS.with_suffix(".json").read_bytes())


def _card_events(card):
    return {card["relevantActivityId"], card["ssData"]["reopenActivityId"] if card["ssData"] else None} - {None}


def editions(activity_id):
    """The event and the other editions sharing its card or its medals."""
    basic, found = const_json_loader[ACTIVITY_TABLE]["basicInfo"], {activity_id}
    for _, card in const_json_loader[STAGE_TABLE]["storylineStorySets"]:
        if activity_id in (events := _card_events(card)):
            found |= events
    if activity_id in added_cards():
        found.add(added_cards()[activity_id]["relevantActivityId"])
    if group := basic[activity_id]["medalGroupId"]:
        found.update(key for key, row in basic if row["medalGroupId"] == group)
    return found


def official_windows(activity_ids):
    basic = const_json_loader[ACTIVITY_TABLE]["basicInfo"]
    return [(basic[key]["startTime"], max(basic[key]["endTime"], basic[key]["rewardEndTime"]))
            for key in activity_ids if key in basic]


def _limit(windows, now):
    if any(start <= now <= end for start, end in windows):
        return 0
    return min((start for start, _ in windows if start > now), default=None)


def _chosen(settings):
    activity_id = effective_reopen_id(settings)
    record = local_reopen_record(activity_id) if activity_id else None
    return None if record is None or record.kind == "page" else activity_id


def opened_event(settings, now):
    """The opened event, or None while the official server would have it open itself."""
    activity_id = _chosen(settings)
    if activity_id is None or (own := _limit(official_windows({activity_id}), now)) == 0:
        return None
    return Opened(activity_id, own, _limit(official_windows(editions(activity_id)), now))


def next_change(settings, now):
    """When an official edition of the chosen event next begins or ends."""
    activity_id = _chosen(settings)
    windows = official_windows(editions(activity_id)) if activity_id else ()
    return min((time for start, end in windows for time in (start, end + 1) if time > now), default=None)


def official_card(activity_id):
    """(card id, whether it leads to the event, mini story) of the official card, or None."""
    for card_id, card in const_json_loader[STAGE_TABLE]["storylineStorySets"]:
        if card["storySetType"] == "COLLECT" and card["relevantActivityId"] == activity_id:
            return card_id, True, True
        if card["ssData"] and activity_id in _card_events(card):
            return card_id, card["ssData"]["reopenActivityId"] == activity_id, False


def missing_card(activity_id):
    """The data of the event's added card while no official card shows any of its editions."""
    card = added_cards().get(activity_id)
    if card and not any(official_card(key) for key in editions(activity_id)):
        return card


def card_stories(event, now):
    """(story group the story button of the event's added card opens, whether the official archive lists it), or None.

    The client stops for good on a button whose group its archive does not list."""
    if event is None or event.card_limit == 0 or (card := missing_card(event.id)) is None:
        return None
    group_id, review = card["relevantActivityId"], const_json_loader[STORY_REVIEW_TABLE]
    # The button opens the archive of the events, which has no mini stories.
    if group_id not in review or review[group_id]["entryType"] != "ACTIVITY":
        return None
    return group_id, story_group_listed(review[group_id], now)


def added_card_id(activity_id):
    """Cards of one place are ordered by id, and this prefix comes before the official ones."""
    return f"setId_local_{activity_id}"


def picture_name(activity_id, kind):
    return f"{kind}_local_{activity_id}"


def card_rows(event, stories=None):
    """The parts of the stage table the card of the event needs; only empty places take them.

    `stories` is the group an added card's story button opens; without one the client leaves the button idle."""
    if event is None or event.card_limit == 0:
        return {}
    if found := official_card(event.id):
        card_id, leads, _ = found
        reopened = const_json_loader[STAGE_TABLE]["storylineStorySets"][card_id]["ssData"]
        if leads or reopened["reopenActivityId"] is not None:
            return {}
        return {"storylineStorySets": {card_id: {"ssData": {"reopenActivityId": event.id}}}}
    if (card := missing_card(event.id)) is None or LINE not in const_json_loader[STAGE_TABLE]["storylines"]:
        return {}
    card_id, place_id = added_card_id(event.id), f"local_{event.id}"
    row = {
        "storySetId": card_id, "storySetType": "SS", "sortByYear": card["sortByYear"],
        "sortWithinYear": card["sortWithinYear"], "kvImageId": picture_name(event.id, "kv"),
        "titleImageId": picture_name(event.id, "title"), "haveVideoToPlay": False, "backgroundId": None,
        "gameMusicId": None, "coreRewardType": "NONE", "coreRewardId": None,
        "relevantActivityId": stories, "mainlineData": None, "collectData": None,
        "ssData": {
            "desc": card["desc"], "backgroundId": picture_name(event.id, "storybg"), "tags": [],
            "reopenActivityId": event.id, "retroActivityId": None, "isRecommended": False,
            "recommendHideStageId": None, "overrideStageList": None,
        },
    }
    places = const_json_loader[STAGE_TABLE]["storylines"][LINE]["locations"]
    place = {
        "locationId": place_id, "locationType": "STORY_SET", "sortId": max(row["sortId"] for _, row in places) + 1,
        "startTime": 0, "presentStageId": "main_01-10", "unlockStageId": "main_01-10",
        "relevantStorySetId": card_id, "mainlineSplitData": None,
    }
    return {"storylineStorySets": {card_id: row}, "storylines": {LINE: {"locations": {place_id: place}}}}
