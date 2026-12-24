import json
import logging
import os
import time
from pathlib import Path
from stat import S_ISDIR, S_ISLNK, S_ISREG

from ..const.filepath import OPENING_SAV_DIRPATH
from .profile_store import (
    decode_opening_profile_dir,
    encode_opening_profile_dir,
    get_opening_profile_path,
    write_opening_profile,
)
from .windows_sharing import retry_windows_sharing


logger = logging.getLogger(__name__)
LAYOUT_RECORD_PATH = Path("admin_data/opening_save_layout.json")
SOCIAL_PATH = Path("admin_data/base_social.json")
RECORD_KINDS = ("runs", "reassignments")


class SaveLayoutError(RuntimeError):
    def __init__(self, failures):
        super().__init__(f"Opening save layout migration failed: {failures}")
        self.failures = failures


def parked_id(base, save_dir):
    if not isinstance(base, str):
        raise TypeError("base must be a str")
    number = 1
    while os.path.lexists(get_opening_profile_path(save_dir, f"{base}（暂存{number}）").parent):
        number += 1
    return f"{base}（暂存{number}）"


def _classify(save_dir, result):
    """Returns the legacy save names; fills skipped and failures."""
    legacy = []
    for entry in sorted(save_dir.iterdir()):
        try:
            mode = entry.lstat().st_mode
            if S_ISLNK(mode):
                result["skipped"].append({"entry": entry.name, "kind": "link"})
            elif not S_ISDIR(mode):
                result["skipped"].append({"entry": entry.name, "kind": "file"})
            elif decode_opening_profile_dir(entry.name) is not None:
                continue
            elif not _has_regular_profile(entry):
                result["skipped"].append({"entry": entry.name, "kind": "no-profile"})
            else:
                legacy.append(entry.name)
        except OSError as error:
            result["failures"].append({"entry": entry.name, "error": type(error).__name__})
            logger.warning("Could not inspect opening save entry %s", entry, exc_info=True)
    return legacy


def _has_regular_profile(directory):
    try:
        return S_ISREG((directory / "profile.json").lstat().st_mode)
    except FileNotFoundError:
        return False


def _alias_logins(save_dir, legacy, social_path):
    try:
        uids = json.loads(Path(social_path).read_text(encoding="utf-8"))["uids"]
        if not isinstance(uids, dict):
            raise ValueError("uids is not an object")
    except FileNotFoundError:
        return []
    except (OSError, ValueError, KeyError, TypeError) as error:
        logger.warning("Could not read social registry %s: %r", social_path, error)
        return []
    aliases = []
    for key in uids:
        if (
            not isinstance(key, str)
            or key in ("", ".", "..")
            or Path(key).name != key
            or key in legacy
            or not (save_dir / key).is_dir()
        ):
            continue
        real = Path(os.path.realpath(save_dir / key)).name
        if real in legacy and real != key:
            aliases.append({"login": key, "save": real})
    return aliases


def migrate_opening_save_layout(save_dir=None, *, record_path=None, social_path=None):
    save_dir = Path(OPENING_SAV_DIRPATH if save_dir is None else save_dir)
    social_path = SOCIAL_PATH if social_path is None else social_path
    result = {"moved": [], "parked": [], "aliases": [], "skipped": [], "failures": []}
    try:
        legacy = _classify(save_dir, result)
    except FileNotFoundError:
        return result
    except OSError as error:
        logger.warning("Could not list opening saves in %s", save_dir, exc_info=True)
        result["failures"].append({"entry": None, "error": type(error).__name__})
        return result

    if legacy:
        result["aliases"] = _alias_logins(save_dir, legacy, social_path)
    # Log aliases before any rename: a kill mid-pass would otherwise lose them for good.
    for item in result["aliases"]:
        logger.warning("Login %s reached legacy save %s through the file system", item["login"], item["save"])
    for old in legacy:
        target = save_dir / encode_opening_profile_dir(old)
        try:
            if os.path.lexists(target):
                parked = parked_id(old, save_dir)
                retry_windows_sharing(os.rename, save_dir / old, save_dir / encode_opening_profile_dir(parked))
                result["parked"].append({"from": old, "id": parked})
                logger.info("Parked legacy opening save %s as %s", old, parked)
            else:
                retry_windows_sharing(os.rename, save_dir / old, target)
                result["moved"].append([old, target.name])
                logger.info("Moved legacy opening save %s to %s", old, target.name)
        except OSError as error:
            result["failures"].append({"entry": old, "error": type(error).__name__})
            logger.warning("Could not move legacy opening save %s", old, exc_info=True)

    for item in result["skipped"]:
        logger.warning("Skipped opening save entry %s (%s)", item["entry"], item["kind"])
    if result["moved"] or result["parked"]:
        append_layout_record("runs", {
            "time": int(time.time()),
            "moved": result["moved"],
            "parked": result["parked"],
            "aliases": result["aliases"],
            "skipped": result["skipped"],
        }, record_path)
    return result


def append_layout_record(kind, entry, record_path=None):
    if kind not in RECORD_KINDS:
        raise ValueError(f"Unknown layout record kind: {kind!r}")
    record_path = Path(LAYOUT_RECORD_PATH if record_path is None else record_path)
    try:
        record = json.loads(record_path.read_text(encoding="utf-8"))
        if (
            not isinstance(record, dict)
            or record.get("schema") != 1
            or not all(isinstance(record.get(name), list) for name in RECORD_KINDS)
        ):
            raise ValueError("unexpected layout record shape")
    except FileNotFoundError:
        record = {"schema": 1, "runs": [], "reassignments": []}
    except (OSError, ValueError) as error:
        logger.warning("Layout record %s is unreadable and was left as is: %r", record_path, error)
        return
    record[kind].append(entry)
    try:
        write_opening_profile(record_path, record)
    except OSError:
        logger.warning("Could not write layout record %s", record_path, exc_info=True)
