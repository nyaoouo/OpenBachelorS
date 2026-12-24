import os
import re
from base64 import b64decode
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile

from ..const.filepath import SAV_DELTA_JSON


THUMBNAIL_DIR = Path(SAV_DELTA_JSON).parent / "diy-thumbnails"
THUMBNAIL_NAME = re.compile(r"[0-9a-f]{64}\.jpg")
LEGACY_THUMBNAIL = "http://127.0.0.1/thumbnail.jpg"


def store_diy_thumbnail(encoded):
    if encoded in (None, "", LEGACY_THUMBNAIL):
        return None
    if not isinstance(encoded, str):
        raise ValueError("Invalid preset thumbnail")
    jpeg = b64decode(encoded, validate=True)
    if not (jpeg.startswith(b"\xff\xd8\xff") and jpeg.endswith(b"\xff\xd9")):
        raise ValueError("Invalid preset thumbnail")
    name = f"{sha256(jpeg).hexdigest()}.jpg"
    destination = THUMBNAIL_DIR / name
    if destination.is_file():
        return name

    THUMBNAIL_DIR.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with NamedTemporaryFile(dir=THUMBNAIL_DIR, prefix=".thumb-", delete=False) as file:
            temporary = Path(file.name)
            file.write(jpeg)
        os.replace(temporary, destination)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return name


def find_diy_thumbnail(value):
    if not isinstance(value, str):
        return None
    name = value.rsplit("/", 1)[-1]
    if THUMBNAIL_NAME.fullmatch(name):
        file = THUMBNAIL_DIR / name
        if file.is_file():
            return file
    return None
