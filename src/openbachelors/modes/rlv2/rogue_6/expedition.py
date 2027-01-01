from ...run_economy import economy
from ..progress import ordinary_map


BLACKFLOW_SCOUT = "scene_ro6_scout_enter"
ERRAND_CHOICE = "choice_ro6_scout_1"
EXPEDITION_CHOICE = "choice_ro6_scout_3"
EXPEDITION_RELIC = "rogue_6_relic_final_3"


def offer_expedition_route(game, *, cleared_default, has_eye):
    if not ordinary_map(game) or not cleared_default or not has_eye:
        return None
    return {"phase": "offered"}


def expedition_pending(choice_id):
    return {
        "index": "e_8", "type": "EXPEDITION",
        "content": {"expedition": {
            "type": "GUIDED" if choice_id == EXPEDITION_CHOICE else "NORMAL", "cost": 0, "priceId": None,
            "_choiceId": choice_id,
        }},
    }


def expedition_depart(route, *, floor, node_id, choice, leave, recruited_ids, away_ids):
    if (
        not route or route.get("phase") != "offered" or floor not in economy("scout.floors")
        or not isinstance(node_id, str) or not node_id
        or leave or not isinstance(choice, str) or choice not in recruited_ids or choice in away_ids
    ):
        return None
    return {
        "phase": "away", "charInstId": choice, "departureFloor": floor, "originNode": node_id,
    }


def expedition_return(route, *, floor):
    if not route or route.get("phase") != "away" or floor != route["departureFloor"] + 1:
        return None
    hope = economy("scout.return").get("rogue_6_population", 0)
    return {"phase": "returned", "charInstId": route["charInstId"], "hope": hope, "relicId": EXPEDITION_RELIC}
