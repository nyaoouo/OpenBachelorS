"""act21side 叙拉古人: the medals of its cards, areas and opera comments."""
from ....stages.siracusa_map import CARD_COMPLETED, GROUP_ID, RING_COMPLETED, RING_TAKE_REWARD, siracusa_map_tables
from ._evidence import map_evidence
from .base import Mechanic


TEMPLATES = frozenset({"ActivityFinishCharCardTask", "ActivityUnlockSiracusaArea", "ActivityLikeOperaComment"})


def _completed_card(card, required_rings):
    if not isinstance(card, dict) or not required_rings:
        return False
    rings = card.get("taskRing")
    if not isinstance(rings, dict):
        return False
    for ring_id in required_rings[:-1]:
        ring = rings.get(ring_id)
        if not isinstance(ring, dict) or ring.get("state") != RING_COMPLETED:
            return False
    final = rings.get(required_rings[-1])
    return isinstance(final, dict) and final.get("state") in (RING_TAKE_REWARD, RING_COMPLETED)


def qualifying_medals(player_data, suite):
    evidence = map_evidence(player_data, "siracusaMap")
    if evidence is None:
        return set()
    state, base = evidence
    if not all(isinstance(state.get(key), dict) for key in ("card", "area", "opera")):
        return set()

    tables = siracusa_map_tables()
    base_cards = base.get("card", {})
    if not isinstance(base_cards, dict):
        return set()
    finished_cards = {
        card_id for card_id, rings in tables["cards"].items()
        if not (isinstance(base_cards.get(card_id), dict) and base_cards[card_id].get("state") == CARD_COMPLETED)
        and not _completed_card(base_cards.get(card_id), rings)
        and _completed_card(state["card"].get(card_id), rings)
    }

    base_areas = base.get("area", {})
    if not isinstance(base_areas, dict):
        return set()
    opened_areas = {
        area_id for area_id, (kind, stage) in tables["areas"].items()
        if type(state["area"].get(area_id)) is int and state["area"][area_id] == 1
        and (area_id not in base_areas or (kind == "STAGE_UNLOCK" and stage is None))
    }

    base_opera = base.get("opera", {})
    if not isinstance(base_opera, dict):
        return set()
    base_likes = base_opera.get("like", {})
    likes = state["opera"].get("like", {})
    if not isinstance(base_likes, dict) or not isinstance(likes, dict):
        return set()
    known_pairs = {(card_id, opera_id) for opera_id, card_id in tables["comments"].values()}
    liked_cards = {
        card_id for card_id, opera_id in likes.items()
        if card_id not in base_likes and isinstance(opera_id, str) and (card_id, opera_id) in known_pairs
    }

    qualified = set()
    for rule in suite.medals:
        template = rule["template"]
        if template not in TEMPLATES:
            continue
        params = rule["unlockParam"]
        target = int(params[-1])
        if target <= 0:
            continue
        if template == "ActivityFinishCharCardTask":
            progress = len(finished_cards)
        elif template == "ActivityUnlockSiracusaArea":
            progress = len(set(params[0].split(";")) & opened_areas)
        else:
            progress = len(liked_cards)
        if progress >= target:
            qualified.add(rule["medalId"])
    return qualified


ENTRY = Mechanic(
    id="act21side", keys=(GROUP_ID,),
    templates=TEMPLATES, qualifying_medals=qualifying_medals,
)
