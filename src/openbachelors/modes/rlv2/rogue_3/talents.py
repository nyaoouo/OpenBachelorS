"""rogue_3 探索者的银凇止境: 生长树 talents and 难度 gifts which act during a run."""
from random import Random

from ....const.filepath import RLV2_DATA
from ....util.const_json_loader import const_json_loader
from ...run_economy import economy
from ..expedition import merged_return_report
from ..game import RUN_PROGRESS, roguelike_pending, roguelike_theme
from ..meta import roguelike_talent_ids
from ..nodes import normal_run
from .explore import exploring
from .rules import add_vision, totem_definitions
from .totem_buff import supported_pool
from .vision import note_vision


# The init_buff_lst row a talent stands for: its key, and its uniq_id where several rows share the key.
_INIT_ROWS = {
    "rogue_3_outbuff_16": ("battle_extra_drop", "outbuff_battle_perfect_recover,1"),
    "rogue_3_outbuff_19": ("add_shop_refresh_cnt", None),
    "rogue_3_outbuff_21": ("zone_into_reward", None),
    "rogue_3_outbuff_23": ("battle_extra_drop", "outbuff_battle_perfect_recover,2"),
    "rogue_3_outbuff_40": ("battle_extra_drop", "outbuff_battle_perfect_recover,3"),
}
# A 难度 gift stands for the conditional_init_buff_lst rows of its grade.
_GIFT_GRADES = {"rogue_3_difficulty_2": "6", "rogue_3_difficulty_3": "9"}
# 感性意愿 has its text only.
_TOTEM_CHOICE = "rogue_3_outbuff_20"
_REFRESHES = "samiShopRefresh"


def _talents(run, current):
    return roguelike_talent_ids(run.player_data, run.theme_id, current["game"])


def _rows(run, current, key):
    """The fields of each row of this key which a talent in force stands for."""
    data = const_json_loader[RLV2_DATA]
    for talent in sorted(_talents(run, current)):
        uniq_id = None
        if talent in _GIFT_GRADES:
            rows = data["conditional_init_buff_lst"][run.theme_id][_GIFT_GRADES[talent]]
        elif talent in _INIT_ROWS and _INIT_ROWS[talent][0] == key:
            uniq_id = _INIT_ROWS[talent][1]
            rows = data["init_buff_lst"][run.theme_id]
        else:
            continue
        for _, buff in rows:
            fields = {field["key"]: field for _, field in buff["blackboard"]}
            if buff["key"] == key and (uniq_id is None or fields["uniq_id"]["valueStr"] == uniq_id):
                yield fields


def _count(run, current, key, name="count"):
    return sum(int(fields[name]["value"]) for fields in _rows(run, current, key))


def enter_floor(run, current, zone_id):
    for fields in _rows(run, current, "zone_into_reward"):
        if fields["zone"]["valueStr"] == zone_id and fields["id"]["valueStr"] == "rogue_3_vision":
            add_vision(current, int(fields["count"]["value"]))
            note_vision(run, current)


def enter_node(run, current, node_type):
    for fields in _rows(run, current, "node_into_reward"):
        if fields["node"]["valueStr"] == node_type:
            run.pay_relic_items(current, [(fields["id"]["valueStr"], int(fields["count"]["value"]))])


def after_perfect_battle(run, current, earn, life):
    """Pay the heals and shields of a perfect battle; `life` is what it was before any pay of the battle."""
    prop = current["player"]["property"]
    life_before, shield = prop["hp"]["current"], prop["shield"]
    paid = []
    # Heals of this kind do not add up: the row which allows the most life is the one that pays.
    heals = list(_rows(run, current, "battle_extra_drop"))
    if heals:
        widest = min(heals, key=lambda fields: fields["hp"]["value"])
        # The row holds the life limit as -(limit + 1).
        if life < -widest["hp"]["value"]:
            paid.append(widest)
    paid += [fields for fields in _rows(run, current, "battle_extra_reward") if life > fields["hp"]["value"]]
    if not paid:
        return
    run.pay_relic_items(current, [(fields["id"]["valueStr"], int(fields["count"]["value"])) for fields in paid])
    earn["hp"] += prop["hp"]["current"] - life_before
    earn["shield"] += prop["shield"] - shield


def pay_expedition_gold(run, current, facts_before):
    """Add 源石锭 for each operator who came back from 先行一步 since `facts_before`."""
    progress = run.player_data.extra_save.save_obj[RUN_PROGRESS]
    returns = [fact for fact in progress.get("facts", ())[facts_before:] if fact["kind"] == "expedition_return"]
    for fact in returns:
        for fields in _rows(run, current, "expedition_extra_random_reward"):
            rng = Random(f"{progress['map_seed']}:expedition-gold:{fact['floor']}:{fact['charInstId']}")
            item_id = fields["id"]["valueStr"]
            count = rng.randint(int(fields["min"]["value"]), int(fields["max"]["value"]))
            run.pay_relic_items(current, [(item_id, count)])
            troop = current["troop"]
            troop["expeditionReturn"] = merged_return_report(
                troop["expeditionReturn"], [], [{"id": item_id, "count": count, "instId": fact["charInstId"]}],
            )


def extra_shop_slots(run, current):
    return _count(run, current, "inc_outerbuff_shop_slot_unlock")


def shop_refresh_site(run, current):
    """The open 诡意行商 when 表达规则 lets it refresh, in the form of Rlv2BasicManager.refresh_site."""
    cursor = current["player"]["cursor"]
    if cursor["position"] is None or current["player"]["state"] != "PENDING":
        return None
    limit = (
        economy("explore.shop_refreshes") if exploring(current) else _count(run, current, "add_shop_refresh_cnt")
    )
    if (
        not limit or roguelike_pending(current, "SHOP") is None
        or run.node_type_name(run.get_current_node()) != "SHOP"
    ):
        return None
    return {
        "key": f"{cursor['zone']}:{run.get_current_node()['index']}", "state_key": _REFRESHES,
        "rule": {"base": 0, "step": 0, "limit": limit, "surcharge": 0, "discount": 0},
        "regenerate": run.get_good_lst, "bought": run.shop_bought_items(current),
        "funds": lambda: 0, "pay": lambda cost: None,
    }


def widen_totem_choice(run, current, dropped, rng):
    """One more 密文板 to choose from when a battle drops some."""
    if not dropped or _TOTEM_CHOICE not in _talents(run, current):
        return dropped
    pool = supported_pool(roguelike_theme(run.theme_id), totem_definitions(), normal_run(run))
    rest = [item_id for item_id in pool if item_id not in dropped]
    return dropped + rng.sample(rest, min(1, len(rest)))
