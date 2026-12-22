"""One-time cash packs: price, limit and window from the shop table, contents from the official announcements."""

import json
import re
from datetime import datetime
from typing import NamedTuple

from ...const import filepath
from .context import BUNDLES
from .sources import CN_TIME


_SECTION = re.compile(r"^[一二三四五六七八九十]+、")
_PACK = re.compile(r"\[(?!image:|link:)([^\[\]]+)\](?:[（(]限购([一二两三四五六七八九十]|\d+)次[）)])?")
_WINDOW = re.compile(
    r"售卖时间[：:]\s*(?:(\d{4})年)?(\d\d?)月(\d\d?)日\s*(\d\d):(\d\d)\s*[-~–—]\s*"
    r"(?:(\d{4})年)?(\d\d?)月(\d\d?)日\s*(\d\d):(\d\d)")
_DIGITS = {word: number for number, word in enumerate("一二三四五六七八九十", 1)} | {"两": 2}
_CHOOSE_ONE = re.compile(r"GP_NpOne_")
_CHOOSE_NOTE = "is a choose-one pack without a row for the announced window; add it by hand (docs/event-data-import.md)"
_ONE_TIME = re.compile(r"GP_(Once|NpOne)_\d+$")
_SHOP_TABLE = filepath.RES_EXCEL_DIRPATH + "shop_client_table.json"


class Offer(NamedTuple):
    name: str
    limit: int | None
    window: tuple | None
    contents: str | None
    source: str
    fetched: str


def _window(line, published):
    found = _WINDOW.match(line)
    if found is None:
        return None
    start_year, sm, sd, sh, smin, end_year, em, ed, eh, emin = (int(part) if part else None for part in found.groups())
    if start_year is None and end_year is not None:
        start_year = end_year if (sm, sd) <= (em, ed) else end_year - 1
    elif start_year is None:
        start_year = published.year + (sm + 6 < published.month)
    if end_year is None:
        end_year = start_year + ((em, ed) < (sm, sd))
    start = datetime(start_year, sm, sd, sh, smin, tzinfo=CN_TIME)
    end = datetime(end_year, em, ed, eh, emin, tzinfo=CN_TIME)
    return int(start.timestamp()), int(end.timestamp()) + 59


def parse_offers(text, published, source, fetched):
    """The [name] pack blocks of one announcement text."""
    offers, block, default = [], None, None

    def flush():
        if block and (block["contents"] or block["own_window"]):
            offers.append(Offer(block["name"], block["limit"], block["own_window"] or block["default"],
                                block["contents"], source, fetched))

    for line in (raw.strip() for raw in text.split("\n")):
        if _SECTION.match(line):
            flush()
            block, default = None, None
        elif found := _PACK.fullmatch(line):
            flush()
            count = found[2]
            limit = None if count is None else int(count) if count.isdigit() else _DIGITS[count]
            block = {"name": found[1].strip(), "limit": limit, "default": default, "own_window": None,
                     "contents": None}
        elif line.startswith("售卖时间"):
            window = _window(line, published)
            if block and not block["contents"]:
                block["own_window"] = window
            else:
                default = window
        elif block and line.startswith("组合包内容"):
            block["contents"] = re.split(r"[：:]", line, maxsplit=1)[-1].strip() or None
    flush()
    return offers


def _announcements(ctx, texts):
    offers = []
    for bulletin in ctx.sources.bulletins():
        published = datetime.fromisoformat(bulletin.display[:10])
        source = f"official announcement {bulletin.cid} (ak-webview.hypergryph.com/api/game/bulletin/{bulletin.cid})"
        offers += parse_offers(bulletin.text, published, source, bulletin.fetched)
    today = datetime.fromtimestamp(ctx.now, CN_TIME)
    for path in texts:
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            ctx.problem(f"packs: cannot read --text {path}: {type(error).__name__}")
            continue
        dated = re.search(r"displayTime: (\d{4}-\d\d-\d\d)", text)
        published = datetime.fromisoformat(dated[1]) if dated else today
        offers += parse_offers(text, published, f"announcement text {path.name}", today.date().isoformat())
    return offers


def _sales(table):
    """{goodId: [(start, end, NORGIFT offer or None)]} of the recommend list, oldest first."""
    sales = {}
    for entry in table["recommendList"] or ():
        offer = (entry.get("templateParam") or {}).get("normalGiftParam")
        for group in entry["groupList"] or ():
            for slot in group["dataList"] or ():
                if slot["cmd"] != "GIFTPACKAGE" or not slot["param1"]:
                    continue
                own = offer if entry.get("templateType") == "NORGIFT" and offer else None
                if own is not None and own.get("goodId") != slot["param1"]:
                    own = None
                sales.setdefault(slot["param1"], []).append((entry["startDatetime"], entry["endDatetime"], own))
    for rows in sales.values():
        rows.sort(key=lambda row: row[0])
    return sales


def _carousel(table, good_id):
    for carousel in table["carousels"] or ():
        for item in carousel["items"] or ():
            if item.get("cmd") == "GIFTPACKAGE" and item.get("param1") == good_id:
                return item["startTime"], item["endTime"]
    return None


def _ended_before(rows, timestamp):
    """Every sale row ended before `timestamp`; an open-ended row (negative end) never ends."""
    return bool(rows) and all(0 <= end < timestamp for _, end, _ in rows)


def _match_offers(ctx, offers, definitions, sales, wanted, configured):
    """{goodId: Offer}: each announced pack name resolved to the one table id it can be."""
    by_name = {}
    for good_id, row in definitions.items():
        by_name.setdefault(row["displayName"], []).append(good_id)
    matched = {}
    for offer in offers:
        named = by_name.get(offer.name)
        one_time = [good_id for good_id in named or () if _ONE_TIME.match(good_id)]
        if named and not one_time:
            continue
        if offer.window is None:
            if any(good_id not in configured and not sales.get(good_id) for good_id in one_time):
                ctx.problem(f"packs: {offer.name}: cannot read the sale window in {offer.source}")
            continue
        start, end = offer.window
        relevant = bool(wanted) or end >= ctx.now
        candidates = [
            good_id for good_id in one_time
            if not _ended_before(sales.get(good_id), start) and not any(row[0] > end for row in sales.get(good_id, ()))
        ]
        if candidates and all(_CHOOSE_ONE.match(good_id) for good_id in candidates):
            newest = max(candidates, key=_number)
            if relevant and configured.get(newest) != offer.window:
                ctx.problem(f"packs: {offer.name} ({newest}) {_CHOOSE_NOTE}")
            continue
        if len(candidates) != 1:
            if relevant:
                ctx.problem(f"packs: announced pack {offer.name} matches {len(candidates)} table id(s) {candidates}")
            continue
        good_id = candidates[0]
        if wanted and good_id not in wanted or not wanted and (good_id in configured or not relevant):
            continue
        if good_id in matched and matched[good_id][1:4] != offer[1:4]:
            ctx.problem(f"packs: two announcements disagree about {good_id} {offer.name}")
        matched.setdefault(good_id, offer)
    return matched


def _number(good_id):
    found = re.search(r"_(\d+)$", good_id)
    return int(found[1]) if found else -1


def _contents(ctx, text):
    """(item rows, unresolved names) of an announcement's 组合包内容."""
    items = ctx.table(filepath.ITEM_TABLE)["items"]
    furniture = ctx.table(filepath.BUILDING_DATA)["customData"]["furnitures"]
    rows, unresolved = [], []
    for part in filter(None, (piece.strip() for piece in text.split("、"))):
        found = re.fullmatch(r"(.+?)\s*[*×x]\s*(\d+)", part)
        if found is None:
            unresolved.append(f"{part} (no count)")
            continue
        name, count = found[1], int(found[2])
        ids = [(item_id, row["itemType"]) for item_id, row in items.items() if row["name"] == name]
        ids += [(item_id, "FURN") for item_id, row in furniture.items() if row["name"] == name]
        if len(ids) != 1:
            unresolved.append(f"{name} -> {[item_id for item_id, _ in ids]}")
            continue
        rows.append({"id": ids[0][0], "count": count, "type": ids[0][1]})
    return rows, unresolved


def _existing_rows(catalog):
    goods = list(catalog["monthlyGroup"]["packages"].values())
    for key in ("monthlySub", "levelGP", "oneTimeGP", "condtionTriggerGroup"):
        value = catalog.get(key, [])
        goods += value if isinstance(value, list) else list(value.values())
    return goods


def _tab(table, start, end):
    """The limited-time tab open at the pack's start that closes soonest after the pack, else the longest one."""
    tabs = [
        row for row in table["tabDisplayData"].values()
        if row["tabType"] == "TIMELY" and row["tabStartTime"] <= start <= row["tabEndTime"]
    ]
    covering = [row for row in tabs if row["tabEndTime"] >= end]
    if covering:
        return min(covering, key=lambda row: (row["tabEndTime"], -row["sortId"]))["tabId"]
    return max(tabs, key=lambda row: (row["tabEndTime"], row["sortId"]))["tabId"] if tabs else None


def _build(ctx, good_id, definition, sale, offer, table, catalog):
    """(row, missing) of one pack; a row with anything missing is printed, never written."""
    missing = []
    start, end, shop = sale if sale else (None, None, None)
    price = shop.get("price") if shop else None
    limit = shop.get("availCount") if shop else None
    if price is None:
        missing.append("price (no NORGIFT sale row in the shop table; announcements give none)")
    if limit is None and offer:
        limit = offer.limit
    elif offer and offer.limit is not None and offer.limit != limit:
        missing.append(f"limit (table {limit}, announcement {offer.limit})")
    if limit is None:
        missing.append("limit")
    carousel = _carousel(table, good_id)
    if start is None and offer:
        start, end = offer.window
    if start is None:
        missing.append("sale window")
    items, unresolved = [], []
    if offer is None or offer.contents is None:
        missing.append("contents (no announcement text names this pack; pass --text FILE)")
    else:
        items, unresolved = _contents(ctx, offer.contents)
        if unresolved:
            missing.append(f"items {'; '.join(unresolved)}")
    number = _number(good_id)
    store_id = 1000000 + number
    existing = _existing_rows(catalog)
    if any(row.get("storeId") == store_id for row in existing):
        missing.append(f"storeId ({store_id} is taken)")
    earlier = [row for row in catalog["oneTimeGP"]
               if row["goodId"].startswith("GP_Once_") and _number(row["goodId"]) < number]
    priority = max(earlier, key=lambda row: _number(row["goodId"]))["priority"] + 1 if earlier else 1
    tab = None if start is None else _tab(table, start, end)
    if start is not None and tab is None:
        missing.append("tab (the shop table has no limited-time tab open at the start)")
    ids = {item["id"] for item in items}
    special = {
        key: value for row in existing for key, value in row.get("specialItemInfos", {}).items() if key in ids
    }
    row = {
        "goodId": good_id, "giftPackageId": definition["giftPackageId"], "priority": priority,
        "displayName": definition["displayName"], "currencyUnit": "CASH", "currencyAvailableList": ["CASH"],
        "price": price, "originPrice": price, "discount": 0, "availCount": limit,
    }
    if shop and carousel:
        row["carouselWindow"] = True
    else:
        row["startDateTime"], row["endDateTime"] = start, end
    row |= {"items": items, "specialItemInfos": special, "tab": [tab], "storeId": store_id}
    return row, missing


def _check_saved(ctx, catalog, sales):
    """Saved one-time packs against the price and limit of their latest sale row."""
    agreeing = 0
    for row in catalog["oneTimeGP"]:
        offers = [shop for _, _, shop in sales.get(row["goodId"], ()) if shop]
        if not offers:
            continue
        table = offers[-1].get("price"), offers[-1].get("availCount")
        if (row["price"], row["availCount"]) == table:
            agreeing += 1
        else:
            ctx.problem(f"packs: {row['goodId']} {row['displayName']}: saved price/limit "
                        f"{row['price']}/{row['availCount']}, table {table[0]}/{table[1]}")
    ctx.say(f"packs: {agreeing} saved pack(s) agree with the table's price and limit")


def packs(ctx, wanted=(), texts=()):
    table = ctx.table(_SHOP_TABLE)
    definitions = table["shopGPDataDict"]
    sales = _sales(table)
    document = ctx.document(BUNDLES)
    catalog = document.data
    configured = {
        row["goodId"]: (row.get("startDateTime"), row.get("endDateTime"))
        for group in ("oneTimeGP", "chooseGroup", "conditionChooseGroup") for row in catalog[group]
    }
    _check_saved(ctx, catalog, sales)
    unknown = [good_id for good_id in wanted if good_id not in definitions]
    if unknown:
        ctx.problem(f"packs: not in shopGPDataDict: {', '.join(unknown)}")
    matched = _match_offers(ctx, _announcements(ctx, texts), definitions, sales, set(wanted), configured)

    if wanted:
        selected = [good_id for good_id in wanted if good_id in definitions]
    else:
        # On sale or coming by the table, announced, or newer than every pack the table has sold.
        sold = max((_number(good_id) for good_id in sales if good_id.startswith("GP_Once_")), default=0)
        selected = {
            good_id for good_id in definitions
            if good_id.startswith("GP_Once_")
            and (_number(good_id) > sold or any(end < 0 or end >= ctx.now for _, end, _ in sales.get(good_id, ())))
        } | set(matched)
        selected = sorted(selected - configured.keys(), key=lambda good_id: (good_id.rsplit("_", 1)[0], _number(good_id)))

    added = 0
    for good_id in selected:
        definition = definitions[good_id]
        label = f"{good_id} {definition['displayName']}"
        if good_id in configured:
            ctx.say(f"packs: {label}: already has a row")
            continue
        if _CHOOSE_ONE.match(good_id):
            ctx.problem(f"packs: {label} {_CHOOSE_NOTE}")
            continue
        sale = sales[good_id][-1] if sales.get(good_id) else None
        offer = matched.get(good_id)
        row, missing = _build(ctx, good_id, definition, sale, offer, table, catalog)
        if missing:
            ctx.problem(f"packs: {label}: not written, missing {'; '.join(missing)}")
            ctx.say(f"  partial row for data/{BUNDLES} oneTimeGP: {json.dumps(row, ensure_ascii=False)}")
            continue
        index = len(document.data["oneTimeGP"])
        template = document.node(["oneTimeGP", _template_index(document.data["oneTimeGP"], "carouselWindow" in row)])
        document.append(["oneTimeGP"], [row], template)
        catalog = document.data
        _record_pack(ctx, index, row, offer)
        ctx.say(f"packs: {label}: {row['price']} CASH x{row['availCount']}, {len(row['items'])} item(s)")
        added += 1
    ctx.say(f"packs: {added} pack(s) to add")


def _template_index(rows, carousel):
    """The last row of the wanted window form, whose layout the new row copies."""
    return max((index for index, row in enumerate(rows) if ("carouselWindow" in row) == carousel),
               default=len(rows) - 1)


def _record_pack(ctx, index, row, offer):
    target = f"/oneTimeGP/{index}"
    ctx.record(BUNDLES, f"{target}/items", "官方公告",
               f"{offer.source} (contents of {row['displayName']}; item ids from item_table and building_data; "
               "price and availCount from shop_client_table recommendList)", offer.fetched)
    for field in ("priority", "tab", "storeId"):
        ctx.record(BUNDLES, f"{target}/{field}", "生成",
                   f"{row['goodId']}: local payment id 1000000 + the pack number, priority after the previous "
                   "one-time pack, the limited-time tab that fits the sale window", offer.fetched)
