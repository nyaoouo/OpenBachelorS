"""Event shop shelves and trust boost operators from a PRTS event page."""

import re
from datetime import datetime
from urllib.parse import quote

from ...const import filepath
from .context import REWARDS, SHOPS
from .operators import editing_blocked
from .sources import CN_TIME


_RERUN_SUFFIX = re.compile(r"[·・]?\s*复刻$")
_HEADING = re.compile(r"^==\s*([^=\n]+?)\s*==\s*$", re.M)
_SHOP_LIST = re.compile(r"\{\{#invoke:EventShopList\|list")
_TRUST = re.compile(r"\{\{活动信赖获取提升干员(.*?)\n\}\}", re.S)
_AVATAR = r"\{\{干员头像(?:/[^|{}]*)?\|([^|{}]+)"
_TOKEN_SUFFIX = "的信物"


def _activity(ctx, activity_id):
    row = ctx.table(filepath.ACTIVITY_TABLE)["basicInfo"].get(activity_id)
    if row is None:
        ctx.problem(f"{activity_id} is not in activity_table")
    return row


def _day(timestamp):
    return datetime.fromtimestamp(timestamp, CN_TIME).strftime("%Y-%m-%d")


def _starts_on(page, day):
    found = re.search(r"\|\s*活动开始时间\s*=\s*(\d{4})-(\d\d?)-(\d\d?)", page.text)
    return found is not None and f"{found[1]}-{int(found[2]):02}-{int(found[3]):02}" == day


def event_page(ctx, activity_id, title=None):
    """The activity's PRTS page, identified by its name and its official start day."""
    basic = _activity(ctx, activity_id)
    if basic is None:
        return None
    day = _day(basic["startTime"])
    base = _RERUN_SUFFIX.sub("", basic["name"])
    year = day[:4]
    if title:
        titles = [title]
    elif basic["isReplicate"]:
        titles = [f"{base}{year}", f"{base}·复刻", f"{base}/复刻"]
    else:
        titles = [base, f"{base}{year}"]
    matches = {}
    for candidate in titles:
        page = ctx.sources.page(candidate)
        if page is not None and _starts_on(page, day):
            matches[page.title] = page
    if len(matches) != 1:
        ctx.problem(f"{activity_id} ({basic['name']}): {len(matches)} PRTS page(s) of {titles} start on {day}; "
                    "pass --page TITLE")
        return None
    return next(iter(matches.values()))


def _quotes(name):
    return re.sub("[“”＂]", '"', name)


def _index(rows):
    found = {}
    for key, name in rows:
        found.setdefault(_quotes(name), []).append(key)
    return found


class _Names:
    def __init__(self, ctx):
        self.ctx = ctx
        items = ctx.table(filepath.ITEM_TABLE)["items"]
        furniture = ctx.table(filepath.BUILDING_DATA)["customData"]["furnitures"]
        self.items = _index((key, row["name"]) for key, row in items.items())
        self.furniture = _index((key, row["name"]) for key, row in furniture.items())

    def resolve(self, text):
        """(description, [matching ids]) of one shop list item cell."""
        operators, characters = self.ctx.operators(), self.ctx.characters()
        if found := re.search(r"\{\{道具图标\|([^|{}]+)", text):
            name = found[1].strip()
            if name.endswith(_TOKEN_SUFFIX):
                owners = operators.get(name[:-len(_TOKEN_SUFFIX)], [])
                return name, [characters[char_id]["potentialItemId"] for char_id in owners]
            return name, self.items.get(_quotes(name), [])
        if found := re.search(r"\{\{家具\|([^|{}]+)", text):
            name = found[1].strip()
            return name, self.furniture.get(_quotes(name), [])
        if found := re.search(r"\{\{皮肤头像\|([^|{}]+)[^{}]*\}\}(.*)", text, re.S):
            name = found[1].strip()
            title = re.sub(r"'''.*?'''|<[^>]*>|\{\{[^{}]*\}\}", "", found[2]).strip()
            owners = operators.get(name, [])
            skins = self.ctx.table(filepath.SKIN_TABLE)["charSkins"]
            return f"{name} {title}", [
                skin_id for skin_id, skin in skins.items()
                if skin["charId"] in owners and skin["displaySkin"]["skinName"] == title
            ]
        return text[:60], []


def parse_shop(ctx, activity_id, page):
    """(shop name, groups of rows) of the page's one EventShopList, or None after reporting."""
    lists = list(_SHOP_LIST.finditer(page.text))
    if len(lists) != 1:
        ctx.problem(f"event-shop {activity_id}: {len(lists)} shop lists on {page.title}, expected one")
        return None
    headings = list(_HEADING.finditer(page.text, 0, lists[0].start()))
    body = page.text[lists[0].end():]
    start = body.find("data=")
    end = re.search(r"^\}\}[ \t]*$", body, re.M)
    if not headings or start < 0 or end is None or end.start() < start:
        ctx.problem(f"event-shop {activity_id}: the shop list on {page.title} has an unexpected layout")
        return None
    names = _Names(ctx)
    groups, problems = [], []
    for line in body[start + len("data="):end.start()].split("\n"):
        line = line.strip()
        if not line:
            continue
        cells = line.split(";;")
        if cells[0] == "C":  # a caption
            continue
        if cells[0] == "X":
            groups.append([])
            continue
        if cells[0] not in ("0", "1") or len(cells) < 4:
            problems.append(f"unreadable line {line[:80]!r}")
            continue
        text, limit, price = cells[1], cells[2].strip(), cells[3].strip()
        name, ids = names.resolve(text)
        if len(ids) != 1:
            problems.append(f"{name} -> {ids}")
            continue
        if limit == "∞":
            limit = "-1"
        if not re.fullmatch(r"-1|[1-9]\d*", limit) or not re.fullmatch(r"\d+", price):
            problems.append(f"{name}: stock {limit!r}, price {price!r}")
            continue
        limit, price = int(limit), int(price)
        counted = re.search(r"[×x]\s*(\d+)\s*'*\s*</small>", text)
        count = int(counted[1]) if counted else 1
        if not groups:
            groups.append([])
        if re.search(r"阶段商品\s*\d+", text):
            row = next((row for row in groups[-1] if row["id"] == ids[0] and "prices" in row), None)
            if limit != 1 or count != 1:
                problems.append(f"{name}: a price stage with stock {limit} and count {count}")
            elif row:
                row["prices"].append(price)
            else:
                groups[-1].append({"id": ids[0], "prices": [price]})
            continue
        row = {"id": ids[0], "price": price, "limit": limit}
        if count != 1:
            row["count"] = count
        groups[-1].append(row)
    groups = [group for group in groups if group]
    if problems or not groups:
        ctx.problem(f"event-shop {activity_id}: {page.title} (revid {page.revid}) has "
                    f"{len(problems)} row(s) this tool cannot read, so no shelf is written: {'; '.join(problems)}")
        return None
    return headings[-1][1], groups


def _row_key(row):
    price = tuple(row["prices"]) if "prices" in row else row["price"]
    return row["id"], price, row.get("limit"), row.get("count", 1)


def _shape(name, groups):
    return name, [[_row_key(row) for row in group] for group in groups]


def event_shop(ctx, activity_id, title=None):
    page = event_page(ctx, activity_id, title)
    if page is None or editing_blocked(ctx, page):
        return
    parsed = parse_shop(ctx, activity_id, page)
    if parsed is None:
        return
    name, groups = parsed
    ctx.say(f"event-shop {activity_id}: {page.title} revid {page.revid}, {name}, "
            f"{sum(map(len, groups))} row(s) in {len(groups)} group(s)")
    document = ctx.document(SHOPS)
    saved = document.data.get(activity_id)
    entry = {"name": name, "source": f"https://prts.wiki/w/{page.title.replace(' ', '_')}#{name}", "groups": groups}
    if saved is None:
        document.append([], [(activity_id, entry)])
    elif _shape(saved["name"], saved["groups"]) == _shape(name, groups):
        ctx.say(f"event-shop {activity_id}: the saved shelf agrees with PRTS")
        return
    else:
        ours = {_row_key(row) for group in saved["groups"] for row in group}
        theirs = {_row_key(row) for group in groups for row in group}
        detail = (f"name {saved['name']} / {name}; only ours {sorted(ours - theirs, key=str)}; "
                  f"only PRTS {sorted(theirs - ours, key=str)}")
        if not ctx.replace:
            ctx.problem(f"event-shop {activity_id}: the saved shelf differs from PRTS ({detail}); "
                        "--replace takes PRTS")
            return
        ctx.say(f"event-shop {activity_id}: replacing the saved shelf ({detail})")
        document.replace([activity_id], entry)
    source = (f"PRTS {page.title} https://prts.wiki/w/{quote(page.title)} revid {page.revid}, section {name}: the "
              f"EventShopList block, {sum(map(len, groups))} rows in page order")
    ctx.record(SHOPS, f"/{activity_id}", "官方公告", source, page.fetched, replaces=True)


def trust_boost(ctx, activity_id, title=None):
    page = event_page(ctx, activity_id, title)
    if page is None or editing_blocked(ctx, page):
        return
    blocks = _TRUST.findall(page.text)
    names = re.findall(_AVATAR, blocks[0]) if len(blocks) == 1 else []
    if not names:
        ctx.problem(f"trust-boost {activity_id}: {page.title} has no single 活动信赖获取提升干员 list")
        return
    operators = ctx.operators()
    bad = [f"{name} -> {operators.get(name, [])}" for name in names if len(operators.get(name, [])) != 1]
    if bad:
        ctx.problem(f"trust-boost {activity_id}: operator name(s) without exactly one id: {', '.join(bad)}")
        return
    ids = [operators[name][0] for name in names]
    ctx.say(f"trust-boost {activity_id}: {page.title} revid {page.revid}: {' '.join(names)}")
    document = ctx.document(REWARDS)
    data = document.data
    entry = data.get(activity_id)
    if entry is None:
        # The layout of an entry that holds the list alone, when there is one.
        template = next((document.node([key]) for key, value in data.items() if set(value) == {"favorOperators"}), None)
        document.append([], [(activity_id, {"favorOperators": ids})], template)
    elif "favorOperators" not in entry:
        document.append([activity_id], [("favorOperators", ids)])
    elif set(entry["favorOperators"]) == set(ids):
        ctx.say(f"trust-boost {activity_id}: the saved list agrees with PRTS")
        return
    elif not ctx.replace:
        ctx.problem(f"trust-boost {activity_id}: ours {[ctx.name_of(i) for i in entry['favorOperators']]}, "
                    f"PRTS {names}; --replace takes PRTS")
        return
    else:
        document.replace([activity_id, "favorOperators"], ids)
    source = (f"PRTS {page.title} https://prts.wiki/w/{quote(page.title)} revid {page.revid}: the "
              "活动信赖获取提升干员 list")
    ctx.record(REWARDS, f"/{activity_id}/favorOperators", "官方公告", source, page.fetched, replaces=True)


def side_stories(ctx, ahead=60 * 86400):
    """Ids of the side story events that are live or start within `ahead` seconds."""
    return sorted(
        activity_id for activity_id, row in ctx.table(filepath.ACTIVITY_TABLE)["basicInfo"].items()
        if row["startTime"] <= ctx.now + ahead and row["rewardEndTime"] > ctx.now
        and (row.get("displayType") == "SIDESTORY" or re.fullmatch(r"TYPE_ACT(9D0|\d+SIDE)", row["type"]))
    )
