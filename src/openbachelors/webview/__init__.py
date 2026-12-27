"""Official pages the client opens in its web view, served by us with our own data behind them."""
from ..registry import Registry
from .base import WebPage


def _entries():
    # Imported at call time: the modes import much of the app.
    from ..modes.auto_chess_perm import player_summary, update_log

    return (player_summary.ENTRY, update_log.ENTRY)


PAGES: Registry[WebPage] = Registry("webview-pages", _entries)
