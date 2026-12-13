import html
from datetime import timedelta, timezone


ANNOUNCEMENT_JSON = "data/announcement.json"
CHINA_TIME = timezone(timedelta(hours=8))
OPEN_PAST_RELEASES = 3
GROUP_ICONS = ("play", "shop", "home", "launch", "fix")
PAGE_STYLE = """
:root {
  --neutral-bg: #0d1826; --neutral-panel: #15243a; --neutral-text: #e9eff7; --neutral-text-muted: #a7b6c9;
  --neutral-border: #5f7592; --neutral-divider: #24364f;
  --primary-fill: #5aa2ec; --primary-on-fill: #08121f; --primary-subtle: #16314f; --primary-text: #8cc2ff;
  --info-fill: #43b4d0; --info-on-fill: #05141a; --info-subtle: #11343f; --info-text: #7fd4ea;
  --success-fill: #45a874; --success-on-fill: #04140b; --success-subtle: #123323; --success-text: #7fd8a4;
  --warning-fill: #e5aa3f; --warning-on-fill: #1a1204; --warning-subtle: #3a2c10; --warning-text: #f2c66e;
  --danger-fill: #e5675f; --danger-on-fill: #1c0706; --danger-subtle: #3d1a1a; --danger-text: #ff9d96;
  color-scheme: dark;
}
* { box-sizing: border-box; }
html, body { margin: 0; height: 100%; overflow: hidden; background: transparent; }
body { font-family: system-ui, "Noto Sans CJK SC", "Microsoft YaHei", sans-serif; font-size: clamp(13px, 1.2vw, 15.5px); line-height: 1.55; color: var(--neutral-text); }
p, ul, h1, h2 { margin: 0; }
ul { padding: 0; list-style: none; }
code, .meta { font-family: ui-monospace, Consolas, "Cascadia Mono", monospace; }
.scrim { position: fixed; inset: 0; background: rgba(5, 10, 18, .5); }
.back { position: fixed; z-index: 2; top: env(safe-area-inset-top, 0px); left: env(safe-area-inset-left, 0px); display: inline-flex; align-items: center; justify-content: center; gap: .35em; min-width: 2.75em; min-height: max(40px, 2.75em); padding: 0 .85em; border: none; white-space: nowrap; font: inherit; color: var(--neutral-text); background: var(--neutral-panel); box-shadow: 0 .25em 1em rgba(0, 0, 0, .5); cursor: pointer; -webkit-tap-highlight-color: transparent; }
.back svg { flex: none; width: 1.15em; height: 1.15em; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
.back:active { color: var(--primary-on-fill); background: var(--primary-fill); }
.back:focus-visible { outline: .125em solid var(--primary-text); outline-offset: -.2em; }
.panel { position: fixed; top: max(.75em, env(safe-area-inset-top, 0px)); bottom: max(.75em, env(safe-area-inset-bottom, 0px)); left: calc(5.8em + env(safe-area-inset-left, 0px)); right: max(1em, env(safe-area-inset-right, 0px)); max-width: 68em; margin: 0 auto; display: flex; overflow: hidden; border: 1px solid var(--neutral-divider); border-top: .22em solid var(--primary-fill); border-radius: .35em; box-shadow: 0 .75em 2.5em rgba(0, 0, 0, .55); background: var(--neutral-bg); }
.rail { flex: none; width: 13.5em; display: flex; flex-direction: column; border-right: 1px solid var(--neutral-divider); background: var(--neutral-panel); }
.rail-head { flex: none; padding: .85em 1em .65em; border-bottom: 1px solid var(--neutral-divider); }
.rail-list { flex: 1; overflow-y: auto; overscroll-behavior: contain; padding: .4em; scrollbar-width: thin; scrollbar-color: var(--neutral-border) transparent; }
.rel-btn { display: grid; gap: .15em; width: 100%; padding: .55em .7em; border: 0; border-left: 3px solid transparent; border-radius: .25em; background: transparent; color: var(--neutral-text-muted); font: inherit; text-align: left; cursor: pointer; -webkit-tap-highlight-color: transparent; }
.rel-btn + .rel-btn { margin-top: .2em; }
.rel-btn:hover { background: rgba(255, 255, 255, .04); color: var(--neutral-text); }
.rel-btn.cur { border-left-color: var(--primary-fill); background: var(--primary-subtle); color: var(--neutral-text); }
.rel-btn:focus-visible { outline: 2px solid var(--primary-text); outline-offset: -2px; }
.rel-top { display: flex; align-items: center; gap: .4em; font-weight: 600; }
.rel-tag { padding: .05em .4em; border-radius: .2em; background: var(--primary-fill); color: var(--primary-on-fill); font-size: .72em; font-weight: 700; }
.rel-meta { font-size: .8em; color: var(--neutral-text-muted); }
.detail-wrap { position: relative; flex: 1; min-width: 0; }
.detail-wrap::after { content: ""; position: absolute; left: 0; right: 0; bottom: 0; height: 2em; pointer-events: none; background: linear-gradient(to bottom, transparent, var(--neutral-bg)); }
.scroll { position: absolute; inset: 0; overflow-y: auto; overscroll-behavior: contain; -webkit-overflow-scrolling: touch; padding: 1.15em 1.6em 2.5em; scrollbar-width: thin; scrollbar-color: var(--neutral-border) transparent; }
.rail-list::-webkit-scrollbar, .scroll::-webkit-scrollbar { width: 6px; }
.rail-list::-webkit-scrollbar-track, .scroll::-webkit-scrollbar-track { background: transparent; }
.rail-list::-webkit-scrollbar-thumb, .scroll::-webkit-scrollbar-thumb { border-radius: 999px; background: var(--neutral-border); }
.eyebrow { display: flex; align-items: center; gap: .45em; font-size: .85em; letter-spacing: .06em; color: var(--neutral-text-muted); }
.slash { width: 1.45em; height: .7em; fill: none; stroke: var(--primary-text); stroke-width: 2; }
.rel-pane[hidden] { display: none; }
.ver-row { display: flex; flex-wrap: wrap; align-items: baseline; gap: .35em .85em; }
.ver { font-size: 1.45em; font-weight: 700; line-height: 1.25; letter-spacing: .02em; }
.meta { font-size: .88em; color: var(--neutral-text-muted); }
.bar { display: block; width: 2.6em; height: .18em; margin-top: .4em; background: var(--primary-fill); }
.issues { margin-top: .75em; border: 1px solid rgba(229, 170, 63, .35); border-left: 3px solid var(--warning-fill); border-radius: .3em; background: var(--warning-subtle); color: var(--warning-text); }
.issues-sum { display: flex; align-items: center; gap: .5em; padding: .45em .75em; font-weight: 600; cursor: pointer; list-style: none; }
.issues-sum::-webkit-details-marker { display: none; }
.issues-hint { margin-left: auto; font-size: .82em; font-weight: 400; opacity: .85; }
.issues[open] .issues-hint::before { content: "收起"; }
.issues:not([open]) .issues-hint::before { content: "展开查看"; }
.issues-list { padding: 0 .85em .55em 2.2em; border-top: 1px solid rgba(229, 170, 63, .2); color: var(--warning-text); font-size: .92em; }
.issues-list li { position: relative; margin-top: .35em; }
.issues-list li::before { content: ""; position: absolute; left: -.9em; top: .62em; width: .3em; height: .3em; border-radius: 50%; background: var(--warning-fill); }
.ic-s { flex: none; width: 1.15em; height: 1.15em; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
.h2 { display: flex; align-items: center; gap: .65em; margin-top: .95em; font-size: 1.02em; font-weight: 700; }
.h2::after { content: ""; flex: 1; border-top: 1px solid var(--neutral-divider); }
.groups { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 21em), 1fr)); gap: .65em 1.2em; margin-top: .6em; }
.grp { padding: .65em .8em; border: 1px solid var(--neutral-divider); border-radius: .35em; background: rgba(21, 36, 58, .55); }
.grp-h { display: flex; align-items: center; gap: .45em; font-weight: 700; color: var(--primary-text); }
.ic { flex: none; width: 1.35em; height: 1.35em; padding: .16em; border-radius: .25em; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; color: var(--primary-text); background: var(--primary-subtle); }
.ok .grp-h { color: var(--success-text); }
.ok .ic { color: var(--success-text); background: var(--success-subtle); }
.items { margin-top: .35em; padding-left: 1.35em; }
.items li { position: relative; margin-top: .22em; }
.items li::before { content: ""; position: absolute; left: -.85em; top: .62em; width: .32em; height: .32em; background: var(--neutral-text-muted); }
.foot { margin-top: 1.1em; padding-top: .65em; border-top: 1px solid var(--neutral-divider); font-size: .88em; color: var(--neutral-text-muted); }
@media (max-width: 600px) {
  .panel { left: max(.6em, env(safe-area-inset-left, 0px)); right: max(.6em, env(safe-area-inset-right, 0px)); top: calc(3.2em + env(safe-area-inset-top, 0px)); flex-direction: column; }
  .rail { width: 100%; max-height: 7.5em; border-right: 0; border-bottom: 1px solid var(--neutral-divider); }
  .rail-head { display: none; }
  .rail-list { display: flex; gap: .35em; overflow-x: auto; overflow-y: hidden; }
  .rel-btn { flex: none; width: auto; border-left: 0; border-bottom: 2px solid transparent; padding: .35em .65em; }
  .rel-btn + .rel-btn { margin-top: 0; }
  .rel-btn.cur { border-bottom-color: var(--primary-fill); }
  .rel-meta { display: none; }
  .scroll { padding: .9em 1em 2em; }
}
"""
PAGE_ICONS = """<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>
<symbol id="ic-play" viewBox="0 0 24 24"><path d="M6 21V3.5"/><path d="M6 4h11l-2.2 4.2L17 12.5H6"/></symbol>
<symbol id="ic-shop" viewBox="0 0 24 24"><path d="M4.5 8h15l-1.2 12H5.7z"/><path d="M9 8V6.5a3 3 0 0 1 6 0V8"/></symbol>
<symbol id="ic-home" viewBox="0 0 24 24"><path d="M5 11V8.5A2.5 2.5 0 0 1 7.5 6h9A2.5 2.5 0 0 1 19 8.5V11"/><path d="M3 11h18v6H3z"/><path d="M6 17v2.5M18 17v2.5"/></symbol>
<symbol id="ic-launch" viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M10 9v6l5-3z"/></symbol>
<symbol id="ic-fix" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M8 12.5l2.7 2.7 5.3-5.7"/></symbol>
<symbol id="ic-back" viewBox="0 0 24 24"><path d="M20 12H5M11 6l-6 6 6 6"/></symbol>
<symbol id="ic-warn" viewBox="0 0 24 24"><path d="M12 3.5L2.5 20h19z"/><path d="M12 10v4.5"/><path d="M12 17.3v.2"/></symbol>
</defs></svg>"""
PAGE_SCRIPT = """<script>
if (window.__JSBridge__ && typeof window.__JSBridge__.postMessage === "function") {
    window.__JSBridge__.postMessage(JSON.stringify({type: "ready"}));
}
function postClose() {
    if (window.__JSBridge__ && typeof window.__JSBridge__.postMessage === "function") {
        window.__JSBridge__.postMessage(JSON.stringify({type: "close"}));
    }
}
document.querySelector(".back").addEventListener("click", postClose);
document.addEventListener("keydown", function (event) {
    if (event.key === "Escape" && !event.repeat) {
        postClose();
    }
});
var buttons = document.querySelectorAll(".rel-btn");
var panes = document.querySelectorAll(".rel-pane");
var detail = document.querySelector(".scroll");
buttons.forEach(function (button) {
    button.addEventListener("click", function () {
        var target = button.getAttribute("data-idx");
        buttons.forEach(function (b) {
            var active = b === button;
            b.classList.toggle("cur", active);
            b.setAttribute("aria-selected", active ? "true" : "false");
        });
        panes.forEach(function (pane) {
            pane.hidden = pane.getAttribute("data-idx") !== target;
        });
        if (detail) detail.scrollTop = 0;
    });
});
</script>"""


def _text(value):
    return html.escape(value, quote=True) if isinstance(value, str) else ""


def _texts(values):
    return [text for value in values or () if (text := _text(value))]


def _icon(name, cls):
    return f'<svg class="{cls}" viewBox="0 0 24 24" aria-hidden="true"><use href="#ic-{name}"/></svg>'


def _release_name(release):
    return _text(release.get("title")) or (_text(release.get("date")) + " 版")


def _source(release):
    source = _text(release.get("source"))
    return f"源码 {source}" if source else ""


def _release_meta(release):
    meta = []
    if (date := _text(release.get("date"))) and date not in _release_name(release):
        meta.append(date)
    if source := _source(release):
        meta.append(source)
    return " · ".join(meta)


def _render_release(release, index, show_eyebrow):
    meta = _release_meta(release)
    heading_tag = "h1" if index == 0 else "h2"
    parts = []
    if show_eyebrow:
        parts.append(
            '<p class="eyebrow"><svg class="slash" viewBox="0 0 26 12" aria-hidden="true">'
            '<path d="M2 11L8 1M10 11L16 1M18 11L24 1"/></svg>本地服务端</p>'
        )
    parts.append(
        f'<div class="ver-row"><{heading_tag} class="ver">{_release_name(release)}</{heading_tag}>'
        + (f'<span class="meta">{meta}</span>' if meta else "")
        + "</div>"
    )
    parts.append('<span class="bar"></span>')

    issues = _texts(release.get("knownIssues"))
    if issues:
        issue_items = "".join(f"<li>{issue}</li>" for issue in issues)
        parts.append(
            f'<details class="issues"><summary class="issues-sum">{_icon("warn", "ic-s")}'
            f'<span>已知问题（{len(issues)} 项）</span><span class="issues-hint"></span></summary>'
            f'<ul class="issues-list">{issue_items}</ul></details>'
        )

    groups = [group for group in release.get("groups") or () if _texts(group.get("items"))]
    if groups:
        parts.append(f'<h2 class="h2">{"本次更新" if index == 0 else "更新内容"}</h2>')
        cards = []
        for group in groups:
            icon = group.get("icon") if group.get("icon") in GROUP_ICONS else "play"
            items = "".join(f"<li>{item}</li>" for item in _texts(group["items"]))
            cards.append(
                f'<div class="grp{" ok" if icon == "fix" else ""}"><p class="grp-h">{_icon(icon, "ic")}'
                f'{_text(group.get("name"))}</p><ul class="items">{items}</ul></div>'
            )
        parts.append('<div class="groups">' + "\n".join(cards) + "</div>")

    hidden = " hidden" if index > 0 else ""
    return f'<article class="rel-pane" data-idx="{index}"{hidden}>' + "\n".join(parts) + "</article>"


def render_announcement_page(announcement):
    releases = [release for release in announcement.get("releases") or () if isinstance(release, dict)]
    eyebrow = (
        '<p class="eyebrow"><svg class="slash" viewBox="0 0 26 12" aria-hidden="true">'
        '<path d="M2 11L8 1M10 11L16 1M18 11L24 1"/></svg>本地服务端</p>'
    )
    has_rail = len(releases) > 1
    rail = ""
    if has_rail:
        nav_buttons = []
        for index, release in enumerate(releases):
            cur = " cur" if index == 0 else ""
            selected = "true" if index == 0 else "false"
            tag = '<span class="rel-tag">最新</span>' if index == 0 else ""
            meta = _release_meta(release)
            nav_buttons.append(
                f'<button type="button" class="rel-btn{cur}" data-idx="{index}" aria-selected="{selected}">'
                f'<span class="rel-top"><span>{_release_name(release)}</span>{tag}</span>'
                + (f'<span class="rel-meta meta">{meta}</span>' if meta else "")
                + "</button>"
            )
        rail = (
            f'<aside class="rail" aria-label="版本列表"><div class="rail-head">{eyebrow}</div>'
            f'<div class="rail-list" role="tablist">{"".join(nav_buttons)}</div></aside>'
        )

    if releases:
        body = "\n".join(_render_release(release, index, not has_rail) for index, release in enumerate(releases))
    else:
        body = f'{eyebrow}\n<h1 class="ver">暂无更新说明</h1>\n<span class="bar"></span>'

    if footer := _text(announcement.get("footer")):
        body += f'\n<p class="foot">{footer}</p>'

    first = _text(releases[0].get("id")) if releases else ""
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>本地服版本</title>
<style>{PAGE_STYLE}</style>
</head>
<body>
{PAGE_ICONS}
<div class="scrim"></div>
<button class="back" type="button"><svg viewBox="0 0 24 24" aria-hidden="true"><use href="#ic-back"/></svg>返回</button>
<main class="panel" data-release="{first}">{rail}<div class="detail-wrap"><div class="scroll" tabindex="0">
{body}
</div></div></main>
{PAGE_SCRIPT}
</body>
</html>"""
