"""The public files of the official web pages, and what their addresses become here."""
import html
import re

import httpx

from ..util.helper import get_httpx_client


OFFICIAL_WEBVIEW = "https://ak-webview.hypergryph.com"
OFFICIAL_CDN = "https://web.hycdn.cn"
ASSETS = "/webview/assets"
# The address the scripts send Sentry reports to; an empty one turns them off.
ERROR_REPORTS = re.compile(rb"https://\w+@sentry\.hypergryph\.com/\d+")
# The inline load timer posts the full page address, including the login token.
ANALYTICS = re.compile(rb'<script>const timingStart=[^<]*"/analytics/collect"[^<]*</script>')
NO_STORE = {"Cache-Control": "no-store"}
PLAIN_PAGE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{title}</title>
    <style>
        body {{ margin: 0; padding: 2rem 1rem; font: 1rem/1.6 system-ui, sans-serif; text-align: center;
               background: #0d1826; color: #e9eff7; }}
        h1 {{ font-size: 1.25rem; }}
        button {{ min-width: 8rem; min-height: 3rem; font: inherit; color: #08121f; background: #5aa2ec; border: 0; }}
    </style>
</head>
<body>
    <main>
        <h1>{title}</h1>
        <p>{text}</p>
        <button type="button">关闭</button>
    </main>
    <script>
        function post(type) {{
            if (window.__JSBridge__ && typeof window.__JSBridge__.postMessage === "function") {{
                window.__JSBridge__.postMessage(JSON.stringify({{type: type}}));
            }}
        }}
        document.querySelector("button").addEventListener("click", function () {{ post("close"); }});
        post("ready");
    </script>
</body>
</html>"""


async def fetch_official_static(method, url, *, headers=None, stream=False):
    # The native page URL carries a local token. Build a fresh request to the public URL.
    request = httpx.Request(method, url, headers={"Accept-Encoding": "identity", **(headers or {})})
    return await get_httpx_client().send(request, stream=stream, follow_redirects=False)


def plain_page(title, text):
    """Our own page in place of an official one; it ends the loading animation of the client."""
    return PLAIN_PAGE.format(title=html.escape(title), text=html.escape(text))


def rewrite_urls(content):
    """Point the official addresses in a page, a script or a reply at this server; error reports go nowhere."""
    content = content.replace(OFFICIAL_WEBVIEW.encode(), b"").replace(OFFICIAL_CDN.encode(), ASSETS.encode())
    return ERROR_REPORTS.sub(b"", ANALYTICS.sub(b"", content))
