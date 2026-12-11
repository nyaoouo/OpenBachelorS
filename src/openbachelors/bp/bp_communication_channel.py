import logging
import re
from typing import Literal

import httpx
from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, SecretStr, ValidationError

from ..util import lan_admin, official_channel
from ..util.helper import get_httpx_client


logger = logging.getLogger(__name__)
router = APIRouter()
admin_router = APIRouter(prefix="/api/official-channel", include_in_schema=False)
CHANNEL = official_channel.CHANNEL_ROOT
API = CHANNEL + "/api"
ASSETS = CHANNEL + "/assets/"
ENTRY = "/page/communication-channel"
OFFICIAL_WEBVIEW = official_channel.OFFICIAL_WEBVIEW
OFFICIAL_CDN = "https://web.hycdn.cn/"
CDN_ASSET = re.compile(
    r"(?:arknights/webview/[\w-]+/communication_channel/|static/js/umd/react(?:-dom)?/"
    r"|webview/static/fonts/|hg_(?:account_)?web_sdk/lib/)[\w@./-]+",
    re.ASCII,
)
CDN_MEDIA = re.compile(
    r"(?:[\w@.-]+/)*(?:(?:images|text-covers|avatars|emojis|post-image|text-cover|character-avatar|"
    r"emoji)/v1/|(?:text-cover-render|post-music)/(?:v1/)?)"
    r"(?:[a-fA-F0-9]{64}|[\w@.-]+\.(?:avif|gif|jpeg|jpg|m4a|mp3|ogg|png|wav|webp))",
    re.ASCII,
)
POST_IMAGE_ORIGINAL = re.compile(r"((?:[\w@.-]+/)*post-image/v1/[\w@.-]+)\.(?:jpe?g|png|webp)", re.ASCII | re.I)
IMAGE_VARIANT = re.compile(r"-[wh][0-9]+$")
NO_STORE = {"Cache-Control": "no-store"}
PAGE_POLICY = (
    "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; font-src 'self'; connect-src 'self'; "
    "media-src 'self' blob:; base-uri 'none'; form-action 'none'"
)


async def fetch_official_static(method, url, *, range_headers=None, stream=False):
    # The native page URL carries a local token. Build a fresh request to the public URL.
    headers = {"Accept-Encoding": "identity", **(range_headers or {})}
    request = httpx.Request(method, url, headers=headers)
    return await get_httpx_client().send(request, stream=stream, follow_redirects=False)


def rewrite_official_urls(content):
    return content.replace((OFFICIAL_WEBVIEW + CHANNEL).encode(), CHANNEL.encode()).replace(
        OFFICIAL_CDN.encode(), ASSETS.encode(),
    )


def valid_asset(name):
    return (CDN_ASSET.fullmatch(name) or CDN_MEDIA.fullmatch(name)) and not {
        "", ".", "..",
    }.intersection(name.split("/"))


def rewrite_channel_media(value, *, cover=False):
    if isinstance(value, list):
        return [rewrite_channel_media(item, cover=cover) for item in value]
    if isinstance(value, dict):
        return {key: rewrite_channel_media(item, cover=key == "coverUrl") for key, item in value.items()}
    if isinstance(value, str) and value.startswith(OFFICIAL_CDN):
        name = value.removeprefix(OFFICIAL_CDN)
        if valid_asset(name):
            # The H5 only derives variants from absolute HTTPS URLs. The CDN rejects these originals.
            image = POST_IMAGE_ORIGINAL.fullmatch(name)
            if image and not IMAGE_VARIANT.search(image[1]):
                size = "w800" if cover else "h1440"
                name = f"{image[1]}-{size}.webp"
            return ASSETS + name
    return value


class OfficialAssetResponse(StreamingResponse):
    def __init__(self, upstream, headers):
        self.upstream = upstream
        super().__init__(upstream.aiter_raw(), status_code=upstream.status_code, headers=headers)

    async def __call__(self, scope, receive, send):
        try:
            await super().__call__(scope, receive, send)
        finally:
            await self.upstream.aclose()


@router.get(API + "/user-notice")
async def communication_channel_user_notice():
    return {"data": {"redDot": False}}


@router.get(ENTRY, response_class=HTMLResponse)
async def communication_channel_page():
    try:
        upstream = await fetch_official_static("GET", OFFICIAL_WEBVIEW + ENTRY)
    except httpx.RequestError as exc:
        logger.warning("Communication channel page unavailable: %s", exc)
    else:
        media_type = upstream.headers.get("content-type", "").partition(";")[0].strip().lower()
        if upstream.status_code == 200 and media_type == "text/html":
            return HTMLResponse(
                rewrite_official_urls(upstream.content),
                headers={**NO_STORE, "Content-Security-Policy": PAGE_POLICY},
            )
        logger.warning("Unexpected communication channel page: HTTP %d (%s)", upstream.status_code, media_type)

    return HTMLResponse("""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>罗德岛动态频道</title>
    <style>
        :root { color-scheme: light dark; }
        body { margin: 2rem 1rem; font: 1rem/1.6 system-ui, sans-serif; text-align: center; }
        h1 { font-size: 1.25rem; }
    </style>
</head>
<body>
    <main>
        <h1>罗德岛动态频道</h1>
        <p>暂无动态。</p>
    </main>
    <script>
        if (window.__JSBridge__ && typeof window.__JSBridge__.postMessage === "function") {
            window.__JSBridge__.postMessage(JSON.stringify({type: "ready"}));
        }
    </script>
</body>
</html>""", headers=NO_STORE)


@router.get(ASSETS + "{name:path}", include_in_schema=False)
@router.head(ASSETS + "{name:path}", include_in_schema=False)
async def communication_channel_asset(name: str, request: Request):
    if not valid_asset(name):
        return Response(status_code=404, headers=NO_STORE)

    rewrite = name.endswith((".js", ".mjs", ".css"))
    range_headers = {} if rewrite else {
        key: request.headers[key] for key in ("range", "if-range") if key in request.headers
    }
    stream = request.method == "GET" and not rewrite
    try:
        upstream = await fetch_official_static(
            request.method, OFFICIAL_CDN + name, range_headers=range_headers, stream=stream,
        )
    except httpx.RequestError as exc:
        logger.warning("Communication channel asset unavailable (%s): %s", name, exc)
        return Response(status_code=502, headers=NO_STORE)

    headers = NO_STORE.copy()
    if upstream.status_code not in (200, 206):
        await upstream.aclose()
        if upstream.status_code == 416 and "content-range" in upstream.headers:
            headers["Content-Range"] = upstream.headers["content-range"]
        status = upstream.status_code if 400 <= upstream.status_code < 500 else 502
        return Response(status_code=status, headers=headers)

    if "content-type" in upstream.headers:
        headers["Content-Type"] = upstream.headers["content-type"]
    if rewrite:
        if request.method == "HEAD":
            response = Response(headers=headers)
            del response.headers["content-length"]
            return response
        return Response(rewrite_official_urls(upstream.content), headers=headers)

    for key in ("content-length", "content-encoding", "content-range", "accept-ranges", "etag", "last-modified"):
        if key in upstream.headers:
            headers[key] = upstream.headers[key]
    if stream:
        return OfficialAssetResponse(upstream, headers)
    return Response(status_code=upstream.status_code, headers=headers)


def channel_response(data):
    return {"code": 0, "msg": "", "data": data}


@router.post(API + "/auth/token")
async def communication_channel_token():
    return channel_response({
        "accessToken": "local",
        "expiresIn": 86400,
        "uid": "local",
        "nickname": "博士",
    })


@router.get(API + "/categories")
async def communication_channel_categories(request: Request):
    data = await official_channel.service(request).read("categories")
    return channel_response(data if data is not None else {"categories": []})


@router.get(API + "/emojis")
async def communication_channel_emojis(request: Request):
    data = await official_channel.service(request).read("emojis")
    return channel_response(rewrite_channel_media(data) if data is not None else {"emojis": {}})


@router.get(API + "/posts")
async def communication_channel_posts(
    request: Request,
    category: str = Query("all", pattern=r"^(all|favorites|[0-9]+)$"),
    cursor: str | None = None,
    limit: int = Query(20, ge=1, le=20),
):
    empty = {"posts": [], "nextCursor": None, "hasMore": False}
    if category == "favorites":
        return channel_response(empty)
    params = {"category": category, "limit": limit}
    if cursor is not None:
        params["cursor"] = cursor
    try:
        data = await official_channel.service(request).read("posts", params)
    except official_channel.CursorExpired:
        return JSONResponse({"code": 1101, "msg": "动态分页已过期。", "data": None}, status_code=410)
    if not isinstance(data, dict) or not isinstance(data.get("posts"), list):
        return channel_response(empty)
    posts = [
        rewrite_channel_media({**post, "isFavorited": False, "isNew": False})
        for post in data["posts"] if isinstance(post, dict)
    ]
    return channel_response({"posts": posts, "nextCursor": data.get("nextCursor"), "hasMore": data.get("hasMore") is True})


@router.post(API + "/posts/mark-read")
async def communication_channel_mark_read():
    return channel_response({})


@router.post(API + "/posts/{post_id}/favorite")
@router.delete(API + "/posts/{post_id}/favorite")
async def communication_channel_favorite(post_id: str, request: Request):
    return channel_response({"favorited": request.method == "POST"})


class SmsDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    phone: str = Field(pattern=r"^1[0-9]{10}$")


class LoginDraft(SmsDraft):
    method: Literal["password", "sms"]
    secret: SecretStr = Field(min_length=1, max_length=512)


async def _local_draft(request, model):
    _require_local_management(request)
    try:
        return model.model_validate_json(await request.body())
    except ValidationError:
        raise HTTPException(422, detail="请检查手机号和登录信息。", headers=NO_STORE) from None


def _require_local_management(request):
    if not lan_admin.is_local_request(request):
        raise HTTPException(403, detail="请在本机网页后台管理官服登录。", headers=NO_STORE)


def _official_status(request, service):
    return JSONResponse(
        {"status": service.status, "canManage": lan_admin.is_local_request(request)}, headers=NO_STORE,
    )


def _admin_failure(error):
    if isinstance(error, official_channel.OfficialError):
        return HTTPException(error.status, detail=str(error), headers=NO_STORE)
    logger.warning("Could not update the official channel session: %s", type(error).__name__)
    return HTTPException(500, detail="无法保存官服连接设置。", headers=NO_STORE)


@admin_router.get("")
async def official_status(request: Request):
    return _official_status(request, official_channel.service(request))


@admin_router.post("/sms")
async def official_sms(request: Request):
    draft = await _local_draft(request, SmsDraft)
    try:
        await official_channel.send_sms(draft.phone)
    except official_channel.OfficialError as error:
        raise _admin_failure(error) from None
    return Response(status_code=204, headers=NO_STORE)


@admin_router.post("/login")
async def official_login(request: Request):
    draft = await _local_draft(request, LoginDraft)
    secret = draft.secret.get_secret_value()
    if draft.method == "sms" and not re.fullmatch(r"[0-9]{6}", secret):
        raise HTTPException(422, detail="请输入 6 位短信验证码。", headers=NO_STORE)
    channel = official_channel.service(request)
    try:
        await channel.login(draft.phone, draft.method, secret)
    except (official_channel.OfficialError, OSError) as error:
        raise _admin_failure(error) from None
    return _official_status(request, channel)


@admin_router.delete("")
async def official_logout(request: Request):
    _require_local_management(request)
    channel = official_channel.service(request)
    try:
        await channel.logout()
    except OSError as error:
        raise _admin_failure(error) from None
    return _official_status(request, channel)
