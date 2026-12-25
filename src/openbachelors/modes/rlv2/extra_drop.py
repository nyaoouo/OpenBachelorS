"""`battle_extra_drop`: what a won battle drops beside its ordinary reward, by blackboard rows."""
from dataclasses import dataclass
from random import Random

from . import theme_of
from .effects import RelicEffect
from .game import RUN_PROGRESS, opening_roguelike_theme
from .relics import relic_fields


KEY = "battle_extra_drop"
# run progress: {"node", "groups"} of the reward under way whose groups were dropped here
EXTRA_DROPS = "extraDrops"
# blackboard keys which drops() reads; a row with another one says something this does not do
FIELDS = frozenset({"id", "count", "rate", "perfect", "per_zone", "node", "inspiration", "certain_inspiration"})
# item types the run can take from a reward besides the currencies of its theme
CLAIMABLE = frozenset({
    "GOLD", "HP", "HPMAX", "POPULATION", "SHIELD", "SQUAD_CAPACITY", "RECRUIT_TICKET", "UPGRADE_TICKET", "RELIC",
})


@dataclass(frozen=True)
class Victory:
    """A won battle; node is its node type name, inspiration the id of the one used in it."""

    node: str
    perfect: bool
    first_on_floor: bool
    inspiration: str | None


def held_rows(theme, inventory):
    return relic_fields(theme, inventory, KEY)


def _met(fields, victory):
    if "node" in fields and fields["node"]["valueStr"] != "BAT":
        if victory.node not in fields["node"]["valueStr"].split(","):
            return False
    if "perfect" in fields and not victory.perfect:
        return False
    if "per_zone" in fields and not victory.first_on_floor:
        return False
    if "inspiration" in fields and victory.inspiration is None:
        return False
    return "certain_inspiration" not in fields or victory.inspiration == fields["certain_inspiration"]["valueStr"]


def drops(rows, victory, pools, seed):
    """(item id, count) which the rows give for this battle; each row draws from its own place."""
    for number, fields in enumerate(rows):
        rng = Random(f"{seed}:extra-drop:{number}")
        if not _met(fields, victory) or "rate" in fields and rng.random() >= fields["rate"]["value"]:
            continue
        item_id = fields["id"]["valueStr"]
        yield pools[item_id](rng) if item_id in pools else item_id, int(fields["count"]["value"])


def reward_groups(paid, first_index):
    """One reward group of the client for each drop."""
    return [
        {"index": index, "items": [{"sub": 0, "id": item_id, "count": count}], "done": False}
        for index, (item_id, count) in enumerate(paid, first_index)
    ]


def read_victory(stage, facts, floor, *, perfect, inspiration):
    """The record of the won battle, whose battle_finish fact is among facts."""
    node = "BATTLE_BOSS" if stage["isBoss"] else "BATTLE_ELITE" if stage["isElite"] else "BATTLE_NORMAL"
    on_floor = sum(fact["kind"] == "battle_finish" and fact["floor"] == floor for fact in facts)
    return Victory(node, perfect, on_floor == 1, inspiration)


def _place(current, node):
    return f"{current['player']['cursor']['zone']}:{node['index']}"


def add_groups(progress, current, node, reward, paid):
    """Put the drops on a reward and remember which of its groups they are."""
    groups = reward_groups(paid, len(reward["rewards"]))
    reward["rewards"].extend(groups)
    if groups:
        progress[EXTRA_DROPS] = {"node": _place(current, node), "groups": [group["index"] for group in groups]}
    else:
        progress.pop(EXTRA_DROPS, None)


def dropped_here(progress, current, node, index):
    """Whether the reward group of this index under way came from here."""
    held = progress.get(EXTRA_DROPS)
    return held is not None and held["node"] == _place(current, node) and index in held["groups"]


def add_drops(route, current, reward, stage_id, *, perfect):
    """Draw what a won battle of the run drops and put it on its reward."""
    from .items import _battle_seed

    progress = route.player_data.extra_save.save_obj.setdefault(RUN_PROGRESS, {})
    inspiration = route.active_inspiration()
    victory = read_victory(
        opening_roguelike_theme(route.theme_id)["stages"][stage_id], progress.get("facts", ()),
        route.logical_floor(current["player"]["cursor"]["zone"]), perfect=perfect,
        inspiration=None if inspiration is None else inspiration["id"],
    )
    paid = list(drops(
        route.extra_drop_rows(current), victory, theme_of(route.theme_id).drop_pools,
        _battle_seed(route.player_data, current, stage_id),
    ))
    add_groups(progress, current, route.get_current_node(), reward, paid)


def _droppable(theme, fields, troop):
    theme_id = theme["gameConst"]["goldItemId"].removesuffix("_gold")
    own = theme_of(theme_id)
    if not fields.keys() <= FIELDS:
        return False
    item_id = fields["id"]["valueStr"]
    return item_id in own.drop_pools or item_id in theme["items"] and (
        theme["items"][item_id]["type"] in CLAIMABLE | getattr(own.manager, "theme_reward_types", frozenset())
    )


EFFECTS = (RelicEffect(id=KEY, droppable=_droppable),)
