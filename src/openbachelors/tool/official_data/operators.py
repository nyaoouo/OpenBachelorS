"""Release times, the standard roster, and pool rate-ups."""

import re
from datetime import datetime
from urllib.parse import quote

from ...const import filepath
from .context import GACHA, RELEASES, SUPPLEMENTS
from .sources import CN_TIME


ROSTER = "normal_avail_char_info"
STANDARD, KERNEL = "标准寻访", "中坚寻访"
_STANDARD_PAGE = "卡池一览/常驻标准寻访/{year}"
_LIMITED_PAGE = "卡池一览/限时寻访"
_OVERVIEW_PAGE = "卡池一览"
# Official rate-up share of each rarity, and the operator counts a rule may feature.
_SHARES = {
    "SINGLE": {"TIER_6": (0.5, {1}), "TIER_5": (0.5, {2})},
    "DOUBLE": {"TIER_6": (0.5, {2}), "TIER_5": (0.5, {3})},
    "CLASSIC_DOUBLE": {"TIER_6": (0.5, {2}), "TIER_5": (0.5, {3})},
    "LIMITED": {"TIER_6": (0.7, {2}), "TIER_5": (0.5, {1}), "TIER_4": (0.2, {0, 1})},
    "LINKAGE": {"TIER_6": (0.5, {1}), "TIER_5": (0.5, {1, 2})},
}
_MATCH_SECONDS = 6 * 3600
_OVERRIDE_MARK = "寻访池内只有以上{star}★干员"
_EDITING = re.compile(r"\{\{\s*编辑中\s*[|}]")


def editing_blocked(ctx, page):
    """Report a page PRTS marks as being edited, unless a human has accepted it."""
    if not _EDITING.search(page.text) or ctx.accept_editing:
        return False
    ctx.problem(f"PRTS page {page.title} (revid {page.revid}) is tagged 编辑中; nothing is written from it. "
                "Check it, then pass --accept-editing")
    return True


def releases(ctx):
    rows, url, fetched = ctx.obtain_rows()
    listed = {}
    for row in rows:
        listed.setdefault(row["charId"], set()).add(row["onlineTime"] or "")
    document = ctx.document(RELEASES)
    data = document.data
    if data.get("schema") != 1:
        ctx.problem(f"data/{RELEASES}: unknown schema {data.get('schema')!r}")
        return
    saved = data["operators"]
    added, unlisted = {}, []
    for char_id in sorted({char_id for ids in ctx.operators().values() for char_id in ids}):
        times = listed.get(char_id)
        name = f"{ctx.name_of(char_id)} ({char_id})"
        if times is None:
            if char_id not in saved:
                ctx.problem(f"releases: {name} has no row on PRTS")
            else:
                unlisted.append(name)
            continue
        value = None
        if len(times) == 1:
            try:
                parsed = datetime.strptime(next(iter(times)), "%Y-%m-%d %H:%M:%S")
                value = parsed.replace(tzinfo=CN_TIME).isoformat()
            except ValueError:
                pass
        if value is None:
            ctx.problem(f"releases: {name}: unexpected PRTS online time {sorted(times)}")
        elif char_id not in saved:
            added[char_id] = value
        elif saved[char_id] != value:
            if ctx.replace:
                document.replace(["operators", char_id], value)
                _record_release(ctx, char_id, url, fetched)
            else:
                ctx.problem(f"releases: {name}: ours {saved[char_id]}, PRTS {value}; --replace takes PRTS")
    if added:
        document.insert_sorted(["operators"], added)
        for char_id in sorted(added):
            _record_release(ctx, char_id, url, fetched)
    ctx.say(f"releases: {len(added)} operator(s) to add")
    if unlisted:
        ctx.say(f"releases: {len(unlisted)} saved row(s) PRTS does not list, kept: {', '.join(unlisted[:10])}")


def _record_release(ctx, char_id, url, fetched):
    ctx.record(RELEASES, f"/operators/{char_id}", "官方公告",
               f"PRTS cargo char_obtain.cnOnlineTime ({url}), time as PRTS gives it (CST)", fetched, replaces=True)


def rosters(ctx):
    """Bring the stored standard roster up to PRTS; the server reads the Kernel one from the character table."""
    rows, url, fetched = ctx.obtain_rows()
    methods = {}
    for row in rows:
        words = set(re.split(r"[\s、,，]+", (row["method"] or "").strip()))
        methods.setdefault(row["charId"], set()).update(words)
    characters = ctx.characters()
    document = ctx.document(GACHA)
    data = document.data
    listed = {char_id for char_id, words in methods.items() if STANDARD in words and char_id in characters}
    ours = sum(len(tier["char_id_lst"]) for tier in data[ROSTER].values())
    if len(listed) < ours * 0.8:
        ctx.problem(f"rosters: PRTS lists only {len(listed)} operators for {STANDARD} against our {ours}; "
                    "the cargo values look wrong, nothing is written")
        return
    pending = sorted(char_id for char_id, words in methods.items()
                     if char_id not in characters and words & {STANDARD, KERNEL})
    if pending:
        ctx.say(f"rosters: not in the local character table yet, skipped: {', '.join(pending)}")
    kernel = {char_id for char_id, row in characters.items() if row["classicPotentialItemId"]}
    for char_id, words in sorted(methods.items()):
        if char_id in characters and (KERNEL in words) != (char_id in kernel):
            ctx.say(f"rosters: {ctx.name_of(char_id)} ({char_id}): PRTS and the Kernel token in the character table "
                    "disagree about the Kernel roster; the server follows the token")

    joined, changes = set(), 0
    for tier_name, tier in data[ROSTER].items():
        ours = tier["char_id_lst"]
        wanted = {char_id for char_id in listed if characters[char_id]["rarity"] == tier_name}
        for index, char_id in reversed(list(enumerate(ours))):
            if char_id in wanted:
                continue
            if char_id not in kernel and KERNEL not in methods.get(char_id, ()):
                ctx.problem(f"rosters: {ctx.name_of(char_id)} ({char_id}) is in {ROSTER} but PRTS lists it for "
                            f"neither roster ({sorted(methods.get(char_id, ()))}); kept")
                continue
            path = f"/{ROSTER}/{tier_name}/char_id_lst"
            document.delete([ROSTER, tier_name, "char_id_lst"], index)
            ctx.shift_provenance(GACHA, path, index)
            ctx.record(GACHA, path, "推断",
                       f"{ctx.name_of(char_id)} {char_id} left this roster: PRTS cargo char_obtain.obtainMethod "
                       f"no longer lists {STANDARD} ({url})", fetched)
            ctx.say(f"rosters: {ctx.name_of(char_id)} leaves {ROSTER}")
            changes += 1
        new = sorted(wanted - set(ours))
        start = len(document.data[ROSTER][tier_name]["char_id_lst"])
        document.append([ROSTER, tier_name, "char_id_lst"], new)
        for index, char_id in enumerate(new, start):
            ctx.record(GACHA, f"/{ROSTER}/{tier_name}/char_id_lst/{index}", "推断",
                       f"{ctx.name_of(char_id)} {char_id}: PRTS cargo char_obtain.obtainMethod lists {STANDARD} "
                       f"({url})", fetched)
            ctx.say(f"rosters: {ctx.name_of(char_id)} joins {ROSTER}")
            joined.add(char_id)
        changes += len(new)
    for char_id in listed:
        if characters[char_id]["rarity"] not in data[ROSTER]:
            ctx.problem(f"rosters: {ctx.name_of(char_id)} has a rarity {ROSTER} has no list for")
    ctx.say(f"rosters: {changes} change(s)")
    _drop_supplements(ctx, joined | kernel, url, fetched)


def _drop_supplements(ctx, joined, url, fetched):
    document = ctx.document(SUPPLEMENTS)
    for role, ids in document.data.items():
        dropped = []
        for index, char_id in reversed(list(enumerate(ids))):
            if char_id in joined:
                document.delete([role], index)
                dropped.append(f"{ctx.name_of(char_id)} {char_id}")
                ctx.say(f"rosters: {ctx.name_of(char_id)} leaves the {role} supplement")
        if dropped:
            ctx.record(SUPPLEMENTS, f"/{role}", "推断",
                       f"Removal of {', '.join(sorted(dropped))}: PRTS cargo char_obtain.obtainMethod now lists them "
                       f"for a roster ({url})", fetched)


def _pools(ctx):
    return {pool["gachaPoolId"]: pool for pool in ctx.table(filepath.GACHA_TABLE)["gachaPoolClient"]}


def _rows_of(text):
    """(open timestamp, link names, [cell after the time, ...]) of each dated row of a 卡池一览 table."""
    for chunk in re.split(r"\n\|-[^\n]*(?=\n)", text):
        lines = chunk.strip().split("\n")
        dated = next(((index, match) for index, line in enumerate(lines)
                      if (match := re.match(r"\|\s*(\d{4}-\d\d-\d\d \d\d:\d\d)\s*~", line))), None)
        if dated is None:
            continue
        index, match = dated
        cells = []
        for line in lines[index + 1:]:
            if line.startswith("|}"):
                break
            if line.startswith("|"):
                cells.append(line)
            elif cells:
                cells[-1] += "\n" + line
        opened = datetime.strptime(match[1], "%Y-%m-%d %H:%M").replace(tzinfo=CN_TIME)
        links = set(re.findall(r"\[\[(?:寻访模拟/)?([^\[\]|:]+)(?:\||\]\])", "\n".join(lines[:index])))
        yield int(opened.timestamp()), links, cells


def _cell_names(cell):
    names = []
    for body in re.findall(r"\{\{干员头像(?:/[^|{}]*)?\|([^{}]*)\}\}", cell):
        name = next((part.strip() for part in body.split("|") if "=" not in part and part.strip()), None)
        if name:
            names.append(name)
    return names


def _resolve_row(ctx, pool_id, cells):
    """{rarity: [charId]} of a row's first two cells, or None after reporting what did not resolve."""
    by_tier, bad = {}, []
    operators = ctx.operators()
    for cell in cells[:2]:
        for name in _cell_names(cell):
            ids = operators.get(name, [])
            if len(ids) != 1:
                bad.append(f"{name} -> {ids}")
                continue
            tier = by_tier.setdefault(ctx.characters()[ids[0]]["rarity"], [])
            if ids[0] not in tier:
                tier.append(ids[0])
    if bad:
        ctx.problem(f"rate-ups: {pool_id}: operator name(s) without exactly one id: {', '.join(bad)}")
        return None
    return by_tier


def _rate_up(ctx, pool_id, rule, by_tier):
    shares = _SHARES[rule]
    counts = {tier: len(ids) for tier, ids in by_tier.items()}
    if set(counts) - set(shares) or any(counts.get(tier, 0) not in allowed for tier, (_, allowed) in shares.items()):
        ctx.problem(f"rate-ups: {pool_id}: a {rule} pool with {counts} featured operators is not an expected shape")
        return None
    return {
        tier: {"char_id_lst": by_tier[tier], "percent": share / len(by_tier[tier])}
        for tier, (share, _) in shares.items() if tier in by_tier
    }


def _pool_page(ctx, rule, year):
    if rule == "DOUBLE":
        page = ctx.sources.page(_STANDARD_PAGE.format(year=year))
        return page or ctx.sources.page(_OVERVIEW_PAGE)
    return ctx.sources.page(_LIMITED_PAGE)


def _match_row(ctx, pool, pools):
    """(row cells, page) of the one PRTS row of this pool, or None after reporting."""
    pool_id, rule, opened = pool["gachaPoolId"], pool["gachaRuleType"], pool["openTime"]
    year = datetime.fromtimestamp(opened, CN_TIME).year
    page = _pool_page(ctx, rule, year)
    if page is None:
        ctx.problem(f"rate-ups: {pool_id}: PRTS has no pool list for {rule} {year} yet")
        return None
    rows = [row for row in _rows_of(page.text) if abs(row[0] - opened) <= _MATCH_SECONDS]
    named = [row for row in rows if pool["gachaPoolName"] in row[1]]
    rows = named or rows
    if rule == "LIMITED" and pool["limitParam"]:
        limited = ctx.name_of(pool["limitParam"]["limitedCharId"])
        rows = [row for row in rows if row[2] and limited in _cell_names(row[2][0])]
    elif rule in _SHARES and len(rows) > 1:
        rows = [row for row in rows
                if len(row[2]) >= 2 and len(_cell_names(row[2][0])) in _SHARES[rule]["TIER_6"][1]]
    peers = [other for other in pools.values()
             if other["gachaRuleType"] == rule and abs(other["openTime"] - opened) <= _MATCH_SECONDS]
    if len(rows) != 1 or len(peers) > 1 and not named:
        ctx.problem(f"rate-ups: {pool_id} ({pool['gachaPoolName']}, {_when(opened)}): {len(rows)} row(s) on "
                    f"{page.title} and {len(peers)} {rule} pool(s) open then; cannot match one to one")
        return None
    if editing_blocked(ctx, page):
        return None
    return rows[0][2], page


def _when(timestamp):
    return datetime.fromtimestamp(timestamp, CN_TIME).strftime("%Y-%m-%d %H:%M")


def _page_source(page):
    return f"PRTS {page.title} https://prts.wiki/w/{quote(page.title)} revid {page.revid}"


def _override(ctx, pool, pools, data):
    """Write override_avail_char_info when the list says the pool holds only the named operators."""
    pool_id = pool["gachaPoolId"]
    found = _match_row(ctx, pool, pools)
    if found is None:
        return
    cells, page = found
    stars = {"TIER_6": 6, "TIER_5": 5}
    marked = [(tier, cell) for tier, cell in zip(stars, cells) if _OVERRIDE_MARK.format(star=stars[tier]) in cell]
    if not marked:
        ctx.say(f"rate-ups: {pool_id}: PRTS does not say the pool is limited to a list; nothing to write")
        return
    by_tier = _resolve_row(ctx, pool_id, [cell for _, cell in marked])
    if by_tier is None:
        return
    if set(by_tier) != {tier for tier, _ in marked}:
        ctx.problem(f"rate-ups: {pool_id}: the listed operators' rarities {sorted(by_tier)} do not match the marks")
        return
    value = {
        tier: {"char_id_lst": by_tier[tier], "total_percent": data["normal_avail_char_info"][tier]["total_percent"]}
        for tier, _ in marked
    }
    ctx.document(GACHA).append(["override_avail_char_info"], [(pool_id, value)])
    ctx.record(GACHA, f"/override_avail_char_info/{pool_id}", "官方公告",
               f"{_page_source(page)}, the row opening {_when(pool['openTime'])}: only the listed operators are in "
               "the pool; rarity totals as the standard roster", page.fetched, replaces=True)


def _kernel_rate_up(ctx, pool):
    meta = pool["dynMeta"] or {}
    keys = ("main6RarityCharId", "sub6RarityCharId", "rare5CharList")
    if any(key not in meta for key in keys):
        ctx.problem(f"rate-ups: {pool['gachaPoolId']}: the table's dynMeta does not name the featured operators")
        return None
    ids = {"TIER_6": [meta[keys[0]], meta[keys[1]]], "TIER_5": list(meta[keys[2]])}
    for tier, chars in ids.items():
        for char_id in chars:
            if char_id not in ctx.characters() or ctx.characters()[char_id]["rarity"] != tier:
                ctx.problem(f"rate-ups: {pool['gachaPoolId']}: {char_id} is not a known {tier} operator")
                return None
    return _rate_up(ctx, pool["gachaPoolId"], "CLASSIC_DOUBLE", ids)


def rate_ups(ctx, wanted=()):
    pools = _pools(ctx)
    data = ctx.document(GACHA).data
    unknown = [pool_id for pool_id in wanted if pool_id not in pools]
    if unknown:
        ctx.problem(f"rate-ups: not in gacha_table: {', '.join(unknown)}")
    selected = [pools[pool_id] for pool_id in wanted if pool_id in pools]
    if not wanted:
        selected = sorted((pool for pool in pools.values() if pool["endTime"] >= ctx.now),
                          key=lambda pool: pool["openTime"])
    added = 0
    for pool in selected:
        pool_id, rule = pool["gachaPoolId"], pool["gachaRuleType"]
        if rule == "NORMAL":
            if pool_id not in data["override_avail_char_info"]:
                _override(ctx, pool, pools, data)
                added += pool_id in ctx.document(GACHA).data["override_avail_char_info"]
            elif wanted:
                ctx.say(f"rate-ups: {pool_id}: already has a row")
            continue
        if rule not in _SHARES:
            if rule == "CLASSIC" and pool_id not in data["up_char_info"]:
                ctx.problem(f"rate-ups: {pool_id}: rule CLASSIC is not handled")
            elif wanted:
                ctx.say(f"rate-ups: {pool_id}: rule {rule} takes no up_char_info row")
            continue
        if rule == "LIMITED" and pool_id not in data["limit_info"]:
            limited = pool["limitParam"]["limitedCharId"] if pool["limitParam"] else None
            ctx.problem(f"rate-ups: {pool_id}: add limit_info by hand (limited_char_id {limited}; the weight-up "
                        "operators are in no source this tool reads)")
        if pool_id in data["up_char_info"]:
            if wanted:
                ctx.say(f"rate-ups: {pool_id}: already has a row")
            continue
        if rule == "CLASSIC_DOUBLE":
            value = _kernel_rate_up(ctx, pool)
            if value is None:
                continue
            kind, fetched = "生成", datetime.fromtimestamp(ctx.now, CN_TIME).date().isoformat()
            source = f"gacha_table dynMeta of {pool_id}; shares by the {rule} rule"
        else:
            found = _match_row(ctx, pool, pools)
            if found is None:
                continue
            cells, page = found
            by_tier = _resolve_row(ctx, pool_id, cells)
            value = None if by_tier is None else _rate_up(ctx, pool_id, rule, by_tier)
            if value is None:
                continue
            kind, fetched = "推断", page.fetched
            source = (f"{_page_source(page)}, the row opening {_when(pool['openTime'])}; shares by the {rule} rule")
        ctx.document(GACHA).append(["up_char_info"], [(pool_id, value)])
        ctx.record(GACHA, f"/up_char_info/{pool_id}", kind, source, fetched, replaces=True)
        ctx.say(f"rate-ups: {pool_id}: " + "; ".join(
            f"{tier} {' '.join(ctx.name_of(char_id) for char_id in row['char_id_lst'])}" for tier, row in value.items()))
        added += 1
    ctx.say(f"rate-ups: {added} pool row(s) to add")
