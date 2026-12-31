"""act1arkhub 奇象巡展: 画像册, the pictures the player draws; nobody has to review them here."""

from base64 import b64decode, b64encode
from hashlib import sha256
import secrets

from . import story
from .wire import fields, message


DRAFT, APPROVED = 0, 3
UPLOAD_SECONDS = 300
# Pictures by the name of their address; the client asks for the addresses again when one fails.
_served: dict[str, bytes] = {}


def _rules():
    return story.hub()["moduleData"]["arkpixelModule"]


def _publishes_left(progress, now):
    stages = [stage for _, stage in _rules()["releaseStageData"]]
    given = sum(stage["arkpixelReleaseTimes"] for stage in stages if stage["startTime"] <= now)
    return max(0, given - progress["counts"]["published"])


def _info(progress, number):
    row = progress["pictures"][str(number)]
    times = (row[key] for key in ("created", "updated", "published"))
    return message(int(number), row["md5"], row["status"], *times, row["revision"], 0)


def document(progress, now):
    shown = progress["shown"]
    return message(
        [_info(progress, number) for number in progress["pictures"]], None, shown["display"], shown["name"],
        shown["album"], progress["pixels"], _publishes_left(progress, now), None, None, shown["hide"],
    )


def change(progress, now, altered=(), deleted=(), staff=()):
    """The message about changed pictures. The client takes the choices and the count left as totals each time."""
    shown = progress["shown"]
    return message(
        [_info(progress, number) for number in altered], list(deleted), None, None, shown["display"], shown["name"],
        shown["album"], list(staff), _publishes_left(progress, now), None, shown["hide"],
    )


def upload_token(progress, body, now):
    """The credential for one upload, None when the album is full or the picture is gone."""
    request = fields(body)
    number = request.get(1, 0)
    if not number:
        if len(progress["pictures"]) >= _rules()["pixelConstData"]["arkpixelBagNum"]:
            return None
        progress["lastPicture"] += 1
        number = progress["lastPicture"]
    elif str(number) not in progress["pictures"]:
        return None
    token = secrets.token_hex(16)
    progress["upload"] = [token, number, request[2].decode()]
    return message(number, token, now + UPLOAD_SECONDS)


def upload(progress, token, picture, now):
    """Keep the uploaded picture as a draft; returns its id, None for a token that is spent."""
    if not progress["upload"] or progress["upload"][0] != token:
        return None
    (_, number, md5), progress["upload"] = progress["upload"], []
    old = progress["pictures"].get(str(number), {"created": now, "revision": 0})
    progress["pictures"][str(number)] = {
        "created": old["created"], "revision": old["revision"] + 1, "updated": now, "published": 0,
        "status": DRAFT, "md5": md5, "data": b64encode(picture).decode(),
    }
    return number


def uploaded(progress, body, now):
    """After an upload the client says whether to publish it at once."""
    request = fields(body)
    number = request.get(1, 0)
    if str(number) not in progress["pictures"]:
        return None
    if request.get(3, 0):
        publish(progress, number, now)
    return change(progress, now, altered=[number])


def publish(progress, number, now):
    row = progress["pictures"].get(str(number))
    if row is None or row["status"] == APPROVED or not _publishes_left(progress, now):
        return False
    row["status"], row["published"] = APPROVED, now
    progress["counts"]["published"] += 1
    return True


def delete(progress, number):
    for place in ("display", "album"):
        if progress["shown"][place] == number:
            progress["shown"][place] = 0
    return progress["pictures"].pop(str(number), None) is not None


def show(place):
    """The change of one choice: the picture over the head, that of the album, the name or hiding the picture."""
    def handle(progress, body, now):
        progress["shown"][place] = fields(body).get(1, 0)
        return change(progress, now)
    return handle


def addresses(progress, numbers):
    """{id: name of its address} of the pictures asked for."""
    found = {}
    for number in map(str, numbers):
        if number in progress["pictures"]:
            picture = b64decode(progress["pictures"][number]["data"])
            found[number] = sha256(picture).hexdigest()
            _served[found[number]] = picture
    return found


def served(name):
    return _served.get(name)
