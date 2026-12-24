from .records import HUNTING_ACTIVITY_TYPE, KINDS, MEDALS, RECORDS, RERUN_TYPE, RESOURCES


ACTIVITY_ID = "act56side"  # what a saved setting without an activityId means; never moves


def local_reopen_record(activity_id):
    """The valid record for an id, else None."""
    record = RECORDS.get(activity_id) if isinstance(activity_id, str) else None
    return record.reopen if record is not None else None


def local_reopen_ids(*, kind=None, resources=None, medals=None):
    """Valid record ids, newest event first, filtered by each field given; a value outside its enumeration gives ()."""
    wanted = {"kind": (kind, KINDS), "resources": (resources, RESOURCES), "medals": (medals, MEDALS)}
    if any(value is not None and value not in allowed for value, allowed in wanted.values()):
        return ()
    return tuple(
        record.id for record in RECORDS
        if record.reopen is not None
        and all(value is None or getattr(record.reopen, field) == value for field, (value, _) in wanted.items())
    )
