import asyncio
import json
import logging
import re
from pathlib import Path
from time import monotonic
from typing import Literal
from urllib.parse import quote, unquote

import httpx
from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, SecretStr, ValidationError

from ..util import channel_likes, channel_notice, lan_admin, official_channel
from ..util.admin_players import get_player_snapshot
from ..util.gacha_schedule import write_atomic
from ..util.helper import get_httpx_client
from ..util.web_player import WebPlayerError, resolve_web_player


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
ANONYMOUS_NAME = "博士"
MAX_LOGIN_LENGTH = 512
STATUS_ID = "local:relay-"
STATUS_TEXT = {
    "disconnected": (
        "动态频道未连接",
        "本地服务器还没有登录官服账号，暂时看不到官方动态。"
        "请在本地服务器网页后台的「系统」页登录官服账号，然后重新打开动态频道。",
    ),
    "expired": (
        "官服登录已过期",
        "本地服务器保存的官服登录已经失效，官方动态暂时无法更新。"
        "请在本地服务器网页后台的「系统」页重新登录官服账号，然后重新打开动态频道。",
    ),
    "unavailable": (
        "暂时连不上官服",
        "本地服务器暂时无法从官服获取动态，可能是网络问题或官服正在维护。"
        "请稍后重新打开动态频道；如果一直这样，请检查本地服务器所在设备能否访问网络。",
    ),
}
MAX_RECENT_POSTS = 512
RECENT_POSTS = {}
EMOJI_CACHE_PATH = Path("admin_data/channel_emojis.json")
LAST_EMOJIS = {}
NEWEST_POST_TTL = 60
NEWEST_POST = {"id": None, "expires": 0.0}
NEWEST_POST_LOCK = asyncio.Lock()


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


async def _newest_post_id(channel):
    if monotonic() < NEWEST_POST["expires"]:
        return NEWEST_POST["id"]
    async with NEWEST_POST_LOCK:
        # Polls queued behind the refreshing one re-check here and reuse its result.
        if monotonic() < NEWEST_POST["expires"]:
            return NEWEST_POST["id"]
        post_id = None
        try:
            async with asyncio.timeout(5):
                data = await channel.read("posts", {"category": "all", "limit": 1})
            posts = data.get("posts") if isinstance(data, dict) else None
            if isinstance(posts, list) and posts and isinstance(posts[0], dict):
                post_id = _post_id(posts[0])
        except Exception as error:
            logger.warning("Could not refresh the newest official post: %s", type(error).__name__)
        NEWEST_POST.update(id=post_id, expires=monotonic() + NEWEST_POST_TTL)
        return post_id


async def _has_unread(channel, player_id):
    try:
        post_id = await _newest_post_id(channel)
        return post_id is not None and bool(await channel_notice.unread_ids(player_id, [post_id]))
    except Exception as error:
        logger.warning("Could not check the channel red dot: %s", type(error).__name__)
        return False


@router.get(API + "/user-notice")
async def communication_channel_user_notice(request: Request):
    player_id = _resolve(request.query_params.get("u8_token", "").strip())
    red_dot = player_id is not None and await _has_unread(official_channel.service(request), player_id)
    return JSONResponse({"data": {"redDot": red_dot}}, headers=NO_STORE)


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


def _player(request):
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token.startswith("u8."):
        return None
    return _resolve(unquote(token.removeprefix("u8.")))


def _resolve(login):
    if not 1 <= len(login) <= MAX_LOGIN_LENGTH:
        return None
    try:
        return resolve_web_player(login)
    except WebPlayerError:
        return None


async def _nickname(player_id):
    try:
        status = (await get_player_snapshot(player_id))["status"]
        name = status["nickName"].strip() if "nickName" in status and isinstance(status["nickName"], str) else ""
        number = status["nickNumber"] if "nickNumber" in status else ""
    except (FileNotFoundError, ValueError, KeyError, OSError):
        return ANONYMOUS_NAME
    if not name:
        return ANONYMOUS_NAME
    if isinstance(number, str) and number.isascii() and number.isdigit():
        return f"{name}#{number}"
    return name


def _error(status, message):
    return JSONResponse({"code": status, "msg": message, "data": None}, status_code=status)


def _cursor_expired():
    return JSONResponse({"code": 1101, "msg": "动态分页已过期。", "data": None}, status_code=410)


@router.post(API + "/auth/token")
async def communication_channel_token(request: Request):
    anonymous = {"accessToken": "local", "expiresIn": 86400, "uid": "local", "nickname": ANONYMOUS_NAME}
    try:
        body = await request.json()
    except ValueError:
        return channel_response(anonymous)
    token = body.get("token") if isinstance(body, dict) else None
    player_id = _resolve(token.strip()) if isinstance(token, str) else None
    if player_id is None:
        return channel_response(anonymous)
    return channel_response({
        "accessToken": "u8." + quote(token.strip(), safe=""),
        "expiresIn": 86400,
        "uid": player_id,
        "nickname": await _nickname(player_id),
    })


@router.get(API + "/categories")
async def communication_channel_categories(request: Request):
    data = await official_channel.service(request).read("categories")
    return channel_response(data if data is not None else {"categories": []})


def _last_emojis():
    if "data" not in LAST_EMOJIS:
        try:
            data = json.loads(EMOJI_CACHE_PATH.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        except (OSError, ValueError) as error:
            logger.warning("Could not read the saved emoji map: %s", type(error).__name__)
            return None
        if not _emoji_map(data):
            logger.warning("The saved emoji map has an unexpected shape")
            return None
        LAST_EMOJIS["data"] = data
    return LAST_EMOJIS["data"]


def _emoji_map(data):
    return isinstance(data, dict) and isinstance(data.get("emojis"), dict) and bool(data["emojis"])


def _remember_emojis(data):
    if not _emoji_map(data) or LAST_EMOJIS.get("data") == data:
        return
    LAST_EMOJIS["data"] = data
    try:
        write_atomic(EMOJI_CACHE_PATH, json.dumps(data, ensure_ascii=False).encode("utf-8"))
    except OSError as error:
        logger.warning("Could not save the emoji map: %s", type(error).__name__)


@router.get(API + "/emojis")
async def communication_channel_emojis(request: Request):
    data = await official_channel.service(request).read("emojis")
    if data is not None:
        _remember_emojis(data)
    else:
        # An empty map would overwrite the H5's own emoji cache and break the codes in saved posts.
        data = _last_emojis()
    if data is None:
        return channel_response({"emojis": {}})
    data = rewrite_channel_media(data)
    if isinstance(data, dict) and isinstance(data.get("emojis"), dict):
        # The H5 rejects the whole emoji map unless every value parses as an absolute URL.
        origin = str(request.base_url).rstrip("/")
        data["emojis"] = {
            name: origin + url if isinstance(url, str) and url.startswith(ASSETS) else url
            for name, url in data["emojis"].items()
        }
    return channel_response(data)


def _status_post(status):
    kind = status if status in ("disconnected", "expired") else "unavailable"
    title, content = STATUS_TEXT[kind]
    return {
        "id": STATUS_ID + kind, "type": "text", "title": title, "content": content,
        "author": {"name": "本地服务器", "avatar": ""}, "assets": [], "categories": [], "likedBy": [],
        "isFavorited": False, "isNew": False, "coverUrl": "", "coverAspectRatio": 0,
        "coverParams": None, "displayParams": None,
    }


def _post_id(post):
    post_id = post.get("id")
    return post_id if isinstance(post_id, str) and channel_likes.POST_ID.fullmatch(post_id) else None


def _snapshot(post):
    return {key: value for key, value in post.items() if key not in ("isFavorited", "isNew")}


def _remember(post_id, snapshot):
    RECENT_POSTS.pop(post_id, None)
    RECENT_POSTS[post_id] = snapshot
    while len(RECENT_POSTS) > MAX_RECENT_POSTS:
        del RECENT_POSTS[next(iter(RECENT_POSTS))]


def _served(post, liked, is_new=False):
    return rewrite_channel_media({**post, "isFavorited": liked, "isNew": is_new})


async def _favorites_page(player_id, cursor, limit):
    if player_id is None:
        return channel_response({"posts": [], "nextCursor": None, "hasMore": False})
    records = [record for record in await channel_likes.list_likes(player_id) if record["post"] is not None]
    if cursor is not None:
        ids = [record["id"] for record in records]
        if cursor not in ids:
            return _cursor_expired()
        records = records[ids.index(cursor) + 1:]
    page = records[:limit]
    for record in page:
        _remember(record["id"], record["post"])
    more = len(records) > limit
    return channel_response({
        "posts": [_served(record["post"], True) for record in page],
        "nextCursor": page[-1]["id"] if more else None,
        "hasMore": more,
    })


@router.get(API + "/posts")
async def communication_channel_posts(
    request: Request,
    category: str = Query("all", pattern=r"^(all|favorites|[0-9]+)$"),
    cursor: str | None = None,
    limit: int = Query(20, ge=1, le=20),
):
    player_id = _player(request)
    if category == "favorites":
        return await _favorites_page(player_id, cursor, limit)
    params = {"category": category, "limit": limit}
    if cursor is not None:
        params["cursor"] = cursor
    channel = official_channel.service(request)
    try:
        data = await channel.read("posts", params)
    except official_channel.CursorExpired:
        return _cursor_expired()
    if not isinstance(data, dict) or not isinstance(data.get("posts"), list):
        if data is not None:
            logger.warning("Official channel posts data is malformed")
        posts = [_status_post(channel.status)] if category == "all" and cursor is None else []
        return channel_response({"posts": posts, "nextCursor": None, "hasMore": False})

    relayed = [post for post in data["posts"] if isinstance(post, dict)]
    snapshots = {}
    for post in relayed:
        post_id = _post_id(post)
        if post_id is not None:
            snapshots[post_id] = _snapshot(post)
            _remember(post_id, snapshots[post_id])
    liked = await channel_likes.refresh(player_id, snapshots) if player_id is not None else set()
    unread = set()
    if player_id is not None and category == "all" and cursor is None:
        unread = await channel_notice.unread_ids(player_id, list(snapshots), remember_page=True)
    posts = []
    for post in relayed:
        post_id = _post_id(post)
        posts.append(_served(post, post_id in liked, post_id in unread))
    return channel_response({"posts": posts, "nextCursor": data.get("nextCursor"), "hasMore": data.get("hasMore") is True})


@router.post(API + "/posts/mark-read")
async def communication_channel_mark_read(request: Request):
    player_id = _player(request)
    if player_id is None:
        return channel_response({})
    try:
        body = await request.json()
    except ValueError:
        return channel_response({})
    last_seen_id = body.get("lastSeenId") if isinstance(body, dict) else None
    if isinstance(last_seen_id, str):
        try:
            await channel_notice.mark_read(player_id, last_seen_id)
        except OSError as error:
            logger.warning("Could not save channel read state: %s", type(error).__name__)
            return _error(500, "无法保存动态已读记录。")
    return channel_response({})


@router.post(API + "/posts/{post_id}/favorite")
@router.delete(API + "/posts/{post_id}/favorite")
async def communication_channel_favorite(post_id: str, request: Request):
    like = request.method == "POST"
    if post_id in {STATUS_ID + kind for kind in STATUS_TEXT}:
        if like:
            return _error(409, "这是本地服务器的提示，不能点赞。")
        return channel_response({"favorited": False})
    if channel_likes.POST_ID.fullmatch(post_id) is None:
        return _error(404, "动态不存在。")
    player_id = _player(request)
    if player_id is not None:
        try:
            if like:
                await channel_likes.add_like(player_id, post_id, RECENT_POSTS.get(post_id))
            else:
                await channel_likes.remove_like(player_id, post_id)
        except channel_likes.LikesFull:
            return _error(409, "点赞的动态太多了，请先取消一些。")
        except channel_likes.LikesUnreadable:
            return _error(409, "点赞记录无法读取，请联系本地服务器管理者。")
    return channel_response({"favorited": like})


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
