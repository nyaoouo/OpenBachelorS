from collections.abc import Callable
import logging
import re
import threading


Sink = Callable[[str, str | None], None]
PHASES: tuple[str, ...] = (
    "import", "profiles", "fingerprint", "restore", "settings", "inputs", "compile", "publish", "jobs", "assets", "ready",
)
logger = logging.getLogger(__name__)
_PHASE = re.compile(r"[a-z][a-z0-9-]{0,31}")
_DETAIL_LIMIT = 40
_lock = threading.Lock()
_sink: Sink | None = None
_last_phase = "startup"
_sink_failure_logged = False
_adapter_failure_logged = False


def install(sink: Sink | None) -> None:
    """Make `sink` the process-wide receiver of progress reports; `None` removes it."""
    global _sink
    if sink is not None and not callable(sink):
        raise TypeError("a startup progress sink must be callable or None")
    with _lock:
        _sink = sink


def installed() -> bool:
    return _sink is not None


def report(phase: str, detail: str | None = None) -> None:
    """Pass one progress report to the installed sink, if any; the sink never runs concurrently with itself."""
    global _sink, _last_phase, _sink_failure_logged
    if _sink is None:
        return
    name = phase if isinstance(phase, str) and _PHASE.fullmatch(phase) else "startup"
    text = None if detail is None or detail == "" else str(detail)[:_DETAIL_LIMIT]
    with _lock:
        sink = _sink
        if sink is None:
            return
        _last_phase = name
        try:
            sink(name, text)
        except Exception:
            _sink = None
            if not _sink_failure_logged:
                _sink_failure_logged = True
                logger.warning("The startup progress sink failed and was removed", exc_info=True)


def tick(detail: str | None = None) -> None:
    report(_last_phase, detail)


def _guarded(method):
    def call(*args, **kwargs):
        global _adapter_failure_logged
        try:
            method(*args, **kwargs)
        except Exception:
            if not _adapter_failure_logged:
                _adapter_failure_logged = True
                logger.warning("A startup progress report was dropped", exc_info=True)

    call.__name__, call.__doc__ = method.__name__, method.__doc__
    return call


class StartupBuildProgress:
    """Stands in for the job progress of a startup build and only emits reports; callable from any thread."""

    @_guarded
    def phase(self, phase):
        match phase:
            case "checking":
                report("inputs")
            case "compiling":
                report("compile")
            case "verifying":
                report("publish")
            case _:
                tick()

    @_guarded
    def resource(self, event):
        total = event.total
        if event.kind == "download_bytes" and type(total) is int and total > 0:
            report("inputs", f"{event.received / 2**20:.1f}/{total / 2**20:.1f} MB")
        else:
            tick()

    @_guarded
    def resources(self, assets):
        tick()

    @_guarded
    def compile(self, finished, total, name):
        report("compile", f"{finished}/{total}")
