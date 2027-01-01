"""rogue_3 探索者的银凇止境: its relics with play of their own, and the effects only its relics have."""
from random import Random

from ..effects import Relic, RelicEffect
from ..game import roguelike_theme
from ..nodes import normal_run
from ..relic_gifts import small_relic
from ..relics import relic_fields
from .rules import ABYSS_FLOWER, VISION_UNCAPPED, max_vision, totem_definitions
from .totem_buff import supported_pool


CHANGE_GAIN, MOVE_GAIN = "extra_gain_on_cost", "move_reward"
COLLAPSE_EXPERIENCE, MORE_TOTEMS = "chaos_player_exp_up", "add_totem_drop"
CHOICE_PARAM, WISH_OPTION = "set_choice_dynamic_param", "ro3_extra_relic"
GIFT_POOLS = {"pool_small_gift": small_relic}
TOTEM_POOL, NOTHING = "pool_all_totem", "EMPTY"


def _held(run, current, key):
    return list(relic_fields(roguelike_theme(run.theme_id), current["inventory"], key))


def _totem(run, rng):
    return rng.choice(supported_pool(roguelike_theme(run.theme_id), totem_definitions(), normal_run(run)))


def _place(run, current, purpose, node=None):
    zone, node = current["player"]["cursor"]["zone"], run.get_current_node() if node is None else node
    return f"{run.procedural_seed()}:{purpose}:{zone}:{node['index']}"


def pay_change(run, current, item_id):
    """The resource changed once, by whatever amount: PRTS counts each growth of 坍缩值, not its points."""
    run.pay_relic_items(current, [
        (fields["id2"]["valueStr"], int(fields["gain"]["value"])) for fields in _held(run, current, CHANGE_GAIN)
        if fields["id1"]["valueStr"] == item_id
    ])


def pay_move(run, current, *, vertical):
    """After a move and its toll: one drawn gift of each row for this direction."""
    kind = "VERTICAL" if vertical else "HORIZONTAL"
    paid = []
    for number, fields in enumerate(_held(run, current, MOVE_GAIN)):
        if fields["move_type"]["valueStr"] != kind:
            continue
        if "condition_id" in fields:
            held = run.node_reward_condition_values(current["module"])[fields["condition_id"]["valueStr"]]
            if held > fields["condition_count"]["value"]:
                continue
        rng = Random(f"{_place(run, current, 'move-gift')}:{number}")
        names, weights, counts = (fields[key]["valueStr"].split(",") for key in ("rewards", "weights", "counts"))
        [(name, count)] = rng.choices(list(zip(names, counts)), [int(weight) for weight in weights])
        if name != NOTHING:
            paid.append((_totem(run, rng) if name == TOTEM_POOL else name, int(count)))
    run.pay_relic_items(current, paid)


def extra_totems(run, current, node=None):
    """The 密文板 a won battle drops besides its own, one list for each row which hits."""
    for number, fields in enumerate(_held(run, current, MORE_TOTEMS)):
        rng = Random(f"{_place(run, current, 'extra-totem', node)}:{number}")
        if rng.random() < fields["rate"]["value"]:
            yield [_totem(run, rng)]


def collapse_experience(run, current):
    """More experience for each 坍缩等级, as keywords of battle_rewards."""
    level = current["module"]["chaos"]["level"] if "chaos" in current["module"] else 0
    up = sum(
        level // int(fields["count"]["value"]) * fields["up"]["value"]
        for fields in _held(run, current, COLLAPSE_EXPERIENCE)
    )
    if not up:
        return {}
    # The table holds its ratios as single precision floats.
    return {"prepare_earn": lambda *_: lambda experience, gold: (int(experience * (1 + up) + 1e-4), gold)}


def _points_above(theme, current, fields):
    vision = current["module"]["vision"]["value"] if "vision" in current["module"] else 0
    return max(0, vision - max_vision())


EFFECTS = (
    RelicEffect(id=CHANGE_GAIN),
    RelicEffect(id=MOVE_GAIN),
    RelicEffect(id=COLLAPSE_EXPERIENCE),
    RelicEffect(id=MORE_TOTEMS),
    # wish.relic_gates: the fourth option of 得偿所愿
    RelicEffect(id=CHOICE_PARAM, droppable=lambda theme, fields, troop: fields["key"]["valueStr"] == WISH_OPTION),
    RelicEffect(id=VISION_UNCAPPED),
    RelicEffect(id="layer_vision", owned_layer=_points_above),
)

RELICS = (
    *(
        Relic(id=item_id, own_route=True)
        for item_id in (ABYSS_FLOWER, "rogue_3_relic_curse_2", "rogue_3_relic_curse_3")
    ),
    # 流浪术师的怀乡: MazeRoute.pay_arrival
    Relic(id="rogue_3_relic_res_7", on_route=True),
)
