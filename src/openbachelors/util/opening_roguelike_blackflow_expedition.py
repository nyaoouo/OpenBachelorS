EXPEDITION_CHOICE = "choice_ro6_scout_3"
EXPEDITION_FLOOR = 2
EXPEDITION_RELIC = "rogue_6_relic_final_3"


def blackflow_expedition_route(game, *, cleared_default, has_eye, blackflow_v2=False):
    if (
        game["theme"] != "rogue_6" or game["mode"] != "NORMAL"
        or game["predefined"] is not None or not cleared_default or not has_eye
    ):
        return None
    return {"phase": "offered", "layoutVersion": 2} if blackflow_v2 else {"phase": "offered"}


def blackflow_expedition_pending():
    return {
        "index": "e_8", "type": "EXPEDITION",
        "content": {"expedition": {
            "type": "GUIDED", "cost": 0, "priceId": None, "_choiceId": EXPEDITION_CHOICE,
        }},
    }


def blackflow_expedition_depart(route, *, floor, node_id, choice, leave, recruited_ids, away_ids):
    floors = (2, 3, 4) if route and route.get("layoutVersion") == 2 else (EXPEDITION_FLOOR,)
    if (
        not route or route.get("phase") != "offered" or floor not in floors
        or not isinstance(node_id, str) or not node_id
        or leave or not isinstance(choice, str) or choice not in recruited_ids or choice in away_ids
    ):
        return None
    return {
        "phase": "away", "charInstId": choice, "departureFloor": floor, "originNode": node_id,
    }


def blackflow_expedition_return(route, *, floor):
    if not route or route.get("phase") != "away" or floor != route["departureFloor"] + 1:
        return None
    return {"phase": "returned", "charInstId": route["charInstId"], "hope": 2, "relicId": EXPEDITION_RELIC}
