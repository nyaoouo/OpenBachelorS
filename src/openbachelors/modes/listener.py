"""TCP listener for a game mode with its own protocol."""

import asyncio
import logging
import socket
import struct
import sys
from contextlib import suppress
from functools import partial

from ..const.filepath import CONFIG_JSON
from ..resource.stock_base import log_unsupported
from ..util.const_json_loader import const_json_loader


logger = logging.getLogger(__name__)
# struct linger {on, 0 seconds}
RESET_ON_CLOSE = struct.pack("hh" if sys.platform == "win32" else "ii", 1, 0)


def reset(writer):
    """Close a connection the client still wants: it connects again after a reset, but waits for good after an
    orderly close (Server._NetStateChanged)."""
    if not writer.is_closing():
        connection = writer.get_extra_info("socket")._sock
        connection.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, RESET_ON_CLOSE)
        writer.transport.abort()
        # On Windows the transport would shut it down before the close, which is an orderly end.
        connection.close()


class Listener:
    def __init__(self, key, default, item, title):
        self.key, self.default = key, default
        self.item, self.title = item, title
        self._server = None
        self._connections = {}

    def listening(self) -> bool:
        return self._server is not None

    def _address(self):
        config = const_json_loader[CONFIG_JSON]
        return config[self.key] if self.key in config else self.default

    def endpoint(self, host: str) -> tuple[str, int]:
        """Advertise the host the client reached in adaptive mode."""
        own, _, port = self._address().rpartition(":")
        return (host if const_json_loader[CONFIG_JSON]["adaptive"] else own), int(port)

    async def start(self, handler):
        if self.listening():
            return
        try:
            host, port = self.endpoint(const_json_loader[CONFIG_JSON]["host"])
            self._server = await asyncio.start_server(partial(self._serve, handler), host, port)
        except (OSError, OverflowError, ValueError) as error:
            address = self._address()
            logger.warning("Could not listen at %s: %s", address, error)
            log_unsupported(self.item, f"无法监听 {address}（端口可能已被占用），{self.title}无法连接。")

    async def _serve(self, handler, reader, writer):
        self._connections[writer] = asyncio.current_task()
        try:
            if self.listening():
                await handler(reader, writer)
        except (asyncio.IncompleteReadError, ConnectionError):
            pass
        except Exception:
            logger.exception("A %s connection was dropped", self.key)
            reset(writer)
        finally:
            writer.close()
            with suppress(OSError):
                await writer.wait_closed()
            del self._connections[writer]

    async def stop(self):
        server, self._server = self._server, None
        if server is None:
            return
        server.close()
        for writer in self._connections:
            reset(writer)
        await server.wait_closed()
        if self._connections:
            await asyncio.gather(*self._connections.values())
