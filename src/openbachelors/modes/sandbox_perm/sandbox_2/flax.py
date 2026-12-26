from ...run_economy import economy


FLAX = "sandbox_2_flax"


def flax_credit(config, statis, node_id, completed_tasks, *, can_continue, success, credited) -> int:
    """Flax produced in one battle day; bought flax does not count."""
    gained = statis.get("gainItem") if isinstance(statis, dict) else None
    if isinstance(gained, dict):
        goods, bought = config["shopGoodData"], statis.get("battleShopInfo")
        count = gained.get(FLAX, 0) - sum(
            units * goods[good_id]["count"] for good_id, units in (bought or {}).items()
            if good_id in goods and goods[good_id]["itemId"] == FLAX
        )
        return max(0, count)
    # A report without item counts: only the flax task of RA-14 is known.
    if node_id != "sandbox_2_node_14" or credited or not (can_continue or success):
        return 0
    return economy("flax.task_credit") if "quest_stage14_1" in completed_tasks else 0
