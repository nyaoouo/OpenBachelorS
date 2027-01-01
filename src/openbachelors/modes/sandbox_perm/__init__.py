"""sandbox_perm 生息演算: code shared by its versions."""
from ...registry import Registry
from .base import Topic

# This file and the version packages import no route or rule code at module top: every module of the mode runs them.


def _topics():
    from .act1sandbox import entry as act1sandbox
    from .sandbox_1 import entry as sandbox_1
    from .sandbox_2 import entry as sandbox_2

    return sandbox_1.ENTRY, sandbox_2.ENTRY, act1sandbox.ENTRY


# Registration order is the order of the route list, of the reply projections and of the hooks
TOPICS: Registry[Topic] = Registry("sandbox-topics", _topics)
