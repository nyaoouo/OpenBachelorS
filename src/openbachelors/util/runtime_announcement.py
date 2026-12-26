import html
import re
from datetime import timedelta, timezone
from pathlib import Path
from random import Random

from ..const.filepath import ROGUELIKE_TOPIC_TABLE, SANDBOX_PERM_TABLE
from .const_json_loader import const_json_loader


ANNOUNCEMENT_JSON = "data/announcement.json"
BANNER_PATH = "/gameBulletin/banner"
BANNER_ROOT = Path(__file__).parents[1] / "web" / "bulletin"
CHINA_TIME = timezone(timedelta(hours=8))
CATEGORIES = (("new", "更新"), ("fix", "修复"), ("issue", "已知问题"))
SYSTEMS = ("集成战略", "生息演算", "卫戍协议", "保全派驻", "危机合约", "基建", "后台", "启动器")
GENERAL = "综合"
# 1rem is 160px on a 1920x1080 screen, as on the official page; the floor keeps touch targets at 40px on phones.
PAGE_STYLE = """
* { box-sizing: border-box; }
html { font-size: max(76.2px, min(8.3333vw, 14.8148vh)); }
html, body { height: 100%; margin: 0; overflow: hidden; background: transparent; }
body {
  display: flex; align-items: center; justify-content: center;
  font: max(14px, .15rem)/1.4 "PingFang SC", "Noto Sans CJK SC", "Microsoft YaHei", system-ui, sans-serif;
  color: #1c1c1c; -webkit-tap-highlight-color: transparent;
}
h1, h2, ul { margin: 0; padding: 0; list-style: none; font-size: inherit; font-weight: inherit; }
button { padding: 0; border: 0; background: none; color: inherit; font: inherit; cursor: pointer; }
button:focus-visible { outline: .02rem solid #fff; outline-offset: .02rem; }
[hidden] { display: none !important; }
.panel {
  position: relative; display: flex; flex-direction: column;
  width: 10.85rem; height: 5.625rem; max-height: calc(100vh - .42rem);
  max-width: calc(100vw - .6rem - 2 * max(env(safe-area-inset-left, 0px), env(safe-area-inset-right, 0px)));
  box-shadow: 0 .14rem .14rem rgba(9, 2, 4, .75);
}
.close {
  position: absolute; z-index: 2; top: -.175rem; right: -.13rem; width: .53125rem; height: .53125rem;
  border-radius: 50%; background: #595959; box-shadow: 0 0 .2rem rgba(0, 0, 0, .5);
}
.close:active { background: #3e3e3e; }
.close::before, .close::after {
  content: ""; position: absolute; top: 50%; left: 50%; width: .275rem; height: .0375rem;
  background: #bfbfbf; transform: translate(-50%, -50%) rotate(45deg);
}
.close::after { transform: translate(-50%, -50%) rotate(-45deg); }
.grain { position: relative; }
.grain::before {
  content: ""; position: absolute; top: 0; right: 0; bottom: 0; width: 45%; pointer-events: none;
  background:
    linear-gradient(118deg, transparent 38%, rgba(0, 0, 0, .55) 38.5% 46%, transparent 47% 63%, rgba(0, 0, 0, .5) 64% 67%, transparent 68%),
    linear-gradient(152deg, transparent 48%, rgba(190, 180, 170, .28) 48.5% 49.5%, transparent 50% 70%, rgba(190, 180, 170, .22) 70.5% 73%, transparent 73.5%),
    radial-gradient(rgba(200, 190, 180, .4) 30%, transparent 34%) 0 0/4px 4px;
  -webkit-mask: linear-gradient(90deg, transparent, #000); mask: linear-gradient(90deg, transparent, #000);
}
.tabs {
  z-index: 1; flex: none; display: flex; align-items: flex-end; height: .84rem; padding: 0 .5rem 0 2.675rem;
  background: rgba(0, 0, 0, .9);
}
.tab {
  position: relative; display: flex; align-items: center; justify-content: center;
  flex: 0 1 1.925rem; height: .525rem; padding-left: .5rem;
  border: .0125rem solid #878787; border-bottom: 0; border-radius: .05rem .05rem 0 0;
  background: #2d2d2d; color: #ededed; font-size: max(14px, .2rem); white-space: nowrap;
}
.tab + .tab { margin-left: .13rem; }
.tab svg { position: absolute; left: .04rem; top: .03rem; width: .46rem; height: .46rem; fill: #666; }
.tab b { margin-left: .3em; font-size: max(14px, .15rem); font-weight: 400; opacity: .75; }
.tab.cur { border-color: #d0d0d0; background: #cdcdcd; color: #444; }
.tab.cur::after {
  content: ""; position: absolute; top: 99%; left: 50%; margin-left: -.05rem;
  border: .05rem solid transparent; border-top: .1rem solid #cdcdcd; border-bottom: 0;
}
.tab:disabled { opacity: .4; cursor: default; }
.main { position: relative; flex: 1; min-height: 0; display: flex; overflow: hidden; background: rgba(49, 49, 49, .9); }
.mark { position: absolute; left: -.55rem; bottom: .08rem; width: 2.7rem; height: 2.7rem; fill: #fff; opacity: .13; }
.rail {
  position: relative; flex: none; width: 2.675rem; margin: .2375rem 0; padding: .05rem 0 .7rem .3125rem;
  overflow-y: auto; overscroll-behavior: none;
  -webkit-mask: linear-gradient(#000 80%, transparent); mask: linear-gradient(#000 80%, transparent);
}
.rail::-webkit-scrollbar { display: none; }
.rel {
  position: relative; display: flex; align-items: center; width: 2.06875rem; height: .525rem;
  scroll-margin-bottom: .7rem;
  border: 1px solid rgba(255, 255, 255, .9); background: rgba(49, 49, 49, .9); color: #fff;
  box-shadow: 0 .056rem .056rem rgba(0, 0, 0, .4);
}
.rel + .rel { margin-top: .175rem; }
.day {
  position: relative; flex: none; width: .44rem; height: .4rem; margin: 0 .05rem;
  border-radius: .03rem; background: #898989; font-size: max(12px, .115rem); line-height: 1;
}
.day::before {
  content: ""; position: absolute; right: .05rem; bottom: .17rem; width: .23rem; height: .0125rem;
  background: #c4c4c4; transform: rotate(-45deg);
}
.day b { position: absolute; top: .025rem; left: .03rem; font-size: .2rem; font-weight: 400; letter-spacing: -.05em; }
.day i { position: absolute; right: .025rem; bottom: .025rem; font-style: normal; }
.sum {
  position: relative; flex: 1; border-left: .0125rem solid #898989;
  font-size: max(14px, .175rem); line-height: 1.15; text-align: center;
}
.sum span { display: block; }
.rel.cur { border-color: transparent; background: none; color: #313131; box-shadow: none; }
.rel.cur::before {
  content: ""; position: absolute; top: -1px; bottom: -1px; left: -1px; width: 2.225rem;
  background: linear-gradient(100deg, #cfcfcf 45%, #e2e2e2 70%, #d3d3d3 71% 78%, #e6e6e6 79%);
  -webkit-clip-path: polygon(0 0, 93% 0, 100% 50%, 93% 100%, 0 100%); clip-path: polygon(0 0, 93% 0, 100% 50%, 93% 100%, 0 100%);
}
.rel.cur .day { background: #313131; color: #fff; }
.rel.cur .day::before { background: #898989; }
.rel.cur .sum { border-color: #313131; }
.rel.unread:not(.cur)::after {
  content: "NEW"; position: absolute; top: -.045rem; right: -.06rem; padding: 0 .05rem;
  background: #c82a36; color: #fff; font-size: max(12px, .12rem); font-weight: 700; line-height: 1.35;
}
.paper {
  position: relative; flex: 1; min-width: 0; margin: .2875rem .43125rem .2875rem .0125rem; padding: .21rem;
  overflow-y: auto; overscroll-behavior: none; background: #d0d0cf; box-shadow: 0 .056rem .056rem rgba(0, 0, 0, .4);
}
.paper::-webkit-scrollbar { width: .075rem; }
.paper::-webkit-scrollbar-thumb { border: .025rem solid #d0d0cf; background: #a6a6a5; }
.title {
  display: flex; align-items: center; justify-content: space-between; min-height: .4375rem; padding: 0 .1rem 0 .0625rem;
  background: #535353 linear-gradient(90deg, #414141, #4b4b4b); color: #fff; font-size: .25rem; line-height: 1.1;
}
.title small { position: relative; font-size: max(14px, .14rem); color: #e2e2e2; }
.subject {
  display: table; margin: .15rem 0 .05rem; padding: .01rem .16rem .01rem .08rem; background: #313131; color: #fff;
  -webkit-clip-path: polygon(0 0, calc(100% - .09rem) 0, 100% 50%, calc(100% - .09rem) 100%, 0 100%);
  clip-path: polygon(0 0, calc(100% - .09rem) 0, 100% 50%, calc(100% - .09rem) 100%, 0 100%);
}
.subject::before { content: ""; display: inline-block; width: .05rem; height: .8em; margin-right: .06rem; vertical-align: -.06em; background: #cdcdcd; }
.fix .subject::before { background: #57b98a; }
.issue .subject::before { background: #e8a33a; }
.banner { display: block; width: 100%; aspect-ratio: 25 / 8; margin-top: .1rem; background: #313131; }
.items li { position: relative; margin-top: .3em; padding-left: 1.1em; overflow-wrap: anywhere; }
.items li::before { content: "◆"; position: absolute; left: 0; color: #6b6b6b; font-size: .8em; line-height: 1.75; }
.foot { margin: .15rem 0 0; padding-top: .1rem; border-top: 1px solid #aaa7a0; color: #4c4c4c; }
@media (max-height: 514px) {
  .tabs { height: .66rem; }
  .rail { margin: .1rem 0; }
  .paper { margin: .15rem .2rem .15rem .0125rem; padding: .15rem; }
}
"""
PAGE_ICONS = """<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>
<symbol id="ic-new" viewBox="0 0 24 24"><path d="M12 1l10 10h-6v5H8v-5H2zM8 18h8v2H8zM8 22h8v1H8z"/></symbol>
<symbol id="ic-fix" viewBox="0 0 24 24"><path d="M22 6l-4 4-4-1-1-4 4-4a7 7 0 0 0-8 9L1 18l5 5 8-8a7 7 0 0 0 8-9z"/></symbol>
<symbol id="ic-issue" viewBox="0 0 24 24"><path fill-rule="evenodd" d="M12 1l12 21H0zM11 8v7h2V8zM11 17v2h2v-2z"/></symbol>
<symbol id="ic-mark" viewBox="0 0 100 100"><path fill-rule="evenodd" d="M50 2l48 84H2zM50 14L14 77h72z"/><path d="M34 40h32v8H34zM29 51h42v8H29zM24 62h52v8H24z"/><text x="50" y="98" font-size="10.5" font-weight="700" text-anchor="middle" textLength="96">LOCAL SERVER</text></symbol>
</defs></svg>"""
PAGE_SCRIPT = """<script>
function post(type) {
    if (window.__JSBridge__ && typeof window.__JSBridge__.postMessage === "function") {
        window.__JSBridge__.postMessage(JSON.stringify({type: type}));
    }
}
post("ready");
document.querySelector(".close").addEventListener("click", function () { post("close"); });
document.addEventListener("keydown", function (event) {
    if (event.key === "Escape" && !event.repeat) post("close");
});
var rels = document.querySelectorAll(".rel");
var tabs = document.querySelectorAll(".tab");
var paper = document.querySelector(".paper");
var current = 0;
function mark(list, index) {
    list.forEach(function (button, i) {
        button.classList.toggle("cur", i === index);
        button.setAttribute("aria-pressed", i === index);
    });
}
function show(release, tab) {
    current = release;
    document.querySelectorAll("article").forEach(function (article, i) {
        article.hidden = i !== release;
        if (article.hidden) return;
        var sections = article.querySelectorAll("section");
        while (!sections[tab].children.length && tab < 2) tab += 1;
        sections.forEach(function (section, k) {
            var count = section.querySelectorAll("li").length;
            section.hidden = k !== tab;
            tabs[k].disabled = !count;
            tabs[k].querySelector("b").textContent = count || "";
        });
    });
    if (rels[release]) rels[release].scrollIntoView({block: "nearest"});
    mark(rels, release);
    mark(tabs, tab);
    paper.scrollTop = 0;
}
rels.forEach(function (button, i) { button.addEventListener("click", function () { show(i, 0); }); });
tabs.forEach(function (button, i) { button.addEventListener("click", function () { show(current, i); }); });
if (rels.length) {
    show(0, 0);
    var seen = localStorage.getItem("announcementSeen");
    rels.forEach(function (button) {
        if (seen && button.dataset.date > seen) button.classList.add("unread");
    });
    localStorage.setItem("announcementSeen", rels[0].dataset.date);
}
</script>"""


def _text(value):
    return html.escape(value, quote=True) if isinstance(value, str) else ""


def _subject_names():
    """Official names that may open an item, with the subject each stands for."""
    names = {name: name for name in SYSTEMS}
    themes = [theme["name"] for _, theme in const_json_loader[ROGUELIKE_TOPIC_TABLE]["topics"]]
    themes += [theme["topicName"] for _, theme in const_json_loader[SANDBOX_PERM_TABLE]["basicInfo"]]
    for name in themes:
        names[name] = names[name.split("的")[-1]] = name
    return names


def _by_subject(items, names):
    """Group items by the subject their own text opens with, in order of first appearance."""
    subjects = {}
    for general, item in items:
        head, colon, rest = item.partition("：")
        lead = re.sub("^(修复)?「?", "", item)
        # "X、Y …" speaks of several subjects
        subject = next((names[name] for name in names if re.match(f"{name}(?!、)", lead)), None)
        if colon and (head in names or not subject and re.fullmatch(r"(?!新增|修复)[\w·]{2,8}", head)):
            subject, item = subject or head, rest
        subjects.setdefault(subject or general, []).append(item)
    return subjects


def _render_item(item):
    head, colon, rest = item.partition("：")
    if colon and re.fullmatch("(「[^」]*」|[^「，。；]){1,20}", head):
        return f"<li><b>{_text(head)}：</b>{_text(rest)}</li>"
    return f"<li>{_text(item)}</li>"


def _categories(release):
    """The items of a release as (general subject, item) under each of CATEGORIES."""
    new, fix = [], []
    for group in release.get("groups") or ():
        name = group.get("name") or GENERAL
        for item in group.get("items") or ():
            is_fix = name == "修复" or item.startswith("修复")
            (fix if is_fix else new).append((GENERAL if name in ("更新", "修复") else name, item))
    return new, fix, [(GENERAL, item) for item in release.get("knownIssues") or ()]


def _render_release(release, index, names):
    title = _text(release.get("title")) or (_text(release.get("date")) + " 版")
    source = f'<small>源码 {_text(release["source"])}</small>' if release.get("source") else ""
    parts = [f'<article{" hidden" if index else ""}><h1 class="title grain"><span>{title}</span>{source}</h1>']
    # Any picture will do, but a release keeps the one it drew.
    banner = Random(release["id"]).choice(sorted(BANNER_ROOT.glob("*.webp"))).name
    parts.append(f'<img class="banner" src="{BANNER_PATH}/{banner}" alt="" loading="lazy">')
    counts = []
    for (key, label), items in zip(CATEGORIES, _categories(release)):
        parts.append(f'<section class="{key}">')
        for subject, texts in _by_subject(items, names).items():
            parts.append(f'<h2 class="subject">{_text(subject)}</h2><ul class="items">{"".join(map(_render_item, texts))}</ul>')
        parts.append("</section>")
        if items and key != "issue":
            counts.append(f"<span>{label} {len(items)}</span>")
    _, month, day = (release.get("date") or "--").split("-")
    entry = (
        f'<button type="button" class="rel" data-date="{_text(release.get("date"))}" aria-label="{title}">'
        f'<span class="day"><b>{_text(day.lstrip("0"))}</b><i>{_text(month.lstrip("0"))}月</i></span>'
        f'<span class="sum">{"".join(counts)}</span></button>'
    )
    return entry, "".join(parts) + "</article>"


def newest_announcement():
    """The id of the newest entry, None without one."""
    releases = const_json_loader[ANNOUNCEMENT_JSON].copy().get("releases")
    return releases[0]["id"] if releases else None


def render_announcement_page(announcement):
    names = _subject_names()
    releases = [_render_release(release, i, names) for i, release in enumerate(announcement.get("releases") or ())]
    rail = "\n".join(entry for entry, _ in releases)
    body = "\n".join(article for _, article in releases) or '<h1 class="title grain">暂无更新说明</h1>'
    if footer := _text(announcement.get("footer")):
        body += f'\n<p class="foot">{footer}</p>'
    tabs = "".join(
        f'<button type="button" class="tab"><svg aria-hidden="true"><use href="#ic-{key}"/></svg>{label}<b></b></button>'
        for key, label in CATEGORIES
    )
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>本地服公告</title>
<style>{PAGE_STYLE}</style>
</head>
<body>
{PAGE_ICONS}
<div class="panel">
<button type="button" class="close" aria-label="关闭"></button>
<nav class="tabs grain">{tabs}</nav>
<main class="main">
<svg class="mark" aria-hidden="true"><use href="#ic-mark"/></svg>
<nav class="rail" aria-label="版本列表">{rail}</nav>
<div class="paper" tabindex="0">
{body}
</div>
</main>
</div>
{PAGE_SCRIPT}
</body>
</html>"""
