from dataclasses import dataclass
from functools import cache
from pathlib import Path

from ..const.filepath import ACTIVITY_TABLE, CHARACTER_TABLE, ITEM_TABLE, RES_EXCEL_DIRPATH
from ..side_story.records import RECORDS
from ..util.const_json_loader import const_json_loader


DONOR_ADDRESS = "ui/gacha/double_80_0_2"
GUARANTEE_COUNT = 10
# Keep the familiar high-rarity rates and allocate two points from 4★ to the lower tiers.
RATE_POINTS = (1, 1, 40, 48, 8, 2)
COLLABORATION_TEAMS = {"rainbow", "laios", "mujica", "sees"}
COLLABORATION_SERIES = ("MH",)
PROGRESSION_COLLABORATIONS = {"char_4019_ncdeer", "char_4067_lolxh"}
SPECIAL_OPERATOR_TABLE = RES_EXCEL_DIRPATH + "special_operator_table.json"
NON_GACHA_OPERATORS = "data/non_gacha_channel_operators.json"
SHOP_APPROACHES = ("凭证交易所", "信用交易所")


def special_operator_ids():
    """The character ids of the special operators, which no local pool offers."""
    if SPECIAL_OPERATOR_TABLE not in const_json_loader:
        return frozenset()
    return frozenset(key for key, _ in const_json_loader[SPECIAL_OPERATOR_TABLE]["operatorBasicData"])


def pool_excluded_ids():
    return special_operator_ids().union(const_json_loader.local_operator)


def _operator_rewards(rows, vouchers):
    """Typed operator rewards can be nested in milestones, treasure nodes or investment records."""
    if isinstance(rows, dict):
        if rows.get("type") == "CHAR":
            yield rows["id"]
        elif rows.get("type") == "ACTIVITY_POTENTIAL":
            yield vouchers[rows["id"]]["charId"]
        else:
            for value in rows.values():
                yield from _operator_rewards(value, vouchers)
    elif isinstance(rows, list):
        for value in rows:
            yield from _operator_rewards(value, vouchers)


@cache
def _reopened_event_operators():
    """Operators issued by the rewards and exchange shops of all offered events."""
    events = set()
    operators = set()
    characters = const_json_loader[CHARACTER_TABLE]
    for record in RECORDS:
        if record.reopen is None:
            continue
        events.add(record.id)
        if record.collection:
            events.update(record.collection["editions"].copy())
        if record.shop:
            operators.update(
                row["id"] for _, group in record.shop["groups"] for _, row in group if row["id"] in characters
            )
    table = const_json_loader[ACTIVITY_TABLE]
    vouchers = const_json_loader[ITEM_TABLE]["activityPotentialCharacters"]
    for _, mission in table["missionData"]:
        if mission["missionGroup"] in events and mission["rewards"]:
            operators.update(_operator_rewards(mission["rewards"].json_obj, vouchers))
    for section in (table["dynActs"], table["actFunData"], *(rows for _, rows in table["activity"])):
        for key, row in section:
            if key.removesuffix("Data").lower() in events:
                operators.update(_operator_rewards(row.json_obj, vouchers))
    return frozenset(operators)


def non_gacha_operator_ids():
    """The character ids with a non-gacha channel, which no local pool offers."""
    return _reopened_event_operators().union(key for key, _ in const_json_loader[NON_GACHA_OPERATORS])


def is_collaboration_operator(row):
    return row["teamId"] in COLLABORATION_TEAMS or (row["displayNumber"] or "").startswith(COLLABORATION_SERIES)


@dataclass(frozen=True)
class ProfessionPool:
    id: str
    title: str
    profession: str | None
    label: str
    index: int
    artwork: Path

    @property
    def banner_address(self):
        return f"ui/gacha/{self.id.lower()}"

    @property
    def banner_name(self):
        return f"{self.banner_address}.ab"

    @property
    def artwork_layers(self):
        if self.profession is None:
            return {"BK": self.artwork}
        return {
            "BK": self.artwork,
            "char1": self.artwork.with_name("portrait-1.astc"),
            "char2": self.artwork.with_name("portrait-2.astc"),
        }

    @property
    def artwork_geometry(self):
        return self.artwork.with_name("layers.json")

    @property
    def title_artwork(self):
        return self.artwork.with_name("title.astc")

    def schedule_row(self):
        return {
            "gachaPoolId": self.id, "gachaPoolName": self.title, "gachaRuleType": "NORMAL",
            "openTime": 0, "endTime": 0, "limitParam": None,
        }

    def roster(self, *, allowed_collaborations=()):
        tiers = [[] for _ in RATE_POINTS]
        excluded = pool_excluded_ids() | non_gacha_operator_ids()
        if self.profession is None:
            excluded |= PROGRESSION_COLLABORATIONS
        for char_id, row in const_json_loader[CHARACTER_TABLE]:
            if (
                char_id.startswith("char_") and not row["isNotObtainable"]
                and row["profession"] not in ("TOKEN", "TRAP")
                and (self.profession is None or row["profession"] == self.profession)
                and char_id not in excluded
                and (self.profession is not None or row["itemObtainApproach"] not in SHOP_APPROACHES)
                and (char_id in allowed_collaborations or not is_collaboration_operator(row))
            ):
                rank = int(row["rarity"].removeprefix("TIER_")) - 1
                tiers[rank].append(char_id)
        return tiers


def rate_points(tiers):
    points = [points if candidates else 0 for points, candidates in zip(RATE_POINTS, tiers)]
    # Some professions have no 1★ or 2★ operators. Their former share goes to 4★.
    points[3] += 100 - sum(points)
    return points


def pity_key(pool_id):
    return f"advanced_gacha_basic_tier_6_pity_{pool_id}"


BEDROCK = ProfessionPool("BEDROK_80_0_1", "坚如磐石", "TANK", "重装", 9999, Path("data/gacha_bedrock/banner.astc"))
_OTHER_POOLS = (
    ("VANGRD_POOL_A", "破阵先声", "PIONEER", "先锋", "vanguard"),
    ("GUARDS_POOL_A", "锋芒所向", "WARRIOR", "近卫", "guard"),
    ("SNIPER_POOL_A", "远矢破云", "SNIPER", "狙击", "sniper"),
    ("CASTER_POOL_A", "秘火回响", "CASTER", "术师", "caster"),
    ("MEDICS_POOL_A", "长夜灯火", "MEDIC", "医疗", "medic"),
    ("SUPPRT_POOL_A", "星轨协鸣", "SUPPORT", "辅助", "supporter"),
    ("SPECLT_POOL_A", "奇策开路", "SPECIAL", "特种", "specialist"),
)
POOLS = {BEDROCK.id: BEDROCK}
for index, (pool_id, title, profession, label, slug) in enumerate(_OTHER_POOLS):
    POOLS[pool_id] = ProfessionPool(
        pool_id, title, profession, label, 9998 - index, Path(f"data/gacha_professions/{slug}/banner.astc"),
    )

PROGRESSION = ProfessionPool(
    "PROGRS_POOL_A", "循迹寻访", None, "进度", 9991, Path("data/gacha_progression/banner.astc"),
)
LOCAL_POOLS = {**POOLS, PROGRESSION.id: PROGRESSION}
