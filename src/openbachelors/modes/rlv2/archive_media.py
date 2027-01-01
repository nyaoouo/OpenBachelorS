"""The pictures and music of the archive: a picture opens with its scene or ending, a track once a run plays it."""
from ...const.filepath import RLV2_ARCHIVE_MEDIA, STORY_REVIEW_META_TABLE
from ...user.guide import mapping_items
from ...util.const_json_loader import const_json_loader
from ...util.faketime import faketime


# archiveType -> its table in `collect`
MEDIA = {"PIC": "pic", "MUSIC": "bgm"}
# The client plays the music of a dim 灯火 below this.
_LOW_SAN = 50


def _open(detail, progress, wanted):
    """Open the wanted items which the season has by now."""
    conditions = detail["archiveUnlockCond"]
    enrolls, now = detail["enrolls"], faketime()
    for item_id in sorted(wanted):
        if item_id not in conditions["unlockCondDesc"]:
            continue
        kind = conditions["unlockCondDesc"][item_id]["archiveType"]
        row = conditions["enroll"][item_id] if item_id in conditions["enroll"] else None
        if kind not in MEDIA or row and row["enrollId"] and enrolls[row["enrollId"]]["enrollTime"] > now:
            continue
        collect = progress["collect"]
        if MEDIA[kind] not in collect:
            collect[MEDIA[kind]] = {}
        if item_id not in collect[MEDIA[kind]]:
            collect[MEDIA[kind]][item_id] = 1


def _pictures(detail, images):
    """The pictures of the season which show one of these image files."""
    pictures = const_json_loader[STORY_REVIEW_META_TABLE]["actArchiveResData"]["pics"]
    # Some scenes name the file with its suffix.
    shown = {image.removesuffix(".png") for image in images if image}
    return {
        item_id for item_id, row in detail["archiveUnlockCond"]["unlockCondDesc"]
        if row["archiveType"] == "PIC" and pictures[item_id]["assetPath"] in shown
    }


def _ending_media(detail, endings):
    media = const_json_loader[RLV2_ARCHIVE_MEDIA]["ended"]
    known = [ending for ending in endings if ending in detail["endings"]]
    found = _pictures(detail, [detail["endings"][ending]["bgId"] for ending in known])
    return found.union(*(media[ending].copy() for ending in known if ending in media))


def _signals(detail, current, run, scenes):
    """The music signals of the floors, shops and scenes a run came through."""
    facts = run.get("facts", ())
    zones = {zone["id"]: zone for zone in current["map"]["zones"].values()}
    lamps = {fact["zoneId"]: fact.get("san") for fact in facts if fact["kind"] == "zone_exit"}
    if "san" in current["module"]:
        cursor = str(current["player"]["cursor"]["zone"])
        if cursor in current["map"]["zones"]:
            lamps[current["map"]["zones"][cursor]["id"]] = current["module"]["san"]["sanity"]
    dim = {zone_id for zone_id, lamp in lamps.items() if lamp is not None and lamp < _LOW_SAN}
    signals = set()
    for zone_id in {*zones, *lamps}:
        if zone_id in detail["zones"]:
            row = detail["zones"][zone_id]
            signals.add(row["bgmSignalWithLowSan"] if zone_id in dim else row["bgmSignal"])
    if any(fact["kind"] == "floor_variation" for fact in facts):
        signals |= {"ON_ROGUELIKE_VARIATION", f"ON_ROGUELIKE_VARIATION{'LOW' if dim else 'HIGH'}"}
    entered = {fact["nodeType"] for fact in facts if fact["kind"] == "node_enter"}
    if "SHOP" in entered:
        signals.add("ON_ROGUELIKE_SHOP")
    if "SCRAP_SHOP" in entered:
        signals.add("ON_ROGUELIKE_SHOP_special")
    if any(scene["useHiddenMusic"] for scene in scenes):
        signals.add("ON_ROGUELIKE_SECRET_EVENT")
    return signals


def open_known_media(detail, progress):
    """What is open from the start, and what the endings reached so far show."""
    if "archiveUnlockCond" not in detail:
        return
    wanted = {item_id for item_id, row in detail["archiveUnlockCond"]["unlockCondDesc"] if not row["description"]}
    reached = {
        ending for _, endings in mapping_items(progress["record"]["endingCnt"])
        for ending, count in mapping_items(endings) if count > 0
    }
    _open(detail, progress, wanted | _ending_media(detail, reached))


def record_media(theme_id, detail, progress, run, current, ending):
    """Open what a settled run showed and played."""
    current, facts = current.copy(), run.get("facts", ())
    media = const_json_loader[RLV2_ARCHIVE_MEDIA]
    table = detail["choiceScenes"]
    scenes = [
        table[fact["sceneId"]] for fact in facts if fact["kind"] == "choice_resolve" and fact["sceneId"] in table
    ]
    fought = {fact["stageId"] for fact in facts if fact["kind"] == "battle_finish"}
    wanted = _pictures(detail, [scene["background"] for scene in scenes])
    wanted |= {track for track, stages in media["fought"] if not fought.isdisjoint(stages.copy())}
    if theme_id in media["heard"]:
        heard = media["heard"][theme_id]
        wanted = wanted.union(*(
            heard[signal].copy() for signal in _signals(detail, current, run, scenes) if signal in heard
        ))
    _open(detail, progress, wanted | _ending_media(detail, [ending] if ending else []))
