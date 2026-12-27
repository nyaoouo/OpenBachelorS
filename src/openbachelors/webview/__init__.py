"""Official pages the client opens in its web view, served by us with our own data behind them."""
from ..registry import Registry
from .base import WebPage


def _entries():
    # Imported at call time: the modes import much of the app.
    from ..modes.auto_chess_perm import player_summary, update_log
    from ..modes.rlv2.rogue_1 import player_summary as rogue_1
    from ..modes.rlv2.rogue_2 import player_summary as rogue_2
    from ..modes.rlv2.rogue_3 import player_summary as rogue_3
    from ..modes.rlv2.rogue_4 import player_summary as rogue_4
    from ..modes.rlv2.rogue_5 import player_summary as rogue_5
    from ..modes.rlv2.rogue_6 import player_summary as rogue_6
    from ..modes.sandbox_perm.sandbox_1 import player_summary as sandbox_1
    from ..modes.sandbox_perm.sandbox_2 import player_summary as sandbox_2

    return (
        player_summary.ENTRY, update_log.ENTRY,
        rogue_1.ENTRY, rogue_2.ENTRY, rogue_3.ENTRY, rogue_4.ENTRY, rogue_5.ENTRY, rogue_6.ENTRY,
        sandbox_1.ENTRY, sandbox_2.ENTRY,
    )


PAGES: Registry[WebPage] = Registry("webview-pages", _entries)
