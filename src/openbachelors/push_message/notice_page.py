"""notice_page: the 重要通知 window of /gameBulletin, styled on the game's confirm dialog, and its 确认."""
import html

from ..admin.players import existing_player_path, load_existing_player
from ..util.profile_store import get_opening_profile_lock, write_opening_profile
from ..util.web_player import WebPlayerError, resolve_web_player
from .notice import confirm, open_sentences


# --u is 1% of the height of a 16:9 screen; the game loads the page at size 0, so it has to be plain CSS.
PAGE_STYLE = """
:root { --u: min(1vh, .5625vw); }
* { box-sizing: border-box; }
html, body { height: 100%; margin: 0; overflow: hidden; background: transparent; }
body {
  display: flex; flex-direction: column; justify-content: center;
  font-family: "PingFang SC", "Noto Sans CJK SC", "Microsoft YaHei", system-ui, sans-serif;
  font-size: calc(var(--u) * 3.6); line-height: 1.5; color: #fff; -webkit-tap-highlight-color: transparent;
}
h1, p { margin: 0; font-size: inherit; font-weight: inherit; }
button { padding: 0; border: 0; background: none; color: inherit; font: inherit; cursor: pointer; }
[hidden] { display: none !important; }
.scrim { position: fixed; inset: 0; background: rgba(0, 0, 0, .4); }
.dialog {
  position: relative; display: flex; flex-direction: column;
  max-height: 94vh; margin-bottom: calc(var(--u) * 1.04);
}
.body {
  display: flex; flex-direction: column; min-height: calc(var(--u) * 35.6); overflow-y: auto;
  overscroll-behavior: contain; background: #101010;
}
/* A flex child with auto margins stays reachable when it is higher than the scrolling box. */
.content { flex: none; width: 100%; margin: auto 0; padding: calc(var(--u) * 3) 8vw; text-align: center; }
.body::-webkit-scrollbar { width: calc(var(--u) * .8); }
.body::-webkit-scrollbar-thumb { background: #6a6a6a; }
.text { color: #ababab; overflow-wrap: anywhere; }
.text + .text { margin-top: calc(var(--u) * 2); }
.error { margin-top: calc(var(--u) * 2); color: #ff6a00; }
.foot { flex: none; display: grid; grid-template-columns: 1fr 1fr; height: calc(var(--u) * 9.9); }
.foot button {
  position: relative; display: flex; align-items: center; justify-content: center; gap: calc(var(--u) * 2.4);
  overflow: hidden; white-space: nowrap;
}
.foot svg, .foot span { position: relative; z-index: 1; }
.foot svg { flex: none; width: calc(var(--u) * 5.9); height: calc(var(--u) * 5.9); fill: none; stroke: #fff; }
.no { background: #414142; }
.yes { background: #9b3737; }
/* The native confirm has a picture at its right end; this is only its shade and dot field. */
.yes::before, .yes::after { content: ""; position: absolute; top: 0; right: 0; bottom: 0; width: 42%; }
.yes::before {
  background: radial-gradient(rgba(255, 150, 140, .45) 28%, transparent 32%) 0 0 / calc(var(--u) * .5) calc(var(--u) * .5);
  -webkit-mask: linear-gradient(90deg, transparent, #000 45%, transparent); mask: linear-gradient(90deg, transparent, #000 45%, transparent);
}
.yes::after { background: linear-gradient(100deg, transparent 30%, rgba(68, 24, 25, .55) 55%, #441819); }
.yes svg, .yes span { left: calc(var(--u) * -2.3); }
.foot button:active { filter: brightness(.8); }
.foot button:disabled { filter: brightness(.6); }
"""
PAGE_ICONS = """<svg width="0" height="0" style="position:absolute" aria-hidden="true">
<symbol id="frame" viewBox="0 0 84 84"><path d="M15 4.5h54L79.5 15v54L69 79.5H15L4.5 69V15z" stroke-width="9" stroke-linejoin="round"/></symbol>
<symbol id="cross" viewBox="0 0 84 84"><path d="M27 27l30 30M57 27L27 57" stroke-width="10"/></symbol>
<symbol id="tick" viewBox="0 0 84 84"><path d="M22 43l14 14 27-28" stroke-width="10"/></symbol>
</svg>"""
PAGE_SCRIPT = """<script>
function post(type) {
    if (window.__JSBridge__ && typeof window.__JSBridge__.postMessage === "function") {
        window.__JSBridge__.postMessage(JSON.stringify({type: type}));
    }
}
post("ready");
var yes = document.querySelector(".yes");
var error = document.querySelector(".error");
yes.addEventListener("click", function () {
    yes.disabled = true;
    error.hidden = true;
    fetch("/gameBulletin/notice", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({
            u8_token: new URLSearchParams(location.search).get("u8_token"),
            read: Array.from(document.querySelectorAll("[data-key]"), function (line) { return Number(line.dataset.key); })
        })
    }).then(function (response) {
        if (!response.ok) throw new Error();
        // With nothing left open the same address answers with the announcement. The game refuses a reload.
        return fetch(location.href);
    }).then(function (page) {
        if (!page.ok) throw new Error();
        return page.text();
    }).then(function (text) {
        document.open();
        document.write(text);
        document.close();
    }).catch(function () {
        yes.disabled = false;
        error.hidden = false;
    });
});
document.querySelectorAll(".later").forEach(function (element) {
    element.addEventListener("click", function () { post("close"); });
});
document.addEventListener("keydown", function (event) {
    if (event.key === "Escape" && !event.repeat) post("close");
});
</script>"""


def render_notice_page(sentences):
    lines = "\n".join(f'<p class="text" data-key="{key}">{html.escape(text)}</p>' for key, text in sentences.items())
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>重要通知</title>
<style>{PAGE_STYLE}</style>
</head>
<body>
{PAGE_ICONS}
<div class="scrim later"></div>
<main class="dialog" role="dialog" aria-label="重要通知">
<div class="body">
<div class="content">
<h1>重要通知</h1>
{lines}
<p class="error" role="alert" hidden>保存失败，请再试一次。</p>
</div>
</div>
<footer class="foot">
<button type="button" class="no later"><svg aria-hidden="true"><use href="#frame"/><use href="#cross"/></svg><span>稍后</span></button>
<button type="button" class="yes"><svg aria-hidden="true"><use href="#frame"/><use href="#tick"/></svg><span>确认</span></button>
</footer>
</main>
{PAGE_SCRIPT}
</body>
</html>"""


async def notice_window(u8_token):
    """The window for the account of this token, None when it shows the announcement."""
    try:
        path = existing_player_path(resolve_web_player(u8_token))
    except WebPlayerError:
        return None
    async with get_opening_profile_lock(path):
        profile = await load_existing_player(path)
    sentences = open_sentences(profile["extra"])
    return render_notice_page(sentences) if sentences else None


async def confirm_notice(u8_token, keys):
    path = existing_player_path(resolve_web_player(u8_token))
    async with get_opening_profile_lock(path):
        profile = await load_existing_player(path)
        confirm(profile["extra"], keys)
        write_opening_profile(path, profile)
