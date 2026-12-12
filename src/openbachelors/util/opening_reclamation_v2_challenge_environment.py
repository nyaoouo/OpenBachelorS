from .opening_reclamation_v2_base import PLANTER


def challenge_planter_yield(buildings):
    return sum(row["key"] == PLANTER and row["hpRatio"] > 0 for row in buildings)
