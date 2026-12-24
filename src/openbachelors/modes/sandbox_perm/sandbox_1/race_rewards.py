RewardItem = tuple[str, str, int]

_GOLD = ("sandbox_1_gold", "COIN")
_TOKEN = ("sandbox_1_slugitem_1", "SLUGITEM")
_STONE = ("sandbox_1_diamond", "BUILDINGMAT")
_CONDIMENT = ("sandbox_1_condiment", "FOODMAT")
_FOOD_29 = ("sandbox_1_food_29", "FOOD")
_FOOD_11 = ("sandbox_1_food_11", "FOOD")

_FIRST_REWARDS = {
    1: ((*_GOLD, 150), (*_TOKEN, 20), (*_STONE, 5), (*_CONDIMENT, 3), (*_FOOD_29, 1)),
    # The second-place bundle uses local amounts.
    2: ((*_GOLD, 90), (*_TOKEN, 14), (*_STONE, 3), (*_CONDIMENT, 2), (*_FOOD_11, 1)),
    # The third-place bundle was observed; its first-award classification is inferred.
    3: ((*_GOLD, 30), (*_TOKEN, 8), (*_STONE, 2), (*_CONDIMENT, 1), (*_FOOD_11, 1)),
}
_BASE_REWARDS = {
    1: ((*_GOLD, 100), (*_TOKEN, 10), (*_STONE, 1), (*_CONDIMENT, 1)),
    # The gold-only rewards for places 2 through 5 use local amounts.
    2: ((*_GOLD, 20),),
    3: ((*_GOLD, 10),),
    4: ((*_GOLD, 5),),
    5: ((*_GOLD, 1),),
}
# Practice uses a local first-finish reward.
_FIRST_PRACTICE_REWARDS = ((*_GOLD, 10), (*_TOKEN, 1))


def select_race_rewards(
    place, *, practice, valid_finish, claimed_places=(),
) -> tuple[tuple[RewardItem, ...], str | None]:
    if not valid_finish:
        return (), None
    if practice:
        if "pass" in claimed_places:
            return (), None
        return _FIRST_PRACTICE_REWARDS, "pass"
    if type(place) is not int or place not in _BASE_REWARDS:
        return (), None
    claim = str(place)
    if place in _FIRST_REWARDS and claim not in claimed_places:
        return _FIRST_REWARDS[place], claim
    return _BASE_REWARDS[place], None
