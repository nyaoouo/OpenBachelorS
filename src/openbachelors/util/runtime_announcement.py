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
}
* { box-sizing: border-box; }
html, body { margin: 0; height: 100%; overflow: hidden; background: transparent; }
body { font-family: system-ui, "Noto Sans CJK SC", "Microsoft YaHei", sans-serif; font-size: 16px; font-size: max(16px, calc(100vw / 60)); line-height: 1.6; color: var(--neutral-text); }
p, ul, h1, h2 { margin: 0; }
ul { padding: 0; list-style: none; }
code, .meta { font-family: ui-monospace, Consolas, "Cascadia Mono", monospace; }
.scrim { position: fixed; top: 0; left: 0; right: 0; bottom: 0; background: rgba(5, 10, 18, .42); }
.back { position: fixed; z-index: 2; top: env(safe-area-inset-top, 0px); left: env(safe-area-inset-left, 0px); display: inline-flex; align-items: center; justify-content: center; gap: .375em; min-width: 2.75em; min-height: 2.75em; padding: 0 .875em; border: none; white-space: nowrap; font: inherit; color: var(--neutral-text); background: var(--neutral-panel); box-shadow: 0 .25em 1em rgba(0, 0, 0, .5); cursor: pointer; -webkit-tap-highlight-color: transparent; }
.back svg { flex: none; width: 1.25em; height: 1.25em; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
.back:active { color: var(--primary-on-fill); background: var(--primary-fill); }
.back:focus-visible { outline: .125em solid var(--primary-text); outline-offset: -.25em; }
.panel { position: fixed; top: 1.5em; bottom: 1.5em; left: 0; right: 0; width: 38em; max-width: calc(100vw - 8em); margin: 0 auto; border: 1px solid var(--neutral-divider); border-top: .25em solid var(--primary-fill); box-shadow: 0 .75em 2.5em rgba(0, 0, 0, .5); background: var(--neutral-bg); }
.panel::after { content: ""; position: absolute; left: 0; right: 0; bottom: 0; height: 3em; pointer-events: none; background: linear-gradient(to bottom, transparent, var(--neutral-bg)); }
.scroll { position: absolute; top: 0; left: 0; right: 0; bottom: 0; overflow-y: auto; overscroll-behavior: contain; -webkit-overflow-scrolling: touch; padding: 1.5em 2.25em 3.5em; }
.eyebrow { display: flex; align-items: center; gap: .5em; letter-spacing: .06em; color: var(--neutral-text-muted); }
.slash { width: 1.625em; height: .75em; fill: none; stroke: var(--primary-text); stroke-width: 2; }
.ver { margin-top: .1em; font-size: 1.75em; font-weight: 700; line-height: 1.25; letter-spacing: .02em; }
.meta { color: var(--neutral-text-muted); }
.bar { display: block; width: 3em; height: .1875em; margin-top: .5em; background: var(--primary-fill); }
.issue { display: flex; align-items: flex-start; gap: .625em; margin-top: 1em; padding: .5em .875em; border-left: .25em solid var(--warning-fill); color: var(--warning-text); background: var(--warning-subtle); }
.issue b { margin-right: .625em; }
.ic-s { flex: none; width: 1.25em; height: 1.25em; margin-top: .175em; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
.h2 { display: flex; align-items: center; gap: .75em; margin-top: 1.25em; font-size: 1.125em; font-weight: 700; }
.h2::after { content: ""; flex: 1; border-top: 1px solid var(--neutral-divider); }
.grp { margin-top: .75em; }
.grp-h { display: flex; align-items: center; gap: .5em; font-weight: 700; color: var(--primary-text); }
.ic { flex: none; width: 1.5em; height: 1.5em; padding: .1875em; border-radius: .25em; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; color: var(--primary-text); background: var(--primary-subtle); }
.ok .grp-h { color: var(--success-text); }
.ok .ic { color: var(--success-text); background: var(--success-subtle); }
.items { margin-top: .125em; padding-left: 2em; }
.items li { position: relative; }
.items li::before { content: ""; position: absolute; left: -1em; top: .65em; width: .375em; height: .375em; background: var(--neutral-text-muted); }
.past { margin-top: .625em; }
.past-h { position: relative; display: block; padding-left: 1.25em; font-weight: 700; cursor: pointer; list-style: none; }
.past-h::-webkit-details-marker { display: none; }
.past-h::before { content: ""; position: absolute; left: .125em; top: .6em; border: .3em solid transparent; border-left-color: var(--neutral-text-muted); }
details[open] > .past-h::before { top: .75em; border-left-color: transparent; border-top-color: var(--neutral-text-muted); }
.past-h .meta { margin-left: .5em; font-weight: 400; }
.past-b { padding-left: 1.25em; color: var(--neutral-text-muted); }
.foot { margin-top: 1.5em; padding-top: .75em; border-top: 1px solid var(--neutral-divider); color: var(--neutral-text-muted); }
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


def _current_release(release):
    meta = []
    if (date := _text(release.get("date"))) and date not in _release_name(release):
        meta.append(date)
    if source := _source(release):
        meta.append(source)
    parts = [
        f'<h1 class="ver">{_release_name(release)}</h1>',
        f'<p class="meta">{" · ".join(meta)}</p>' if meta else "",
        '<span class="bar"></span>',
    ]
    for issue in _texts(release.get("knownIssues")):
        parts.append(f'<div class="issue" role="note">{_icon("warn", "ic-s")}<p><b>已知问题</b>{issue}</p></div>')
    groups = [group for group in release.get("groups") or () if _texts(group.get("items"))]
    if groups:
        parts.append('<h2 class="h2">本次更新</h2>')
    for group in groups:
        icon = group.get("icon") if group.get("icon") in GROUP_ICONS else "play"
        items = "".join(f"<li>{item}</li>" for item in _texts(group["items"]))
        parts.append(
            f'<div class="grp{" ok" if icon == "fix" else ""}"><p class="grp-h">{_icon(icon, "ic")}'
            f'{_text(group.get("name"))}</p><ul class="items">{items}</ul></div>'
        )
    return "\n".join(part for part in parts if part)


def _past_release(release, is_open):
    items = [item for group in release.get("groups") or () for item in _texts(group.get("items"))]
    source = _source(release)
    meta = f'<span class="meta">{source}</span>' if source else ""
    body = f'<p class="past-b">{"；".join(items)}。</p>' if items else ""
    return (
        f'<details class="past"{" open" if is_open else ""}>'
        f'<summary class="past-h">{_release_name(release)}{meta}</summary>{body}</details>'
    )


def render_announcement_page(announcement):
    releases = [release for release in announcement.get("releases") or () if isinstance(release, dict)]
    eyebrow = (
        '<p class="eyebrow"><svg class="slash" viewBox="0 0 26 12" aria-hidden="true">'
        '<path d="M2 11L8 1M10 11L16 1M18 11L24 1"/></svg>本地服务端</p>'
    )
    if releases:
        body = _current_release(releases[0])
    else:
        body = '<h1 class="ver">暂无更新说明</h1>\n<span class="bar"></span>'
    if older := releases[1:]:
        body += '\n<h2 class="h2">往期更新</h2>\n' + "\n".join(
            _past_release(release, index < OPEN_PAST_RELEASES) for index, release in enumerate(older)
        )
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
<main class="panel" data-release="{first}"><div class="scroll" tabindex="0">
{eyebrow}
{body}
</div></main>
{PAGE_SCRIPT}
</body>
</html>"""
