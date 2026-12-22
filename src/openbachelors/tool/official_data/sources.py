"""Public read-only GETs to PRTS and the official bulletin host: sequential, paced, cached on disk."""

import html
import http.client
import json
import re
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from hashlib import sha1
from typing import NamedTuple


CN_TIME = timezone(timedelta(hours=8))
WIKI_API = "https://prts.wiki/api.php"
BULLETIN_BASE = "https://ak-webview.hypergryph.com/api/game"
_HOSTS = {"prts.wiki", "ak-webview.hypergryph.com"}
_USER_AGENT = "official-data-import/1.0"
_DELAY = 1.5
_TIMEOUT = 30
_MAX_BODY = 8_000_000
_CARGO_LIMIT = 500


class SourceError(Exception):
    """A network, cache or response failure."""


class Page(NamedTuple):
    title: str
    revid: int
    text: str
    fetched: str


class Bulletin(NamedTuple):
    cid: str
    display: str
    title: str
    text: str
    fetched: str


class _HostGuard(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parts = urllib.parse.urlsplit(newurl)
        if parts.scheme != "https" or parts.hostname not in _HOSTS:
            raise SourceError(f"refusing redirect to {newurl}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def html_to_text(source):
    text = re.sub(r"<!--.*?-->|<img\b[^>]*>", "", source, flags=re.S | re.I)
    text = re.sub(r"</?(?:p|div|li|ul|ol|h[1-6]|tr|table|section|blockquote)\b[^>]*>|<br\s*/?>", "\n", text)
    text = re.sub(r"<[A-Za-z/!?][^>]*>", "", text)
    text = "\n".join(line.strip() for line in html.unescape(text).replace("\xa0", " ").split("\n"))
    return re.sub(r"\n{3,}", "\n\n", text).strip()


class Sources:
    def __init__(self, cache, offline):
        self.cache = cache
        self.offline = offline
        self._last = None
        self._memo = {}
        self._opener = urllib.request.build_opener(_HostGuard)

    def get(self, url):
        """(body, date read) of one URL; the date is that of the download, also when read from the cache."""
        if url in self._memo:
            return self._memo[url]
        path = self.cache / f"{sha1(url.encode()).hexdigest()[:20]}.json"
        if self.offline:
            try:
                entry = json.loads(path.read_text(encoding="utf-8"))
                result = entry["body"], entry["fetched"]
            except (OSError, ValueError, KeyError) as error:
                raise SourceError(f"--offline: no usable cached copy of {url} ({type(error).__name__})") from None
        else:
            result = self._download(url), datetime.now(CN_TIME).date().isoformat()
            try:
                self.cache.mkdir(parents=True, exist_ok=True)
                entry = {"url": url, "fetched": result[1], "body": result[0]}
                path.write_text(json.dumps(entry, ensure_ascii=False), encoding="utf-8")
            except OSError as error:
                raise SourceError(f"cannot write the cache: {error}") from None
        self._memo[url] = result
        return result

    def _download(self, url):
        if urllib.parse.urlsplit(url).hostname not in _HOSTS:
            raise SourceError(f"host not allowed: {url}")
        if self._last is not None:
            time.sleep(max(0.0, _DELAY - (time.monotonic() - self._last)))
        request = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
        try:
            with self._opener.open(request, timeout=_TIMEOUT) as response:
                raw = response.read(_MAX_BODY + 1)
            if len(raw) > _MAX_BODY:
                raise SourceError(f"response larger than {_MAX_BODY} bytes: {url}")
            return raw.decode("utf-8")
        except (OSError, http.client.HTTPException, UnicodeDecodeError) as error:
            raise SourceError(f"GET {url} failed: {error}") from None
        finally:
            self._last = time.monotonic()

    def _json(self, url):
        body, fetched = self.get(url)
        try:
            value = json.loads(body)
        except ValueError:
            raise SourceError(f"not JSON: {url}") from None
        if not isinstance(value, dict) or "error" in value:
            raise SourceError(f"error response from {url}: {body[:200]!r}")
        return value, fetched

    def page(self, title):
        """The current wikitext of a PRTS page (redirects followed), or None when there is no such page."""
        query = urllib.parse.urlencode({
            "action": "query", "format": "json", "formatversion": 2, "prop": "revisions",
            "rvprop": "ids|content", "rvslots": "main", "redirects": 1, "titles": title,
        })
        url = f"{WIKI_API}?{query}"
        value, fetched = self._json(url)
        try:
            page = value["query"]["pages"][0]
            if page.get("missing") or page.get("invalid"):
                return None
            revision = page["revisions"][0]
            return Page(page["title"], revision["revid"], revision["slots"]["main"]["content"], fetched)
        except (KeyError, IndexError, TypeError):
            raise SourceError(f"unexpected page response from {url}") from None

    def cargo(self, **parameters):
        """(rows, query URL, date read) of a whole cargo query."""
        query = {"action": "cargoquery", "format": "json", "limit": _CARGO_LIMIT, **parameters}
        first = f"{WIKI_API}?{urllib.parse.urlencode(query)}"
        rows, offset, url = [], 0, first
        while True:
            value, fetched = self._json(url)
            try:
                batch = [row["title"] for row in value["cargoquery"]]
            except (KeyError, TypeError):
                raise SourceError(f"unexpected cargo response from {url}") from None
            rows += batch
            if len(batch) < _CARGO_LIMIT:
                return rows, first, fetched
            offset += _CARGO_LIMIT
            url = f"{WIKI_API}?{urllib.parse.urlencode({**query, 'offset': offset})}"

    def bulletins(self):
        """The announcements the game currently lists, newest first."""
        value, _ = self._json(f"{BULLETIN_BASE}/bulletinList?target=Android")
        try:
            entries = sorted(value["data"]["list"], key=lambda entry: entry["displayTime"], reverse=True)
            cids = [str(entry["cid"]) for entry in entries]
        except (KeyError, TypeError):
            raise SourceError("unexpected bulletin list") from None
        result = []
        for cid in cids:
            if not re.fullmatch(r"\d{1,8}", cid):
                raise SourceError(f"unexpected bulletin id {cid!r}")
            value, fetched = self._json(f"{BULLETIN_BASE}/bulletin/{cid}")
            try:
                data = value["data"]
                text = html_to_text(data["content"] or "")
                result.append(Bulletin(cid, data["displayTime"], data["title"] or "", text, fetched))
            except (KeyError, TypeError):
                raise SourceError(f"unexpected bulletin {cid}") from None
        return result
