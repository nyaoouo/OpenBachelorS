"""rogue_1 傀影与猩红孤钻: a personal review in the original bulletin reader."""
from datetime import datetime
from html import escape
from urllib.parse import parse_qs, urlsplit

from ....util.faketime import faketime
from ....util.player_data import PlayerData
from ....util.web_player import WebPlayerError, resolve_web_player
from ..game import roguelike_theme
from ..medals import ARCHIVE_ATTAINED
from ..player_summary import RECORDS, review_page


THEME = "rogue_1"
NOTICE = {
    "cid": "local", "title": "个人统计", "sticky": True, "category": 1, "updatedAt": 0,
}


def _content(player_data):
    rogue = player_data["rlv2"]
    if "outer" not in rogue or THEME not in rogue["outer"]:
        return "<p>尚无探索记录。</p>"
    outer = rogue["outer"][THEME]
    record = outer["record"].copy()
    counts = record["endingCnt"]
    relics = outer["collect"].copy().get("relic", {})
    found = sum(row["state"] == ARCHIVE_ATTAINED for row in relics.values())
    lines = [
        "傀影与猩红孤钻 · 本地记录",
        f'常规探索次数　{sum(record["modeCnt"].values())}　　已获得收藏品　{found}',
    ]
    endings = roguelike_theme(THEME)["endings"]
    for key, row in endings:
        wins = sum(values.get(key, 0) for values in counts.values())
        lines.append(f'{row["name"]}　{wins} 次')
    stats = player_data.extra_save.save_obj.get(RECORDS, {}).get(THEME)
    if stats:
        lines.extend([
            "自启用统计以来",
            f'经过节点　{stats.get("node", 0)}　　消耗希望　{stats.get("hope", 0)}　　进阶　{stats.get("upgrade", 0)}',
        ])
    if record.get("history"):
        lines.append("最近探索")
        for row in reversed(record["history"]):
            ending = row["ending"]
            result = endings[ending]["name"] if ending in endings else "未达成结局"
            lines.append(f'{row["seed"]}　{result}')
    return "".join(f"<p>{escape(line)}</p>" for line in lines)


async def _detail(request):
    # This early reader does not pass the account to bulletin requests.
    source = urlsplit(request.headers.get("referer", ""))
    token = None
    if (source.scheme, source.netloc) == (request.url.scheme, request.url.netloc):
        token = parse_qs(source.query).get("u8_token", [None])[0]
    try:
        resolve_web_player(token)
    except WebPlayerError:
        content = "<p>请从游戏中打开本页查看个人统计。</p>"
    else:
        content = _content(await PlayerData.create(player_id=token))
    return {**NOTICE, "header": NOTICE["title"], "content": content}


def _notice():
    return {**NOTICE, "displayTime": datetime.fromtimestamp(faketime()).date().isoformat()}


ENTRY = review_page(THEME, notice=_notice, detail=_detail)
