import asyncio
import base64
import contextlib
import errno
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import socket
import time
from ipaddress import ip_address
from pathlib import Path

import uvicorn
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse

from . import gacha_schedule


LAN_ADMIN_HOST = "0.0.0.0"
LAN_ADMIN_PORT = 8444
LAN_ADMIN_STATE_PATH = Path("admin_data/lan_admin.json")
COOKIE_NAME = "obs_lan_admin"
COOKIE_LIFETIME_S = 2592000
LAN_SESSION_SCOPE_KEY = "obs_lan_admin_session"
VERIFY_PATH = "/lan-verify"
CPP_PATH = "/cpp"
CPP_OPEN_PREFIXES = ("/cpp/obs/", "/cpp/assets/")
START_WAIT_S = 5
CLOSE_WAIT_S = 5
NO_STORE = {"Cache-Control": "no-store"}
PAGE_HEADERS = {**NO_STORE, "Referrer-Policy": "no-referrer"}
ADDRESS_IN_USE = {errno.EADDRINUSE, 10048}
SALT_PATTERN = re.compile(r"[0-9a-f]{64}")
KEY_PATTERN = re.compile(r"[a-z2-7]{26}")
NUMBER_PATTERN = re.compile(r"[0-9]{1,12}")
STATE_FIELDS = ("version", "enabled", "salt", "key", "issued", "lastIssuedAt", "lastIssuedPeer")
logger = logging.getLogger(__name__)
control_lock = asyncio.Lock()
state_lock = asyncio.Lock()
_state = None
_listener = None
_listen_error = None
_closing = False


def lan_admin_available(app):
    return getattr(app.state, "obc_embedded_runtime", False) is True


def is_loopback_host(host):
    try:
        return isinstance(host, str) and ip_address(host).is_loopback
    except ValueError:
        return False


def is_local_request(request):
    client = request.client
    return (
        client is not None and is_loopback_host(client.host)
        and request.url.hostname in {"localhost", "127.0.0.1", "::1"}
    )


def lan_session(scope):
    session = scope.get(LAN_SESSION_SCOPE_KEY)
    if isinstance(session, dict) and type(session.get("expiresAt")) is int:
        return session
    return None


def _new_key():
    return base64.b32encode(secrets.token_bytes(16)).decode("ascii").lower().rstrip("=")


def _default_state():
    return {
        "version": 1, "enabled": False, "salt": secrets.token_hex(32), "key": None,
        "issued": 0, "lastIssuedAt": None, "lastIssuedPeer": None,
    }


def _matches(pattern, value):
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def _is_int(value):
    return type(value) is int


def _clean_state(raw):
    if not isinstance(raw, dict) or any(name not in raw for name in STATE_FIELDS):
        return None
    state = {name: raw[name] for name in STATE_FIELDS}
    valid = (
        _is_int(state["version"]) and state["version"] == 1
        and type(state["enabled"]) is bool
        and _matches(SALT_PATTERN, state["salt"])
        and (state["key"] is None or _matches(KEY_PATTERN, state["key"]))
        and _is_int(state["issued"]) and state["issued"] >= 0
        and (state["lastIssuedAt"] is None or _is_int(state["lastIssuedAt"]))
        and (state["lastIssuedPeer"] is None or isinstance(state["lastIssuedPeer"], str))
    )
    return state if valid else None


def load_state():
    """Return the shared in-memory state; callers copy it before changing anything."""
    global _state
    if _state is None:
        state = None
        try:
            state = _clean_state(json.loads(LAN_ADMIN_STATE_PATH.read_text(encoding="utf-8")))
            if state is None:
                logger.warning("The LAN admin settings file is invalid; LAN access starts off")
        except FileNotFoundError:
            pass
        except (OSError, ValueError, RecursionError) as error:
            logger.warning("Could not read the LAN admin settings (%s); LAN access starts off", type(error).__name__)
        _state = state or _default_state()
    return _state


async def _commit(state):
    global _state
    data = json.dumps({name: state[name] for name in STATE_FIELDS}, ensure_ascii=False).encode()
    await asyncio.to_thread(gacha_schedule.write_atomic, LAN_ADMIN_STATE_PATH, data)
    _state = state


def _mac(salt, message):
    digest = hmac.new(bytes.fromhex(salt), message.encode("ascii"), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def make_cookie(salt, now):
    payload = f"1.{now}.{now + COOKIE_LIFETIME_S}"
    return f"{payload}.{_mac(salt, payload)}"


def verify_cookie(value):
    if not isinstance(value, str):
        return None
    parts = value.split(".")
    if len(parts) != 4 or parts[0] != "1":
        return None
    _, issued, expires, mac = parts
    if not (NUMBER_PATTERN.fullmatch(issued) and NUMBER_PATTERN.fullmatch(expires)):
        return None
    expected = _mac(load_state()["salt"], f"1.{issued}.{expires}")
    if not hmac.compare_digest(mac.encode("utf-8"), expected.encode("ascii")):
        return None
    if int(expires) <= int(time.time()):
        return None
    return int(expires)


def _listening():
    listener = _listener
    return (
        listener is not None and listener.server.started and not listener.server.should_exit
        and not listener.task.done()
    )


def state_view():
    state = load_state()
    enabled, key, listening = state["enabled"], state["key"], _listening()
    return {
        "enabled": enabled,
        "listening": listening,
        "port": _listener.port if listening else LAN_ADMIN_PORT,
        "verifyPath": f"{VERIFY_PATH}?k={key}" if enabled and key else None,
        "issued": state["issued"],
        "lastIssuedAt": state["lastIssuedAt"],
        "lastIssuedPeer": state["lastIssuedPeer"],
        "error": None if listening or not enabled else _listen_error,
    }


async def enable_lan_access(app):
    """Persist the switch on with an active key, then open the listener. Caller holds control_lock."""
    async with state_lock:
        state = load_state()
        enabled = {**state, "enabled": True, "key": state["key"] or _new_key()}
        if enabled != state:
            await _commit(enabled)
    await open_listener(app)


async def refresh_link_key():
    """Replace the link key; False when the switch is off. Caller holds control_lock."""
    async with state_lock:
        state = load_state()
        if not state["enabled"]:
            return False
        await _commit({**state, "key": _new_key()})
    return True


async def revoke_lan_credentials():
    """Rotate the salt and persist the switch off in one write; only the switch-off route calls it."""
    global _listen_error
    async with state_lock:
        await _commit({
            **load_state(), "enabled": False, "salt": secrets.token_hex(32), "key": None,
            "issued": 0, "lastIssuedAt": None, "lastIssuedPeer": None,
        })
    _listen_error = None


async def disable_lan_access():
    """Close the listener, then revoke. Caller holds control_lock."""
    await close_listener()
    await revoke_lan_credentials()


class _Listener:
    def __init__(self, server, task, sock, port):
        self.server = server
        self.task = task
        self.sock = sock
        self.port = port


class _LanServer(uvicorn.Server):
    @contextlib.contextmanager
    def capture_signals(self):
        yield


async def _serve(server, sock):
    global _listen_error
    try:
        await server.serve(sockets=[sock])
    except (SystemExit, Exception):
        logger.exception("The LAN admin listener stopped unexpectedly")
        _listen_error = "listener_failed"
    finally:
        sock.close()


async def open_listener(app):
    global _listener, _listen_error
    if _listening():
        return
    await close_listener()
    _listen_error = None
    sock = None
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        if os.name != "nt":
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((LAN_ADMIN_HOST, LAN_ADMIN_PORT))
        sock.listen(100)
        sock.setblocking(False)
    except OSError as error:
        if sock is not None:
            sock.close()
        _listen_error = "port_in_use" if error.errno in ADDRESS_IN_USE else "listener_failed"
        logger.warning("Could not open the LAN admin listener (%s): %s", _listen_error, error)
        return
    config = uvicorn.Config(
        LanAdminApp(app), lifespan="off", log_config=None, access_log=False, proxy_headers=False,
        http="h11", ws="none", timeout_graceful_shutdown=3,
    )
    server = _LanServer(config)
    task = asyncio.create_task(_serve(server, sock))
    _listener = _Listener(server, task, sock, sock.getsockname()[1])
    try:
        async with asyncio.timeout(START_WAIT_S):
            while not server.started and not task.done():
                await asyncio.sleep(0.02)
    except TimeoutError:
        logger.warning("The LAN admin listener did not start within %d s", START_WAIT_S)


async def close_listener():
    global _listener, _closing
    listener = _listener
    if listener is None:
        return
    _closing = True
    try:
        listener.server.should_exit = True
        await asyncio.wait({listener.task}, timeout=CLOSE_WAIT_S)
        if not listener.task.done():
            listener.task.cancel()
            await asyncio.wait({listener.task}, timeout=1)
    except Exception:
        logger.exception("Could not close the LAN admin listener cleanly")
    finally:
        for server in getattr(listener.server, "servers", []):
            server.close()
        listener.sock.close()
        _listener = None
        _closing = False


def reset_run_state():
    """Drop what a previous in-process run left behind; the locks must bind to the new event loop."""
    global control_lock, state_lock, _listen_error, _closing
    control_lock = asyncio.Lock()
    state_lock = asyncio.Lock()
    _listen_error = None
    _closing = False


async def restore_listener(app):
    """Reopen the listener at startup when the persisted switch is on; never raises."""
    reset_run_state()
    try:
        if not lan_admin_available(app) or not load_state()["enabled"]:
            return
        delivery = getattr(app.state, "obc_delivery", None)
        if delivery is not None:
            result = getattr(app.state, "obc_startup_result", None)
            if not (
                isinstance(delivery, dict) and delivery.get("trial") is False
                and isinstance(result, dict) and result.get("strictReady") is True
            ):
                return
        await open_listener(app)
    except Exception:
        logger.exception("Could not restore the LAN admin listener")


def _page(status, message, link=False, refresh=False):
    head = '<meta http-equiv="refresh" content="0;url=/admin">' if refresh else ""
    anchor = '<p><a href="/admin">/admin</a></p>' if link else ""
    html = (
        '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"{head}<title>OpenBachelorS</title></head>"
        f'<body style="font-family:sans-serif;max-width:32em;margin:3em auto;padding:0 1em"><p>{message}</p>{anchor}</body></html>'
    )
    return HTMLResponse(html, status_code=status, headers=PAGE_HEADERS)


def _not_found():
    return JSONResponse({"detail": "Not Found"}, status_code=404, headers=NO_STORE)


def _peer(scope):
    client = scope.get("client")
    return client[0] if client and isinstance(client[0], str) else None


def _serving():
    return load_state()["enabled"] and not _closing


async def _verify(request):
    if request.method != "GET":
        return JSONResponse(
            {"detail": "Method Not Allowed"}, status_code=405, headers={**NO_STORE, "Allow": "GET"}
        )
    if verify_cookie(request.cookies.get(COOKIE_NAME)) is not None:
        return _page(200, "此浏览器已通过验证。", link=True)
    invalid = _page(403, "链接无效或已使用。请在启动器「本机服务」中点「刷新链接」，再打开新链接。")
    supplied = request.query_params.get("k")
    if not supplied:
        return invalid
    peer = _peer(request.scope)
    async with state_lock:
        state = load_state()
        key = state["key"]
        if not state["enabled"] or key is None or not hmac.compare_digest(
            supplied.encode("utf-8"), key.encode("ascii")
        ):
            return invalid
        now = int(time.time())
        used = {**state, "key": None, "issued": state["issued"] + 1, "lastIssuedAt": now, "lastIssuedPeer": peer}
        try:
            await _commit(used)
        except OSError:
            logger.exception("Could not save the LAN admin settings after a verify")
            return _page(500, "验证失败，请重试。")
        cookie = make_cookie(state["salt"], now)
    logger.info("LAN admin login from %s", peer)
    response = _page(200, "验证成功，正在打开网页后台…", link=True, refresh=True)
    response.headers.append(
        "set-cookie",
        f"{COOKIE_NAME}={cookie}; Max-Age={COOKIE_LIFETIME_S}; Path=/; HttpOnly; SameSite=Strict",
    )
    return response


class LanAdminApp:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return
        request = Request(scope)
        path = scope["path"]
        if not _serving():
            response = _not_found()
        elif path == VERIFY_PATH:
            response = await _verify(request)
        elif path in ("/admin", CPP_PATH) or path.startswith(("/admin/", CPP_PATH + "/")):
            expires = verify_cookie(request.cookies.get(COOKIE_NAME))
            if expires is not None:
                scope[LAN_SESSION_SCOPE_KEY] = {"expiresAt": expires}
                return await self.app(scope, receive, send)
            if is_loopback_host(_peer(scope)):
                return await self.app(scope, receive, send)
            if request.method == "GET" and (
                path == "/admin" or (path.startswith(CPP_PATH) and not path.startswith(CPP_OPEN_PREFIXES))
            ):
                response = _page(403, "此浏览器尚未验证，或登录已失效。请在启动器「本机服务」中复制局域网链接后打开。")
            else:
                response = _not_found()
        else:
            response = _not_found()
        await response(scope, receive, send)
