from ....const.filepath import SANDBOX_PERM_TABLE
from ....util.const_json_loader import const_json_loader
from ...run_economy import economy


RewardItem = tuple[str, str, int]


def _bundle(rows):
    items = const_json_loader[SANDBOX_PERM_TABLE]["itemData"]
    return tuple((f"sandbox_1_{item}", items[f"sandbox_1_{item}"]["itemType"], count) for item, count in rows)


def select_race_rewards(
    place, *, practice, valid_finish, claimed_places=(),
) -> tuple[tuple[RewardItem, ...], str | None]:
    if not valid_finish:
        return (), None
    if practice:
        if "pass" in claimed_places:
            return (), None
        return _bundle(economy("race.practice_rewards")), "pass"
    first, later = economy("race.first_rewards"), economy("race.rewards")
    if type(place) is not int or place not in later:
        return (), None
    claim = str(place)
    if place in first and claim not in claimed_places:
        return _bundle(first[place]), claim
    return _bundle(later[place]), None
