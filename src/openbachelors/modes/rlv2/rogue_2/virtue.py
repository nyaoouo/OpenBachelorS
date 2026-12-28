"""rogue_2 水月与深蓝之树: 启示 (squadBuffData), held in buff.squadBuff as a list of ids."""
from ....push_message import message, push
from ....util.run_random import Random, sample
from ...run_economy import economy
from ..game import RUN_PROGRESS, record_roguelike_fact, roguelike_theme
from ..items import available_run_relics
from ..relic_draw import draw_relics
from .mutation import note_buff


VIRTUES = tuple(f"rogue_2_virtue_{number}" for number in range(1, 8))
# The "+" forms, which 倾听呼唤 gives in their place.
BETTER_VIRTUES = tuple(f"rogue_2_virtue_{number}" for number in range(8, 15))
# Run progress of 倾听呼唤: every 启示 the run has gained, used up or not.
GAINED = "mizukiVirtues"
# The effect of a relic which gives 启示 when it is gained.
GIVES_VIRTUE = "immediate_virtue"
# The effects of a 启示 which act in battle.
BATTLE_EFFECTS = ("global_buff_normal", "char_ability_new", "char_attribute_add")


def virtue_ids(current):
    """The 启示 of a run; an earlier build saved each as {"buffId": id}."""
    return [held if isinstance(held, str) else held["buffId"] for _, held in current["buff"]["squadBuff"]]


def repair_run(manager):
    """Login: squadBuff is a list of ids, and no ticket of a relic is open alone on a floor just entered.

    The client is stuck there; such a ticket waits for the next page which can show it.
    """
    current = manager.player_data["rlv2"]["current"]
    player, tickets = current["player"], current["inventory"]["recruit"]
    events = player["pending"].copy()
    if (
        events and all(event["type"] == "RECRUIT" for event in events)
        and player["cursor"]["position"] is None and len(current["map"]["zones"])
    ):
        opened = [event["content"]["recruit"]["ticket"] for event in events]
        if all(tickets[slot]["from"] == "relic" for slot in opened):
            for slot in opened:
                tickets[slot]["state"], tickets[slot]["list"] = 0, []
            player["pending"], player["state"] = [], "WAIT_MOVE"
    if any(not isinstance(held, str) for _, held in current["buff"]["squadBuff"]):
        current["buff"]["squadBuff"] = virtue_ids(current)


def draw_virtue(current, theme, progress):
    """One 启示 the run does not hold; the table names the one given when it holds all.

    PRTS: in 倾听呼唤 a used one counts too.
    """
    kinds, owned = (BETTER_VIRTUES, progress[GAINED]) if GAINED in progress else (VIRTUES, virtue_ids(current))
    choices = [key for key in kinds if key not in owned]
    return sample(choices, 1) if choices else [theme["gameConst"]["overflowUsageSquadBuff"]]


def _amounts(theme, virtue_id, key):
    return [
        int(row["value"])
        for _, buff in theme["squadBuffData"][virtue_id]["buffs"] if buff["key"] == key
        for _, row in buff["blackboard"] if row["key"] == "count"
    ]


def draw_virtue_relics(theme, current, virtue_id, seed):
    """The relics a 启示 hands over when it is gained."""
    count = sum(_amounts(theme, virtue_id, "immediate_reward"))
    if not count:
        return []
    pool = available_run_relics(
        theme, current["inventory"], troop=current["troop"], grade=current["game"]["modeGrade"],
    )
    rng = Random(f"{seed}:virtue-relic:{current['player']['cursor']['zone']}")
    return [item_id for item_id, _ in draw_relics(rng, pool, count, economy("free.relic_rarity"))]


def start_virtues(route, current, fixed, more):
    """The 启示 a run of 倾听呼唤 starts with: the fixed ones and so many random ones."""
    progress = route.player_data.extra_save.save_obj[RUN_PROGRESS]
    others = [key for key in BETTER_VIRTUES if key not in fixed]
    held = [*fixed, *Random(f"{progress['map_seed']}:start-virtue").sample(others, more)]
    current["buff"]["squadBuff"] = held
    progress[GAINED] = held.copy()


def pay_start_virtues(route, current):
    """Hand over the relics of the 启示 of the start; they count as relics of the start."""
    theme = roguelike_theme(route.theme_id)
    seed = route.player_data.extra_save.save_obj[RUN_PROGRESS]["map_seed"]
    for virtue_id in virtue_ids(current):
        for item_id in draw_virtue_relics(theme, current, virtue_id, seed):
            route.add_run_relic(item_id)


def virtue_tickets(current):
    """The tickets which those relics granted, for the page of the first tickets."""
    return [slot for slot, ticket in current["inventory"]["recruit"] if ticket["from"] == "relic"]


def gain_virtue(route, current, virtue_id):
    """Take a 启示, and the relics it hands over at once."""
    theme = roguelike_theme(route.theme_id)
    owned = virtue_ids(current)
    if virtue_id not in owned:
        current["buff"]["squadBuff"] = [*owned, virtue_id]
    note_buff(route, virtue_id)
    progress = route.player_data.extra_save.save_obj[RUN_PROGRESS]
    if GAINED in progress:
        progress[GAINED].append(virtue_id)
    picked = draw_virtue_relics(theme, current, virtue_id, progress["map_seed"])
    if not picked:
        return
    for item_id in picked:
        route.add_run_relic(item_id)
        record_roguelike_fact(route.player_data, "item_gain", itemId=item_id, count=1, source="dice")
    push(route.response, message("rlv2GotRandRelic", {"idList": picked}))


class VirtueRoute:
    def add_run_relic(self, item_id):
        """大教堂拼图 and “绝唱” give 启示 when they are gained."""
        slot = super().add_run_relic(item_id)
        relics = roguelike_theme(self.theme_id)["relics"]
        if self.procedural_seed() is None or item_id not in relics:
            return slot
        current = self.player_data["rlv2"]["current"]
        progress = self.player_data.extra_save.save_obj[RUN_PROGRESS]
        for _, buff in relics[item_id]["buffs"]:
            count = next((int(row["value"]) for _, row in buff["blackboard"] if row["key"] == "count"), 0)
            for _ in range(count if buff["key"] == GIVES_VIRTUE else 0):
                for virtue_id in draw_virtue(current, roguelike_theme(self.theme_id), progress):
                    gain_virtue(self, current, virtue_id)
        return slot


def virtue_battle_buffs(current, theme):
    return [
        buff.copy()
        for virtue_id in virtue_ids(current)
        for _, buff in theme["squadBuffData"][virtue_id]["buffs"] if buff["key"] in BATTLE_EFFECTS
    ]


def virtue_battle_terms(current, theme):
    """What a 启示 adds to the pay of the next won battle, after which it is gone."""
    owned = virtue_ids(current)
    once = {
        virtue_id: sum(amounts)
        for virtue_id in owned if (amounts := _amounts(theme, virtue_id, "battle_extra_exp"))
    }
    if not once:
        return {}
    current["buff"]["squadBuff"] = [virtue_id for virtue_id in owned if virtue_id not in once]
    gain = sum(once.values())
    return {"prepare_earn": lambda *_: lambda experience, gold: (experience + gain, gold)}
