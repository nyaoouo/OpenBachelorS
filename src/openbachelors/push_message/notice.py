"""notice 重要通知: the sentences in the releases' "notice" lists that an account has still to confirm."""
import time
import zlib

from ..util.const_json_loader import const_json_loader
from ..util.runtime_announcement import ANNOUNCEMENT_JSON


# Extra save: {"read": sentence checksums, "number": the last pop-up number, "entry": its release}.
NOTICE = "notice"


def _releases():
    return const_json_loader[ANNOUNCEMENT_JSON].copy().get("releases") or []


def _sentences(releases):
    """{checksum: sentence}, newest release first; a sentence is known by the date of its release and its text."""
    return {
        zlib.crc32(f"{release['date']}{text}".encode()): text
        for release in releases for text in release.get("notice") or ()
    }


def _record(extra, releases):
    if NOTICE not in extra:
        # An account seen for the first time is told only what the newest release says.
        extra[NOTICE] = {"read": list(_sentences(releases[1:]))}
    return extra[NOTICE]


def open_sentences(extra):
    releases = _releases()
    read = set(_record(extra, releases)["read"])
    return {key: text for key, text in _sentences(releases).items() if key not in read}


def confirm(extra, keys):
    record = _record(extra, _releases())
    record["read"] = sorted({*record["read"], *keys})


def login(player_data):
    """Give a login with an open sentence its own pop-up number, so that Home opens the window again."""
    if not player_data.is_opening:
        return
    releases = _releases()
    record = _record(player_data.extra_save.save_obj, releases)
    known = _sentences(releases)
    record["read"] = [key for key in record["read"] if key in known]
    if known.keys() - set(record["read"]):
        record.update(number=str(int(time.time())), entry=releases[0]["id"])


def pop_up_number(player_data, entry):
    """The number of the last login with an open sentence; kept until the next release, so 确认 opens nothing again."""
    if not player_data.is_opening:
        return None
    record = player_data.extra_save.save_obj.get(NOTICE, {})
    return record["number"] if record.get("entry") == entry else None
