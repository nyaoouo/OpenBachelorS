import asyncio
from dataclasses import dataclass
import json
import logging
from pathlib import Path
from time import monotonic

import httpx

from ..gacha.schedule import write_atomic
from ..util.helper import get_httpx_client


logger = logging.getLogger(__name__)
ACCOUNT_ORIGIN = "https://as.hypergryph.com"
BINDING_API = "https://binding-api-account-prod.hypergryph.com/account/binding/v1"
USER_CENTER_APP_CODE = "be36d44aa36bfb5b"
OFFICIAL_WEBVIEW = "https://ak-webview.hypergryph.com"
CHANNEL_ROOT = "/sub-server/communication-channel"
CHANNEL_API = OFFICIAL_WEBVIEW + CHANNEL_ROOT + "/api"
CHANNEL_HEADERS = {"Origin": OFFICIAL_WEBVIEW, "Referer": OFFICIAL_WEBVIEW + "/page/communication-channel"}
SESSION_PATH = Path("admin_data/official_channel.json")
METHODS = {"password": "/user/auth/v1/token_by_phone_password", "sms": "/user/auth/v2/token_by_phone_code"}


class _RedactBindingQuery(logging.Filter):
    def filter(self, record):
        args = record.args
        if isinstance(args, tuple) and len(args) > 1 and isinstance(args[1], httpx.URL):
            url = args[1]
            if url.copy_with(query=None) == httpx.URL(BINDING_API + "/binding_list"):
                record.args = (args[0], url.copy_with(query=None), *args[2:])
        return True


# The binding API expects its OAuth credential in the query string.
logging.getLogger("httpx").addFilter(_RedactBindingQuery())


class OfficialError(Exception):
    def __init__(self, message, status=502):
        super().__init__(message)
        self.status = status


class OfficialAuthError(OfficialError):
    pass


class CursorExpired(OfficialError):
    pass


def _token(data, field):
    value = data.get(field) if isinstance(data, dict) else None
    if not isinstance(value, str) or not value or not value.isascii() or not value.isprintable() or " " in value:
        raise OfficialError("官服返回的令牌格式不正确。")
    return value


async def _official(method, url, *, payload=None, params=None, channel=False, bearer=None):
    headers = {"Accept": "application/json"}
    if channel:
        headers.update(CHANNEL_HEADERS)
    if bearer is not None:
        headers["Authorization"] = f"Bearer {bearer}"
    request = httpx.Request(method, url, params=params, json=payload, headers=headers)
    try:
        response = await get_httpx_client().send(request, follow_redirects=False)
    except httpx.RequestError:
        raise OfficialError("官服暂时无法访问，请稍后重试。") from None
    try:
        result = response.json()
    except ValueError:
        raise OfficialError("官服返回了无法识别的响应。") from None
    if not isinstance(result, dict):
        raise OfficialError("官服返回了无法识别的响应。")

    code = result.get("code") if channel else result.get("status", result.get("code"))
    if response.is_success and type(code) is int and code == 0:
        return result.get("data")
    message = str(result.get("msg") or result.get("message") or "").strip().lower().rstrip("。！.! ")
    if result.get("captcha") or any(
        word in message for word in ("captcha", "滑块", "图形验证码", "安全验证", "设备验证", "风控")
    ):
        raise OfficialError("官服要求额外验证，请在官方入口完成验证后重试。", 409)
    if channel and (response.status_code == 410 or code == 1101):
        raise CursorExpired("动态分页已过期。", 410)
    if channel and code == 1002:
        raise OfficialError("该官服角色尚未解锁罗德岛动态频道。", 409)
    if (
        response.status_code == 401
        or (channel and code == 1001)
        or result.get("reason") == "UN_LOGIN"
        or message in {"未登录", "登录已过期", "登录状态已失效", "invalid token", "token expired", "missing token"}
    ):
        raise OfficialAuthError("官服登录凭据无效或已过期。", 409)
    if response.status_code == 429:
        raise OfficialError("官服请求过于频繁，请稍后重试。", 429)
    raise OfficialError("官服未接受请求，请检查登录信息或稍后重试。", 409 if response.status_code < 500 else 502)


def _role_uid(result, preferred_uid):
    groups = result.get("list") if isinstance(result, dict) else None
    if not isinstance(groups, list):
        raise OfficialError("官服返回的角色列表格式不正确。")
    for game in groups:
        if isinstance(game, dict) and game.get("appCode") == "arknights":
            roles = game.get("bindingList")
            if not isinstance(roles, list):
                break
            candidates = [
                role for role in roles
                if isinstance(role, dict)
                and role.get("isDelete") is not True
                and (role.get("isOfficial") is True or role.get("channelName") == "官服")
                and str(role.get("uid")).isascii()
                and str(role.get("uid")).isdigit()
            ]
            if preferred_uid:
                if any(str(role["uid"]) == preferred_uid for role in candidates):
                    return preferred_uid
                break
            if candidates:
                default_role = next((role for role in candidates if role.get("isDefault") is True), candidates[0])
                return str(default_role["uid"])
    raise OfficialError("该通行证下没有可用的《明日方舟》官服角色。", 409)


async def _u8_token(account_token, preferred_uid=None):
    grant = await _official("POST", ACCOUNT_ORIGIN + "/user/oauth2/v2/grant", payload={
        "token": account_token, "appCode": USER_CENTER_APP_CODE, "type": 1,
    })
    oauth_token = _token(grant, "token")
    bindings = await _official("GET", BINDING_API + "/binding_list", params={
        "token": oauth_token, "appCode": "arknights",
    })
    uid = _role_uid(bindings, preferred_uid)
    role_token = await _official("POST", BINDING_API + "/u8_token_by_uid", payload={"token": oauth_token, "uid": uid})
    return _token(role_token, "token"), uid


async def _channel_token(u8_token):
    data = await _official("POST", CHANNEL_API + "/auth/token", payload={"token": u8_token}, channel=True)
    token = _token(data, "accessToken")
    lifetime = data.get("expiresIn")
    expires_at = monotonic() + max(0, lifetime - 5) if type(lifetime) is int else 0
    return token, expires_at


async def send_sms(phone):
    await _official("POST", ACCOUNT_ORIGIN + "/general/v1/send_phone_code", payload={"phone": phone, "type": 2})


@dataclass(repr=False, frozen=True)
class LinkedAccount:
    token: str
    uid: str


class OfficialChannel:
    def __init__(self, path):
        self.path = path
        self.lock = asyncio.Lock()
        self.account = self._load()
        self.u8_token = None
        self.bearer = None
        self.expires_at = 0
        self.status = "saved" if self.account else "disconnected"

    def _load(self):
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            uid = raw.get("uid")
            if not isinstance(uid, str) or not uid.isascii() or not uid.isdigit():
                raise ValueError("Invalid role UID")
            return LinkedAccount(_token(raw, "token"), uid)
        except FileNotFoundError:
            return None
        except (OSError, ValueError, OfficialError, AttributeError):
            logger.warning("Could not read the official channel session")
            return None

    async def login(self, phone, method, secret):
        key = "password" if method == "password" else "code"
        async with self.lock:
            login = await _official("POST", ACCOUNT_ORIGIN + METHODS[method], payload={"phone": phone, key: secret})
            account_token = _token(login, "token")
            u8_token, uid = await _u8_token(account_token)
            bearer, expires_at = await _channel_token(u8_token)
            check = await _official(
                "GET", CHANNEL_API + "/posts", params={"category": "all", "limit": 1}, channel=True, bearer=bearer,
            )
            if not isinstance(check, dict) or not isinstance(check.get("posts"), list):
                raise OfficialError("官服返回的动态列表格式不正确。")
            write_atomic(self.path, json.dumps({"token": account_token, "uid": uid}).encode("utf-8"))
            self.account = LinkedAccount(account_token, uid)
            self.u8_token = u8_token
            self.bearer, self.expires_at = bearer, expires_at
            self.status = "connected"

    async def logout(self):
        async with self.lock:
            self.path.unlink(missing_ok=True)
            self.account = self.u8_token = self.bearer = None
            self.expires_at = 0
            self.status = "disconnected"

    async def _renew(self):
        if self.u8_token:
            try:
                return await _channel_token(self.u8_token)
            except OfficialAuthError:
                self.u8_token = None
        self.u8_token, _ = await _u8_token(self.account.token, self.account.uid)
        return await _channel_token(self.u8_token)

    @staticmethod
    def _log_failure(endpoint, error):
        logger.warning("Official channel %s read failed: %s %d %s", endpoint, type(error).__name__, error.status, error)

    async def read(self, endpoint, params=None):
        async with self.lock:
            if self.account is None or self.status == "expired":
                return None
            try:
                if self.bearer and monotonic() < self.expires_at:
                    try:
                        data = await self._read(endpoint, params)
                        self.status = "connected"
                        return data
                    except OfficialAuthError:
                        self.bearer = None
                self.bearer, self.expires_at = await self._renew()
                data = await self._read(endpoint, params)
            except OfficialAuthError as error:
                self._log_failure(endpoint, error)
                self.status = "expired"
                return None
            except CursorExpired:
                raise
            except OfficialError as error:
                self._log_failure(endpoint, error)
                self.status = "unavailable"
                return None
            self.status = "connected"
            return data

    async def _read(self, endpoint, params):
        return await _official("GET", CHANNEL_API + "/" + endpoint, params=params, channel=True, bearer=self.bearer)


def service(request):
    instance = getattr(request.app.state, "official_channel", None)
    if instance is None:
        instance = OfficialChannel(SESSION_PATH)
        request.app.state.official_channel = instance
    return instance
