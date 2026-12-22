from ....util.const_json_loader import ConstJson
from ....util.player_data import OverlayJson


def map_evidence(player_data, key):
    if key not in player_data:
        return None
    stored = getattr(player_data, "json_with_delta", None)
    template = stored.const_json_like if isinstance(stored, OverlayJson) else None
    if not isinstance(template, ConstJson) or not template.is_dict or key not in template:
        return None
    original = template[key]
    if not isinstance(original, ConstJson) or not original.is_dict or not len(original):
        return None
    state = player_data[key]
    if not isinstance(state, OverlayJson):
        return None
    base = state.const_json_like
    # Opening profiles have both a pending and a saved overlay. A whole-map reset drops the seeded base.
    while isinstance(base, OverlayJson):
        base = base.const_json_like
    if isinstance(base, ConstJson) and base.is_dict:
        return state.copy(), base.copy()
