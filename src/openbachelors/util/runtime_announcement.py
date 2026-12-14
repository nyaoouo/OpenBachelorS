import html
from datetime import timedelta, timezone


ANNOUNCEMENT_JSON = "data/announcement.json"
CHINA_TIME = timezone(timedelta(hours=8))
OPEN_PAST_RELEASES = 3
GROUP_ICONS = ("play", "shop", "home", "launch", "fix")
PAGE_STYLE = """
:root, :root[data-theme='rhodes'] {
  --frame-bg: rgba(228, 231, 236, .97);
  --rail-bg: #dadfe6; --rail-head-bg: #25282e; --rail-head-text: #f4f6f9;
  --h2-bg: #25282e; --h2-text: #f4f6f9;
  --neutral-bg: #e4e7ec; --neutral-panel: #f6f7f9; --neutral-surface: #dadfe6; --neutral-header: #202328;
  --neutral-text: #14161a; --neutral-text-muted: #4e5561; --neutral-border: #6e7582; --neutral-divider: #c6ccd5;
  --accent-light: #ffffff; --accent-on-light: #14161a; --accent-meta: #4e5561;
  --chrome-bg: #25282e; --chrome-border: #444a55; --chrome-divider: #404652;
  --chrome-text: #f4f6f9; --chrome-muted: #a4acb8; --chrome-accent: #22bbff;
  --ctrl-bg: #272a30; --ctrl-hover: #353a42; --ctrl-border: #444a55; --ctrl-text: #f4f6f9; --ctrl-muted: #a8b0bc;
  --primary-fill: #007bb8; --primary-on-fill: #ffffff; --primary-subtle: #dceef8; --primary-text: #00689e;
  --success-fill: #237a4b; --success-subtle: #ddf2e7; --success-text: #1c663e;
  --warning-fill: #b87308; --warning-on-fill: #ffffff; --warning-subtle: #fbf0d9; --warning-text: #8f5900;
  color-scheme: light;
}
:root[data-color-mode='dark'] {
  --frame-bg: rgba(18, 20, 23, .96);
  --rail-bg: #181a1e; --rail-head-bg: #121316; --rail-head-text: #a2aab6;
  --h2-bg: #23262c; --h2-text: #f4f6f9;
  --neutral-bg: #121417; --neutral-panel: #1d2024; --neutral-surface: #262a30; --neutral-header: #15171b;
  --neutral-text: #f2f4f7; --neutral-text-muted: #a2aab6; --neutral-border: #5b626e; --neutral-divider: #30353e;
  --accent-light: #f2f4f7; --accent-on-light: #121417; --accent-meta: #474d56;
  --chrome-bg: #23262c; --chrome-border: #6e7685; --chrome-divider: #464d59;
  --chrome-text: #f4f6f9; --chrome-muted: #a8b0bc; --chrome-accent: #22bbff;
  --ctrl-bg: #181b20; --ctrl-hover: #262b33; --ctrl-border: #8e97a6; --ctrl-text: #f4f6f9; --ctrl-muted: #a2aab6;
  --primary-fill: #22bbff; --primary-on-fill: #0e1114; --primary-subtle: #112836; --primary-text: #33c4ff;
  --success-fill: #2fa868; --success-subtle: #142b20; --success-text: #5fd496;
  --warning-fill: #e89e24; --warning-on-fill: #171104; --warning-subtle: #332610; --warning-text: #f6be58;
  color-scheme: dark;
}
* { box-sizing: border-box; }
html, body { margin: 0; height: 100%; overflow: hidden; background: transparent; }
body {
  display: flex; align-items: center; justify-content: center;
  padding: max(.65em, env(safe-area-inset-top, 0px)) max(1em, env(safe-area-inset-right, 0px)) max(.65em, env(safe-area-inset-bottom, 0px)) max(1em, env(safe-area-inset-left, 0px));
  font-family: system-ui, "Noto Sans CJK SC", "Microsoft YaHei", sans-serif;
  font-size: clamp(12.5px, 1.2vw, 15px); line-height: 1.5; color: var(--neutral-text);
}
p, ul, h1, h2 { margin: 0; }
ul { padding: 0; list-style: none; }
code, .meta { font-family: ui-monospace, Consolas, "Cascadia Mono", monospace; }
.scrim { position: fixed; inset: 0; background: rgba(8, 10, 14, .72); backdrop-filter: blur(4px); }
.panel {
  position: relative; z-index: 1; display: flex; flex-direction: column;
  width: min(74em, 100%); height: 100%; overflow: hidden;
  border: 1px solid var(--neutral-border); border-top: 2px solid var(--primary-fill); border-radius: 2px;
  background: var(--frame-bg); box-shadow: 0 1em 3em rgba(0, 0, 0, .55);
}
.topbar {
  flex: none; display: flex; align-items: center; gap: .6em;
  padding: .68em .95em .35em; background: transparent;
}
.btn-group {
  display: inline-flex; align-items: stretch; height: 2.25em; min-height: 31px;
  border: 1px solid var(--chrome-border); border-radius: 1px; background: var(--chrome-bg);
  box-shadow: 0 2px 8px rgba(0, 0, 0, .32); overflow: hidden;
}
.back {
  flex: none; display: inline-flex; align-items: center; justify-content: center;
  width: 3.6em; height: 100%; padding: 0; border: 0; border-radius: 0;
  background: transparent; color: var(--chrome-text);
  cursor: pointer; -webkit-tap-highlight-color: transparent;
}
.back svg { width: 1.15em; height: 1.15em; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: square; stroke-linejoin: miter; }
.back:hover { background: rgba(255, 255, 255, .1); }
.back:active { background: var(--primary-fill); color: var(--primary-on-fill); }
.back:focus-visible { outline: 2px solid var(--chrome-accent); outline-offset: -2px; }
.tab-active {
  display: inline-flex; align-items: center; gap: .48em; padding: 0 1.05em;
  border-left: 1px solid var(--chrome-divider); background: transparent; color: var(--chrome-text);
  font-size: .92em; font-weight: 700; white-space: nowrap;
}
.tab-active svg { width: .95em; height: .95em; fill: var(--chrome-accent); }
.topbar-right {
  margin-left: auto;
}
.topbar-seg {
  display: inline-flex; align-items: center; padding: 0 .85em;
  font-size: .82em; letter-spacing: .06em; color: var(--chrome-muted); white-space: nowrap;
}
.topbar-tag {
  border-left: 1px solid var(--chrome-divider); background: rgba(255, 255, 255, .06);
  color: var(--chrome-text); font-weight: 700; letter-spacing: .02em;
}
.workspace { flex: 1; min-height: 0; display: flex; padding: .2em .95em .85em; gap: .75em; }
.rail {
  flex: none; width: 14em; display: flex; flex-direction: column;
  border: 1px solid var(--neutral-divider); border-radius: 2px; background: var(--rail-bg);
}
.rail-head {
  flex: none; padding: .58em .9em; border-bottom: 1px solid var(--chrome-divider);
  background: var(--rail-head-bg); font-size: .78em; font-weight: 700; letter-spacing: .08em; color: var(--rail-head-text);
}
.rail-list {
  flex: 1; overflow-y: auto; overscroll-behavior: contain; padding: .45em;
  scrollbar-width: thin; scrollbar-color: var(--neutral-border) transparent;
}
.rel-btn {
  display: grid; gap: .15em; width: 100%; padding: .58em .75em;
  border: 1px solid var(--ctrl-border); border-left: 3px solid var(--ctrl-border); border-radius: 2px;
  background: var(--ctrl-bg); color: var(--ctrl-text);
  font: inherit; text-align: left; cursor: pointer; -webkit-tap-highlight-color: transparent;
}
.rel-btn + .rel-btn { margin-top: .32em; }
.rel-btn:hover { border-color: var(--primary-fill); background: var(--ctrl-hover); color: var(--ctrl-text); }
.rel-btn.cur {
  border-color: var(--neutral-border); border-left-color: var(--primary-fill);
  background: var(--accent-light); color: var(--accent-on-light);
}
.rel-btn .rel-meta { font-size: .78em; color: var(--ctrl-muted); }
.rel-btn.cur .rel-meta { color: var(--accent-meta); }
.rel-btn:focus-visible { outline: 2px solid var(--primary-text); outline-offset: -2px; }
.rel-top { display: flex; align-items: center; gap: .45em; font-weight: 700; }
.rel-tag {
  padding: .05em .42em; border-radius: 2px; background: var(--primary-fill);
  color: var(--primary-on-fill); font-size: .72em; font-weight: 700;
}
.detail-wrap { position: relative; flex: 1; min-width: 0; border: 1px solid var(--neutral-divider); border-radius: 2px; background: var(--neutral-panel); }
.detail-wrap::after {
  content: ""; position: absolute; left: 0; right: 0; bottom: 0; height: 1.8em;
  pointer-events: none; background: linear-gradient(to bottom, transparent, var(--neutral-panel));
}
.scroll {
  position: absolute; inset: 0; overflow-y: auto; overscroll-behavior: contain;
  -webkit-overflow-scrolling: touch; padding: 1.05em 1.45em 2.2em;
  scrollbar-width: thin; scrollbar-color: var(--neutral-border) transparent;
}
.rail-list::-webkit-scrollbar, .scroll::-webkit-scrollbar { width: 6px; }
.rail-list::-webkit-scrollbar-track, .scroll::-webkit-scrollbar-track { background: transparent; }
.rail-list::-webkit-scrollbar-thumb, .scroll::-webkit-scrollbar-thumb { background: var(--neutral-border); }
.rel-pane[hidden] { display: none; }
.ver-row { display: flex; flex-wrap: wrap; align-items: baseline; gap: .35em .85em; }
.ver { font-size: 1.45em; font-weight: 800; line-height: 1.2; letter-spacing: .02em; }
.meta { font-size: .86em; color: var(--neutral-text-muted); }
.bar { display: block; width: 3.2em; height: 3px; margin-top: .45em; background: var(--primary-fill); }
.issues {
  margin-top: .8em; border: 1px solid rgba(229, 155, 36, .45); border-left: 3px solid var(--warning-fill);
  border-radius: 2px; background: var(--warning-subtle); color: var(--warning-text);
}
.issues-sum {
  display: flex; align-items: center; gap: .55em; padding: .48em .8em;
  font-weight: 700; cursor: pointer; list-style: none;
}
.issues-sum::-webkit-details-marker { display: none; }
.issues-hint {
  margin-left: auto; padding: .08em .5em; border: 1px solid rgba(229, 155, 36, .4);
  border-radius: 2px; font-size: .8em; font-weight: 600;
}
.issues[open] .issues-hint::before { content: "收起"; }
.issues:not([open]) .issues-hint::before { content: "展开查看"; }
.issues-list {
  padding: .25em .9em .6em 2.1em; border-top: 1px solid rgba(229, 155, 36, .25);
  color: var(--warning-text); font-size: .92em;
}
.issues-list li { position: relative; margin-top: .32em; }
.issues-list li::before {
  content: ""; position: absolute; left: -.85em; top: .62em;
  width: .32em; height: .32em; background: var(--warning-fill);
}
.ic-s { flex: none; width: 1.05em; height: 1.05em; fill: currentColor; }
.h2 {
  display: flex; align-items: center; gap: .6em; margin-top: 1em; padding: .35em .75em;
  background: var(--h2-bg); border-left: 3px solid var(--primary-fill);
  font-size: .95em; font-weight: 700; letter-spacing: .04em; color: var(--h2-text);
}
.groups {
  display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 21em), 1fr));
  gap: .65em 1em; margin-top: .65em;
}
.grp {
  padding: .68em .85em; border: 1px solid var(--neutral-divider);
  border-top: 2px solid var(--neutral-border); border-radius: 2px; background: var(--neutral-panel);
}
.grp-h { display: flex; align-items: center; gap: .5em; font-weight: 700; color: var(--primary-text); }
.ic {
  flex: none; width: 1.35em; height: 1.35em; padding: .24em; border-radius: 2px;
  fill: currentColor; color: var(--primary-text); background: var(--primary-subtle);
}
.ok .grp-h { color: var(--success-text); }
.ok .ic { color: var(--success-text); background: var(--success-subtle); }
.items { margin-top: .42em; padding-left: 1.25em; }
.items li { position: relative; margin-top: .25em; }
.items li::before {
  content: ""; position: absolute; left: -.82em; top: .64em;
  width: .3em; height: .3em; background: var(--primary-fill);
}
.ok .items li::before { background: var(--success-fill); }
.foot {
  margin-top: 1.15em; padding-top: .65em; border-top: 1px solid var(--neutral-divider);
  font-size: .86em; color: var(--neutral-text-muted);
}
@media (max-width: 680px) {
  body { padding: 0; }
  .panel { border: 0; border-radius: 0; }
  .topbar-right { display: none; }
  .workspace { flex-direction: column; }
  .rail { width: 100%; max-height: 5.5em; border-right: 0; border-bottom: 1px solid var(--neutral-divider); }
  .rail-head { display: none; }
  .rail-list { display: flex; gap: .35em; overflow-x: auto; overflow-y: hidden; }
  .rel-btn { flex: none; width: auto; border-left: 1px solid transparent; border-bottom: 2px solid transparent; padding: .35em .7em; }
  .rel-btn + .rel-btn { margin-top: 0; }
  .rel-btn.cur { border-bottom-color: var(--primary-fill); }
  .rel-meta { display: none; }
  .scroll { padding: .9em 1em 2em; }
}
"""
PAGE_ICONS = """<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>
<symbol id="ic-back" viewBox="0 0 24 24"><path d="M15 5l-7 7 7 7"/></symbol>
<symbol id="ic-bullhorn" viewBox="0 0 512 512"><path d="M480 32c0-12.9-7.8-24.6-19.8-29.6s-25.7-2.2-34.9 6.9L381.7 53c-48 48-113.1 75-181 75l-8.7 0-32 0-96 0c-35.3 0-64 28.7-64 64l0 96c0 35.3 28.7 64 64 64l0 128c0 17.7 14.3 32 32 32l64 0c17.7 0 32-14.3 32-32l0-128 8.7 0c67.9 0 133 27 181 75l43.6 43.6c9.2 9.2 22.9 11.9 34.9 6.9s19.8-16.6 19.8-29.6l0-147.6c18.6-8.8 32-32.5 32-60.4s-13.4-51.6-32-60.4L480 32zm-64 76.7L416 240l0 131.3C357.2 317.8 280.5 288 200.7 288l-8.7 0 0-96 8.7 0c79.8 0 156.5-29.8 215.3-83.3z"/></symbol>
<symbol id="ic-play" viewBox="0 0 448 512"><path d="M64 32C64 14.3 49.7 0 32 0S0 14.3 0 32L0 64 0 368 0 480c0 17.7 14.3 32 32 32s32-14.3 32-32l0-128 64.3-16.1c41.1-10.3 84.6-5.5 122.5 13.4c44.2 22.1 95.5 24.8 141.7 7.4l34.7-13c12.5-4.7 20.8-16.6 20.8-30l0-247.7c0-23-24.2-38-44.8-27.7l-9.6 4.8c-46.3 23.2-100.8 23.2-147.1 0c-35.1-17.6-75.4-22-113.5-12.5L64 48l0-16z"/></symbol>
<symbol id="ic-shop" viewBox="0 0 448 512"><path d="M160 112c0-35.3 28.7-64 64-64s64 28.7 64 64l0 48-128 0 0-48zm-48 48l-64 0c-26.5 0-48 21.5-48 48L0 416c0 53 43 96 96 96l256 0c53 0 96-43 96-96l0-208c0-26.5-21.5-48-48-48l-64 0 0-48C336 50.1 285.9 0 224 0S112 50.1 112 112l0 48zm24 48a24 24 0 1 1 0 48 24 24 0 1 1 0-48zm152 24a24 24 0 1 1 48 0 24 24 0 1 1 -48 0z"/></symbol>
<symbol id="ic-home" viewBox="0 0 576 512"><path d="M575.8 255.5c0 18-15 32.1-32 32.1l-32 0 .7 160.2c0 2.7-.2 5.4-.5 8.1l0 16.2c0 22.1-17.9 40-40 40l-16 0c-1.1 0-2.2 0-3.3-.1c-1.4 .1-2.8 .1-4.2 .1L416 512l-24 0c-22.1 0-40-17.9-40-40l0-24 0-64c0-17.7-14.3-32-32-32l-64 0c-17.7 0-32 14.3-32 32l0 64 0 24c0 22.1-17.9 40-40 40l-24 0-31.9 0c-1.5 0-3-.1-4.5-.2c-1.2 .1-2.4 .2-3.6 .2l-16 0c-22.1 0-40-17.9-40-40l0-112c0-.9 0-1.9 .1-2.8l0-69.7-32 0c-18 0-32-14-32-32.1c0-9 3-17 10-24L266.4 8c7-7 15-8 22-8s15 2 21 7L564.8 231.5c8 7 12 15 11 24z"/></symbol>
<symbol id="ic-launch" viewBox="0 0 576 512"><path d="M9.4 86.6C-3.1 74.1-3.1 53.9 9.4 41.4s32.8-12.5 45.3 0l192 192c12.5 12.5 12.5 32.8 0 45.3l-192 192c-12.5 12.5-32.8 12.5-45.3 0s-12.5-32.8 0-45.3L178.7 256 9.4 86.6zM256 416l288 0c17.7 0 32 14.3 32 32s-14.3 32-32 32l-288 0c-17.7 0-32-14.3-32-32s14.3-32 32-32z"/></symbol>
<symbol id="ic-fix" viewBox="0 0 512 512"><path d="M256 512A256 256 0 1 0 256 0a256 256 0 1 0 0 512zM369 209L241 337c-9.4 9.4-24.6 9.4-33.9 0l-64-64c-9.4-9.4-9.4-24.6 0-33.9s24.6-9.4 33.9 0l47 47L335 175c9.4-9.4 24.6-9.4 33.9 0s9.4 24.6 0 33.9z"/></symbol>
<symbol id="ic-warn" viewBox="0 0 512 512"><path d="M256 32c14.2 0 27.3 7.5 34.5 19.8l216 368c7.3 12.4 7.3 27.7 .2 40.1S486.3 480 472 480L40 480c-14.3 0-27.6-7.7-34.7-20.1s-7-27.8 .2-40.1l216-368C228.7 39.5 241.8 32 256 32zm0 128c-13.3 0-24 10.7-24 24l0 112c0 13.3 10.7 24 24 24s24-10.7 24-24l0-112c0-13.3-10.7-24-24-24zm32 224a32 32 0 1 0 -64 0 32 32 0 1 0 64 0z"/></symbol>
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
    return f'<svg class="{cls}" aria-hidden="true"><use href="#ic-{name}"/></svg>'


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


def _render_release(release, index):
    meta = _release_meta(release)
    heading_tag = "h1" if index == 0 else "h2"
    parts = [
        f'<div class="ver-row"><{heading_tag} class="ver">{_release_name(release)}</{heading_tag}>'
        + (f'<span class="meta">{meta}</span>' if meta else "")
        + "</div>",
        '<span class="bar"></span>',
    ]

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
            '<aside class="rail" aria-label="版本列表"><div class="rail-head">RELEASE HISTORY</div>'
            f'<div class="rail-list" role="tablist">{"".join(nav_buttons)}</div></aside>'
        )

    if releases:
        body = "\n".join(_render_release(release, index) for index, release in enumerate(releases))
        latest_label = _release_name(releases[0])
    else:
        body = '<h1 class="ver">暂无更新说明</h1>\n<span class="bar"></span>'
        latest_label = "本地服务端"

    if footer := _text(announcement.get("footer")):
        body += f'\n<p class="foot">{footer}</p>'

    first = _text(releases[0].get("id")) if releases else ""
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
<div class="scrim"></div>
<main class="panel" data-release="{first}">
<header class="topbar">
<div class="btn-group">
<button class="back" type="button" aria-label="返回">{_icon("back", "")}</button>
<span class="tab-active">{_icon("bullhorn", "")}<span>本地服公告</span></span>
</div>
<div class="btn-group topbar-right"><span class="topbar-seg">LOCAL SERVER</span><span class="topbar-seg topbar-tag">{latest_label}</span></div>
</header>
<div class="workspace">{rail}<div class="detail-wrap"><div class="scroll" tabindex="0">
{body}
</div></div></div>
</main>
{PAGE_SCRIPT}
</body>
</html>"""
