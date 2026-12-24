"""rogue_6 沉沦者的黑流树海: relic-pool unlocks and gifts."""
from .rules import BLACKFLOW_RULES, BLACKFLOW_SILVER_SEAL, BLACKFLOW_SILVER_SEAL_UNLOCKED


BLACKFLOW_BANK_CUP = "rogue_6_relic_legacy_60"
BLACKFLOW_BANK_CUP_UNLOCKED = "blackflowBankCupUnlocked"
BLACKFLOW_GROUND_ARMOR = "rogue_6_relic_legacy_14"
BLACKFLOW_GROUND_ARMOR_UNLOCKED = "groundArmorUnlocked"
BLACKFLOW_BAND_RELICS_UNLOCKED = "bandRelicsUnlocked"
BLACKFLOW_BAND_RELICS = {
    "rogue_6_band_8": "rogue_6_relic_legacy_17",
    "rogue_6_band_12": "rogue_6_relic_legacy_20",
    "rogue_6_band_11": "rogue_6_relic_legacy_56",
    "rogue_6_band_9": "rogue_6_relic_legacy_101",
    "rogue_6_band_10": "rogue_6_relic_hand_7",
}


BLACKFLOW_UNLOCKED_RELICS = "unlockedRelics"
# unlockCondDesc of the locked relics whose condition the server records; PRTS shows the ones printed as ？？？.
BLACKFLOW_UNLOCKS = {
    ("ending", "ro6_ending_1"): ("fight_23",),
    ("ending", "ro6_ending_2"): ("legacy_11", "cargo_5", "cargo_6"),
    ("ending", "ro6_ending_3"): ("fight_10",),
    ("clears", 1): ("fight_3", "fight_4", "fight_5", "fight_6"),
    ("clears", 2): ("fight_12",),
    ("clears", 3): ("legacy_93",),
    ("clears", 4): ("fight_16", "fight_17"),
    ("clears", 5): ("legacy_104", "fight_20"),
    ("clears", 6): ("legacy_82", "legacy_90"),
    ("clears", 7): ("legacy_119", "legacy_120", "legacy_121"),
    ("clears", 8): ("legacy_52",),
    ("clears", 9): ("legacy_137", "legacy_138", "legacy_139", "legacy_140"),
    ("clears", 10): ("artifact_1", "artifact_6"),
    ("wins", 20): ("legacy_125",),
    ("wins", 40): ("legacy_126",),
    ("wins", 60): ("legacy_127",),
    # Two wins over one general, in any version of his battle: 汉科, 德莱昂, 埃尔伯特.
    ("boss", "ro6_b_1"): ("fight_9",),
    ("boss", "ro6_b_2"): ("legacy_97",),
    ("boss", "ro6_b_3"): ("legacy_4",),
    ("zone", "zone_1"): ("legacy_110",),
}
BLACKFLOW_SMALL_GIFT = "rogue_6_relic_legacy_50"
BLACKFLOW_SMALL_GIFT_PRICE = 12
BLACKFLOW_SMALL_GIFT_DRAW_COUNT = 3
BLACKFLOW_SMALL_GIFT_UNLOCKED = "smallGiftUnlocked"
BLACKFLOW_SMALL_GIFT_POOL = tuple(
    f"rogue_6_relic_{suffix}"
    for suffix in (
        "legacy_2", "legacy_5", "legacy_8", "legacy_12", "legacy_15", "legacy_18", "legacy_33",
        "legacy_61", "legacy_64", "legacy_68", "legacy_70", "legacy_72", "legacy_76", "legacy_78",
        "legacy_84", "legacy_87", "legacy_92", "legacy_107", "legacy_114", "legacy_128", "legacy_130",
        "fight_16", "fight_17", "fight_27",
    )
)
BLACKFLOW_SMALL_GIFT_ENDING_RELICS = {"rogue_6_relic_fight_16", "rogue_6_relic_fight_17"}


def _blackflow_band_completed_ending(theme, record, band):
    endings = record.get("bandCnt", {}).get(band, {})
    return any(ending in endings and type(endings[ending]) is int and endings[ending] > 0
               for ending, _ in theme["endings"])


def blackflow_ground_armor_eligible(theme, record):
    return _blackflow_band_completed_ending(theme, record, "rogue_6_band_13")


def blackflow_band_relics_eligible(theme, record):
    return [item_id for band, item_id in BLACKFLOW_BAND_RELICS.items()
            if _blackflow_band_completed_ending(theme, record, band)]


def blackflow_unlocked_relics(theme, record, zones):
    """Locked relics whose condition the account's Blackflow history meets; `zones` are the floors passed."""
    normal = record.get("endingCnt", {}).get("NORMAL", {})
    endings = {ending: normal[ending] for ending, _ in theme["endings"] if ending in normal and normal[ending] > 0}
    stages = record.get("stageCnt", {})
    clears, wins = sum(endings.values()), sum(stages.values())
    met = {
        "ending": endings.__contains__,
        "clears": lambda count: clears >= count,
        "wins": lambda count: wins >= count,
        "boss": lambda boss: sum(n for stage, n in stages.items() if f"{stage}_".startswith(f"{boss}_")) >= 2,
        "zone": lambda zone: clears > 0 or zone in zones,
    }
    return sorted(
        f"rogue_6_relic_{suffix}"
        for (kind, value), suffixes in BLACKFLOW_UNLOCKS.items() if met[kind](value)
        for suffix in suffixes
    )


def relic_pool(run_progress):
    """The unlocked drops and route-relic visibility captured at the start of this run."""
    if (rules := run_progress.get(BLACKFLOW_RULES)) is None:
        return frozenset(), False
    bank_cup = run_progress.get(BLACKFLOW_BANK_CUP_UNLOCKED, False)
    ground_armor = rules.get(BLACKFLOW_GROUND_ARMOR_UNLOCKED, False)
    band_relics = rules.get(BLACKFLOW_BAND_RELICS_UNLOCKED, ())
    silver_seal = rules.get(BLACKFLOW_SILVER_SEAL_UNLOCKED, False)
    unlocked = set(rules.get(BLACKFLOW_UNLOCKED_RELICS, ()))
    unlocked.update(
        item_id for item_id, available in (
            (BLACKFLOW_BANK_CUP, bank_cup),
            (BLACKFLOW_GROUND_ARMOR, ground_armor),
            (BLACKFLOW_SILVER_SEAL, silver_seal),
        ) if available
    )
    unlocked.update(item_id for item_id in BLACKFLOW_BAND_RELICS.values() if item_id in band_relics)
    # Only new ordinary runs record their unlocks. An empty record still makes route relics visible.
    return frozenset(unlocked), BLACKFLOW_UNLOCKED_RELICS in rules


def blackflow_small_gift_unlock(theme, record):
    if not _blackflow_band_completed_ending(theme, record, "rogue_6_band_21"):
        return None
    normal = record.get("endingCnt", {}).get("NORMAL", {})
    count = sum(normal[ending] for ending, _ in theme["endings"]
                if ending in normal and type(normal[ending]) is int and normal[ending] > 0)
    return 2 if count >= 4 else 1


def blackflow_small_gift_candidates(theme, inventory, unlock, *, excluded=()):
    if unlock not in (1, 2) or theme["gameConst"]["goldItemId"] != "rogue_6_gold":
        return ()
    unavailable = {row["id"] for _, row in inventory["relic"]}.union(excluded)
    items = theme["items"]
    return tuple(
        item_id for item_id in BLACKFLOW_SMALL_GIFT_POOL
        if item_id not in unavailable and item_id in items and item_id in theme["relics"]
        and items[item_id]["type"] == "RELIC" and items[item_id]["subType"] == "NONE"
        and (
            items[item_id]["unlockCondDesc"] in ("", None)
            or (unlock == 2 and item_id in BLACKFLOW_SMALL_GIFT_ENDING_RELICS)
        )
    )
