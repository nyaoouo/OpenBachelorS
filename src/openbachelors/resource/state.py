from contextlib import contextmanager
from contextvars import ContextVar
import logging
from threading import Lock


_publication = ContextVar("opening_resource_publication", default=None)
_warnings = {}
_warnings_lock = Lock()
logger = logging.getLogger(__name__)


@contextmanager
def resource_view(runtime, active):
    token = _publication.set((runtime, active))
    try:
        yield
    finally:
        _publication.reset(token)


def resource_runtime():
    view = _publication.get()
    return view[0] if view else None


def active_resources():
    view = _publication.get()
    return view[1] if view else None


def record_warning(item: str, reason: str) -> None:
    with _warnings_lock:
        reasons = _warnings.setdefault(item, {})
        if reason in reasons:
            return
        reasons[reason] = None
    logger.warning("Resource warning %s: %s", item, reason)


def warning_items() -> list[dict]:
    with _warnings_lock:
        rows = [(item, tuple(reasons)) for item, reasons in _warnings.items()]
    return [
        {
            "id": item,
            "state": "on",
            "reason": reasons[0] + (f"（另有 {len(reasons) - 1} 项，见日志）" if len(reasons) > 1 else ""),
            "code": "warning",
        }
        for item, reasons in rows
    ]
