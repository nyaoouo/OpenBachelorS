from ...util import resource_runtime_state
from ...util.opening_medals import has_earned_medal
from ...util.opening_retro import opening_retro_opened, opening_retro_stage_stars, opening_retro_trail
from .availability import available_suite
from .phases import native_phase_rows, phase_catalog_digest, phase_row, suite_early, suite_phases
from .progress import award_suite_medals


PHASE_DIGEST_KEY = "permanentSideStoryMedalsPhaseDigest"
PHASE_EXPOSURE_KEY = "permanentSideStoryMedalsExposure"


def phase_row_exposed(retro_id: str, reward_id: str, now: int) -> bool:
    """True when the active resource publication exposes this row for the current catalog digest and early state."""
    active = resource_runtime_state.active_resources()
    if active is None or active.settings.get(PHASE_DIGEST_KEY) != phase_catalog_digest():
        return False
    record = active.settings[PHASE_EXPOSURE_KEY]
    return (
        reward_id in record["rows"].get(retro_id, ())
        and retro_id in record.get("selected", ())
        and (retro_id in record.get("early", ())) == suite_early(retro_id, now)
        and record.get("snapshot", now + 1) <= now
    )


def award_claimed_retro_medals(player_data, retro_id, timestamp, *, reward_id=None):
    suite = available_suite(retro_id, timestamp)
    if suite is None or not opening_retro_opened(player_data, retro_id, timestamp):
        return []
    trail = opening_retro_trail(retro_id)
    tracks = player_data["retro"]["trail"]
    if trail is None or retro_id not in tracks:
        return []

    phases = suite_phases(retro_id)
    stars = opening_retro_stage_stars(player_data, phases.star_stage_ids)
    claims = tracks[retro_id]
    native_ids = {row.native_reward_id for row in phases.rows if row.native_reward_id is not None}
    if reward_id is not None:
        native_ids &= {reward_id}
    qualifying_ids = [
        medal_id for native_id in sorted(native_ids) if native_id in claims and claims[native_id] == 1
        for row in native_phase_rows(retro_id, native_id) if stars >= row.star_count for medal_id in row.granted_ids
    ]
    awarded = award_suite_medals(player_data, suite, qualifying_ids, timestamp) if qualifying_ids else []
    if reward_id is not None:
        owned = player_data["medal"]["medals"]
        for row in native_phase_rows(retro_id, reward_id):
            if has_earned_medal(owned, row.medal_id) and phase_row_exposed(retro_id, row.reward_id, timestamp):
                claims[row.reward_id] = 1
    return awarded


def claim_phase_row(player_data, retro_id: str, reward_id: str, timestamp: int) -> list[dict] | None:
    """Claim one permanentMedal_* row; None when reward_id is not a phase row of retro_id."""
    row = phase_row(retro_id, reward_id)
    if row is None:
        return None
    suite = available_suite(retro_id, timestamp)
    if (
        not phase_row_exposed(retro_id, reward_id, timestamp)
        or suite is None
        or not opening_retro_opened(player_data, retro_id, timestamp)
        or opening_retro_stage_stars(player_data, suite_phases(retro_id).star_stage_ids) < row.star_count
    ):
        return []
    tracks = player_data["retro"]["trail"]
    if retro_id in tracks and reward_id in tracks[retro_id] and tracks[retro_id][reward_id] == 1:
        return []

    owned = player_data["medal"]["medals"]
    items = []
    if not has_earned_medal(owned, row.medal_id):
        if row.medal_id not in award_suite_medals(player_data, suite, row.granted_ids, timestamp):
            return []
        items.append({"id": row.medal_id, "type": "MEDAL", "count": 1})
    if retro_id not in tracks:
        tracks[retro_id] = {}
    tracks[retro_id][reward_id] = 1
    return items


def sync_phase_state(player_data, retro_id: str, timestamp: int) -> None:
    """Create the trail key and mark owned exposed rows claimed; the caller checked availability and the open block."""
    phases = suite_phases(retro_id)
    exposed = [row for row in phases.rows if phase_row_exposed(retro_id, row.reward_id, timestamp)]
    if not exposed:
        return

    tracks = player_data["retro"]["trail"]
    if retro_id not in tracks and (phases.source == "generated" or suite_early(retro_id, timestamp)):
        tracks[retro_id] = {}
    owned = player_data["medal"]["medals"]
    for row in exposed:
        if not has_earned_medal(owned, row.medal_id):
            continue
        if retro_id not in tracks:
            tracks[retro_id] = {}
        if row.reward_id not in tracks[retro_id] or tracks[retro_id][row.reward_id] != 1:
            tracks[retro_id][row.reward_id] = 1
