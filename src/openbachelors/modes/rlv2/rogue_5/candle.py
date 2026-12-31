from ..base import ThemeModule


YAN_CANDLE_TICKET = "rogue_5_recruit_ticket_only_candle"
YAN_CANDLE_BUFF = "rogue_5_candle_1"
YAN_SCOUT_CHOICE = "choice_ro5_scout_3"

# The floor a source of a candle ticket is tied to; None: any. "camp" is 借用司岁台库存, once a run (PRTS).
_TICKET_FLOORS = {"smoke": 1, "camp": None}


def _present_recruits(recruited_ids, away_ids):
    away = set(away_ids)
    return (char_id for char_id in dict.fromkeys(recruited_ids) if char_id not in away)


def candle_candidates(state, *, recruited_ids, away_ids) -> tuple[str, ...]:
    if state is None:
        return ()
    lit = set(state.get("litIds", ()))
    return tuple(char_id for char_id in _present_recruits(recruited_ids, away_ids) if char_id not in lit)


def candle_ticket(state, *, source, floor, recruited_ids, away_ids) -> dict | None:
    if (
        state is None or source not in _TICKET_FLOORS or _TICKET_FLOORS[source] not in (None, floor)
        or source in state.get("issuedSources", ())
    ):
        return None
    candidates = candle_candidates(state, recruited_ids=recruited_ids, away_ids=away_ids)
    if not candidates:
        return None
    return {"ticketId": YAN_CANDLE_TICKET, "source": source, "eligibleIds": candidates}


def candle_mark(state, *, source, char_inst_id, recruited_ids, away_ids) -> str | None:
    if state is None or source not in _TICKET_FLOORS or source not in state.get("issuedSources", ()):
        return None
    if char_inst_id in candle_candidates(state, recruited_ids=recruited_ids, away_ids=away_ids):
        return char_inst_id
    return None


def candle_depart(state, *, floor, node_id, hp, char_inst_id, recruited_ids, away_ids) -> dict | None:
    if (
        state is None or floor not in (1, 2, 3) or not isinstance(node_id, str) or not node_id
        or hp < 2 or str(floor) in state.get("departures", {})
        or char_inst_id not in candle_candidates(state, recruited_ids=recruited_ids, away_ids=away_ids)
    ):
        return None
    return {"charInstId": char_inst_id, "nodeId": node_id, "departureFloor": floor, "hpCost": 1}


def candle_return(state, *, floor, recruited_ids, away_ids) -> dict | None:
    if state is None or floor not in (2, 3, 4):
        return None
    departure_floor = floor - 1
    departure = state.get("departures", {}).get(str(departure_floor))
    if departure is None or departure["returned"] is not False:
        return None
    char_inst_id = departure["charInstId"]
    if char_inst_id not in recruited_ids or char_inst_id not in away_ids:
        return None
    return {"charInstId": char_inst_id, "departureFloor": departure_floor, "isCandle": True}


def candle_available(state, *, recruited_ids, away_ids) -> tuple[str, ...]:
    if state is None:
        return ()
    lit = set(state.get("litIds", ()))
    return tuple(char_id for char_id in _present_recruits(recruited_ids, away_ids) if char_id in lit)


ENTRY = ThemeModule(id="CANDLE")
