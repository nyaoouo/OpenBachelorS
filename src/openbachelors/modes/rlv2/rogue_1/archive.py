"""rogue_1 傀影与猩红孤钻: 剧目 on the archive and the settlement page."""
from ..base import ArchivePage


def _capsules_gained(current, run):
    return [fact["itemId"] for fact in run.get("facts", ()) if fact["kind"] == "capsule_gain"]


ARCHIVE = (ArchivePage(page="capsule", met=_capsules_gained),)
# One is held at a time, so the list of the page can only be those of the whole run.
ENDING_LISTS = {"capsuleList": _capsules_gained}
