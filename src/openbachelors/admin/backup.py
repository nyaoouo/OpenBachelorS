import asyncio
import logging
from pathlib import Path
from tempfile import TemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile

from ..const.filepath import MULTI_USER_SAV_DIRPATH, OPENING_SAV_DIRPATH, SAV_DELTA_JSON
from .gacha import GACHA_OVERRIDES_PATH, pool_overrides_lock
from .battle_reports import REPORT_DIR, REPORT_NAME
from ..util.item_audit import SETTINGS_PATH as ITEM_AUDIT_SETTINGS_PATH
from ..quest.drops import STAGE_DROPS_PATH
from ..util.profile_store import get_opening_profile_lock
from ..social.friends import OPENING_SOCIAL_PATH
from ..char_build.favor import TRUST_SETTINGS_PATH
from ..util.windows_sharing import retry_windows_sharing


logger = logging.getLogger(__name__)


SAVE_ROOTS = (Path(OPENING_SAV_DIRPATH), Path(SAV_DELTA_JSON).parent, Path(MULTI_USER_SAV_DIRPATH))


def write_save_files(archive, directory):
    for path in sorted(directory.rglob("*")):
        if path.is_file() and not path.name.startswith("."):
            archive.write(path, path.as_posix())


def write_report_files(archive, directory):
    try:
        paths = sorted(directory.iterdir())
    except (FileNotFoundError, NotADirectoryError):
        return
    for path in paths:
        if not REPORT_NAME.fullmatch(path.name):
            continue
        try:
            content = retry_windows_sharing(path.read_bytes)
        except FileNotFoundError:
            continue
        except OSError as error:
            logger.warning("Skipping unreadable battle report %s: %s", path, type(error).__name__)
            continue
        archive.writestr(path.as_posix(), content)


def write_gacha_settings(archive):
    with pool_overrides_lock:
        try:
            content = GACHA_OVERRIDES_PATH.read_bytes()
        except FileNotFoundError:
            return
    archive.writestr(GACHA_OVERRIDES_PATH.as_posix(), content)


def write_multiplier_settings(archive):
    for path in (STAGE_DROPS_PATH, TRUST_SETTINGS_PATH, ITEM_AUDIT_SETTINGS_PATH):
        try:
            content = path.read_bytes()
        except FileNotFoundError:
            continue
        archive.writestr(path.as_posix(), content)


def write_opening_files(archive, path):
    archive.write(path, path.as_posix())
    write_save_files(archive, path.parent / "backups")
    write_save_files(archive, path.parent / "replay")
    write_save_files(archive, path.parent / "channel")
    write_report_files(archive, path.parent / REPORT_DIR)
    write_save_files(archive, path.parent / "item_audit")


async def finish_archive_write(write, *args):
    task = asyncio.create_task(asyncio.to_thread(write, *args))
    try:
        await asyncio.shield(task)
    except asyncio.CancelledError:
        # Keep the archive and the profile lock alive until this write has finished.
        await asyncio.gather(task, return_exceptions=True)
        raise


async def create_save_backup():
    backup = TemporaryFile()
    try:
        with ZipFile(backup, "w", ZIP_DEFLATED) as archive:
            opening, *legacy = SAVE_ROOTS
            for path in sorted(opening.glob("*/profile.json")):
                async with get_opening_profile_lock(path):
                    await finish_archive_write(write_opening_files, archive, path)
            if OPENING_SOCIAL_PATH.is_file():
                archive.writestr(OPENING_SOCIAL_PATH.as_posix(), OPENING_SOCIAL_PATH.read_bytes())
            for directory in legacy:
                await finish_archive_write(write_save_files, archive, directory)
            await finish_archive_write(write_gacha_settings, archive)
            await finish_archive_write(write_multiplier_settings, archive)
        backup.seek(0)
        return backup
    except BaseException:
        backup.close()
        raise
