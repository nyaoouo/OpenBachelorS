"""gachaRuleType LINKAGE 联动寻访, one-time and looping guarantees."""
import logging
import random

from ..const.json_const import true, false, null
from ..const.filepath import CHARACTER_TABLE, GACHA_TABLE
from ..util.const_json_loader import const_json_loader
from ..util.faketime import faketime
from .base import AdvancedGachaSimpleManager, CharRarityRank
from .pools import (
    LINKAGE_LOOP_RULE, LINKAGE_ONCE_RULE, LINKAGE_ONCE_RULES, get_opening_pool, linkage_problem,
)

# Keeps the built-in description instead of its archived row.
NATIVE_TEXT_POOL_ID = "LINKAGE_65_0_1"


logger = logging.getLogger(__name__)


def _linkage_rows():
    return (row for _, row in const_json_loader[GACHA_TABLE]["gachaPoolClient"] if row["gachaRuleType"] == "LINKAGE")


def linkage_overview_items():
    """Overview rows of the crossover pools not yet over that cannot be pulled."""
    now = int(faketime())
    return [
        {"id": f"linkage-pool:{row['gachaPoolId']}", "state": "off",
         "reason": f"「{row['gachaPoolName']}」不能寻访：{reason}"}
        for row in _linkage_rows() if row["endTime"] >= now and (reason := linkage_problem(row))
    ]


class AdvancedGachaLinkageManager(AdvancedGachaSimpleManager):
    state_rule = LINKAGE_ONCE_RULE
    guarantee_count = 120

    def __init__(self, player_data, request_json, response, pool_id, gacha_type):
        super().__init__(player_data, request_json, response, pool_id, gacha_type)

        self.archived_pool = get_opening_pool(pool_id) if player_data.is_opening else None
        if (
            self.archived_pool is not None
            and self.archived_pool["linkageRuleId"] in LINKAGE_ONCE_RULES
        ):
            self.state_rule = self.archived_pool["linkageRuleId"]
            self.guarantee_count = self.archived_pool["linkageParam"]["guaranteeTarget6Count"]

        # Opening rate-up additions do not participate in the original guarantees.
        up_char_info = self.get_original_up_char_info()

        self.is_valid_pool = True
        if (
            CharRarityRank.TIER_6.name not in up_char_info
            or len(up_char_info[CharRarityRank.TIER_6.name]["char_id_lst"]) != 1
        ):
            self.is_valid_pool = False

        if not self.is_valid_pool:
            logger.warning(f"linkage pool {self.pool_id} misconfigured")

        if self.is_valid_pool:
            self.linkage_char_id = up_char_info[CharRarityRank.TIER_6.name][
                "char_id_lst"
            ][0]

            if CharRarityRank.TIER_5.name in up_char_info:
                self.linkage_tier_5_char_id_lst = up_char_info[
                    CharRarityRank.TIER_5.name
                ]["char_id_lst"].copy()
            else:
                self.linkage_tier_5_char_id_lst = []

    def get_basic_tier_6_pity_key(self):
        return f"advanced_gacha_linkage_basic_tier_6_pity_{self.pool_id}"

    def get_linkage_pity_key(self):
        return f"advanced_gacha_linkage_pity_{self.pool_id}"

    def get_linkage_pity(self):
        linkage_pity_key = self.get_linkage_pity_key()

        return self.player_data.extra_save.save_obj.get(linkage_pity_key, False)

    def set_linkage_pity(self):
        linkage_pity_key = self.get_linkage_pity_key()

        self.player_data.extra_save.save_obj[linkage_pity_key] = True

    def get_linkage_tier_5_pity_key(self):
        return f"advanced_gacha_linkage_tier_5_pity_{self.pool_id}"

    def get_linkage_tier_5_pity(self):
        linkage_tier_5_pity_key = self.get_linkage_tier_5_pity_key()

        return self.player_data.extra_save.save_obj.get(linkage_tier_5_pity_key, False)

    def set_linkage_tier_5_pity(self):
        linkage_tier_5_pity_key = self.get_linkage_tier_5_pity_key()

        self.player_data.extra_save.save_obj[linkage_tier_5_pity_key] = True

    def initial_linkage_state(self):
        state = {"next5": false, "next5Char": "", "must6Char": self.linkage_char_id, "must6Level": 5}
        self.update_once_guarantee(state)
        return state

    def update_once_guarantee(self, state):
        active = not self.get_linkage_pity()
        remaining = max(0, self.guarantee_count - self.get_gacha_num()) if active else 0
        state["must6"] = active
        state["must6Count"] = remaining

    def initialize_linkage_state(self):
        pools = self.player_data["gacha"]["linkage"]
        if self.pool_id not in pools:
            pools[self.pool_id] = {}
        pool = pools[self.pool_id]
        if self.state_rule not in pool:
            pool[self.state_rule] = self.initial_linkage_state()
        return pool[self.state_rule]

    def try_get_linkage_tier_5_char_id(self):
        pools = self.player_data["gacha"]["linkage"]
        if self.pool_id not in pools or self.state_rule not in pools[self.pool_id]:
            return None
        state = pools[self.pool_id][self.state_rule]
        return state["next5Char"] if state["next5"] else None

    def post_gacha_override(self, char_rarity_rank, char_id):
        char_rarity_rank, char_id = super().post_gacha_override(
            char_rarity_rank, char_id
        )

        if not self.is_valid_pool:
            return char_rarity_rank, char_id

        linkage_pity = self.get_linkage_pity()
        gacha_num = self.get_gacha_num()

        if not linkage_pity and gacha_num + 1 >= self.guarantee_count:
            char_rarity_rank = CharRarityRank.TIER_6
            char_id = self.linkage_char_id
            return char_rarity_rank, char_id

        if char_rarity_rank == CharRarityRank.TIER_5:
            linkage_tier_5_char_id = self.try_get_linkage_tier_5_char_id()
            if linkage_tier_5_char_id:
                char_id = linkage_tier_5_char_id
                return char_rarity_rank, char_id

        return char_rarity_rank, char_id

    def post_gacha_operations(self, char_rarity_rank, char_id):
        super().post_gacha_operations(char_rarity_rank, char_id)

        if not self.is_valid_pool:
            return

        state = self.initialize_linkage_state()

        if char_id == self.linkage_char_id:
            self.set_linkage_pity()

        if (
            not self.get_linkage_tier_5_pity()
            and char_id in self.linkage_tier_5_char_id_lst
            and len(self.linkage_tier_5_char_id_lst) > 1
        ):
            self.set_linkage_tier_5_pity()

            for next_char_id in self.linkage_tier_5_char_id_lst:
                if next_char_id != char_id:
                    break
            state["next5"] = true
            state["next5Char"] = next_char_id

        linkage_tier_5_char_id = self.try_get_linkage_tier_5_char_id()
        if char_id == linkage_tier_5_char_id:
            state["next5"] = false
            state["next5Char"] = ""

        self.update_once_guarantee(state)

    def gacha_getPoolDetail(self):
        super().gacha_getPoolDetail()
        title, description = self.describe_linkage()

        self.response["detailInfo"]["gachaObjList"] = [
            {"gachaObject": "TEXT", "type": 0, "imageType": 0, "param": "卡池干员列表"},
            {
                "gachaObject": "RATE_UP_6",
                "type": 0,
                "imageType": 0,
                "param": title,
            },
            {"gachaObject": "TEXT", "type": 2, "imageType": 0, "param": "出现概率上升"},
            {"gachaObject": "UP_CHAR", "type": 0, "imageType": 0, "param": null},
            {
                "gachaObject": "TEXT",
                "type": 1,
                "imageType": 0,
                "param": "全部可能出现的干员",
            },
            {"gachaObject": "AVAIL_CHAR", "type": 0, "imageType": 0, "param": null},
            {
                "gachaObject": "TEXT",
                "type": 0,
                "imageType": 0,
                "param": f"该寻访为【{title}】",
            },
            {
                "gachaObject": "TEXT",
                "type": 5,
                "imageType": 0,
                "param": description,
            },
        ]

    def five_star_guarantee_names(self):
        tier = CharRarityRank.TIER_5.name
        if (
            not self.is_valid_pool or self.opening_up_char_info is None
            or tier not in self.opening_up_char_info
            or len(self.opening_up_char_info[tier]["char_id_lst"]) == len(self.linkage_tier_5_char_id_lst)
        ):
            return None
        characters = const_json_loader[CHARACTER_TABLE]
        return "或".join(characters[char_id]["name"] for char_id in self.linkage_tier_5_char_id_lst)

    def describe_five_star_pair(self, original):
        names = self.five_star_guarantee_names()
        return f"首次获得{names}时，下一名五星必为另一人，仅限一次。" if names else original

    def describe_linkage(self):
        if self.player_data.is_opening and self.archived_pool is None:
            name = next(row["gachaPoolName"] for row in _linkage_rows() if row["gachaPoolId"] == self.pool_id)
            return name, "这期联动寻访暂不支持抽取。"
        if (
            self.archived_pool is not None
            and self.is_valid_pool
            and self.pool_id != NATIVE_TEXT_POOL_ID
        ):
            title = self.archived_pool["gachaPoolName"]
            target = const_json_loader[CHARACTER_TABLE][self.linkage_char_id]["name"]
            lines = [f"前{self.guarantee_count}次寻访必定能够获得干员【{target}】，仅限一次。"]
            if len(self.linkage_tier_5_char_id_lst) > 1:
                lines.append(self.describe_five_star_pair("首次获得其中一名当期概率上升的5星干员后，下一名5星干员必定为另一名，仅限一次。"))
            lines.append("连续50次未获得6星干员后，每次寻访提高2%的6星出率。该计数独立于其他寻访。")
            return title, "\n".join(lines)
        five_star_pair = self.describe_five_star_pair(
            "在<@linkageGa.title>【梦中舞会人偶寻访】</>中首次获得任意一名当期概率上升的5星干员后，下一次获得5星干员时必定是另一名当期概率上升的5星干员，仅限一次。"
        )
        return "梦中舞会人偶寻访", f"在<@linkageGa.title>【梦中舞会人偶寻访】</>中前<@limtedGa.percent>120</>次寻访必定能够获得干员<@linkageGa.charName>【丰川祥子】</>，仅限一次。\n{five_star_pair}\n在<@linkageGa.title>【梦中舞会人偶寻访】</>中，如果连续<@limtedGa.percent>50</>次没有获得6星干员，则下一次获得6星干员的概率将从原本的<@limtedGa.percent>2%</>提升至<@limtedGa.percent>4%</>，如果该次还没有寻访到6星干员，则下一次寻访获得6星的概率由<@limtedGa.percent>4%</>提升到<@limtedGa.percent>6%</>。依此类推，每次提高<@limtedGa.percent>2%</>获得6星干员的概率，直至达到<@limtedGa.percent>100%</>时必定获得6星干员。\n在<@linkageGa.title>【梦中舞会人偶寻访】</>中没有获得6星干员的累计次数不会累计到其他任意寻访，该次数会因为<@linkageGa.title>【梦中舞会人偶寻访】</>的结束而清零。因为累计次数而增加的获得概率，不会应用于接下来其他任意寻访。"


class AdvancedGachaLinkageLoopManager(AdvancedGachaLinkageManager):
    state_rule = LINKAGE_LOOP_RULE
    FEATURED_FIVE_THRESHOLD = 50

    def __init__(self, player_data, request_json, response, pool_id, gacha_type):
        super().__init__(player_data, request_json, response, pool_id, gacha_type)
        pool = get_opening_pool(pool_id)
        self.title = pool["gachaPoolName"]
        param = pool["linkageParam"]
        self.target = param["guaranteeTarget6Char"]
        self.interval = param["loopTarget6Count"]
        self.last_target_key = f"advanced_gacha_linkage_last_target6_draw_{pool_id}"

    def draws_since_target(self):
        last_target = self.player_data.extra_save.save_obj.get(self.last_target_key, 0)
        return self.get_gacha_num() - last_target

    def saved_next_five(self):
        pools = self.player_data["gacha"]["linkage"]
        if self.pool_id in pools and LINKAGE_LOOP_RULE in pools[self.pool_id]:
            return pools[self.pool_id][LINKAGE_LOOP_RULE]["next5Char"]
        return ""

    def needs_featured_five(self):
        return (
            not self.get_linkage_tier_5_pity()
            and self.get_gacha_num() >= self.FEATURED_FIVE_THRESHOLD
        )

    def post_gacha_override(self, char_rarity_rank, char_id):
        if self.draws_since_target() + 1 >= self.interval:
            return CharRarityRank.TIER_6, self.target
        if char_rarity_rank == CharRarityRank.TIER_5:
            next_five = self.saved_next_five()
            if not next_five and self.needs_featured_five():
                next_five = random.choice(self.linkage_tier_5_char_id_lst)
            return char_rarity_rank, next_five or char_id
        return char_rarity_rank, char_id

    def post_gacha_operations(self, char_rarity_rank, char_id):
        # Apply ordinary rarity pity and draw counters without consuming the
        # one-time R6 guarantee inherited for the original linkage pools.
        AdvancedGachaSimpleManager.post_gacha_operations(self, char_rarity_rank, char_id)
        if char_id == self.target:
            self.player_data.extra_save.save_obj[self.last_target_key] = self.get_gacha_num()
        next_five = self.saved_next_five()
        if char_id in self.linkage_tier_5_char_id_lst:
            if not self.get_linkage_tier_5_pity():
                self.set_linkage_tier_5_pity()
                next_five = next((item for item in self.linkage_tier_5_char_id_lst if item != char_id), "")
            elif char_id == next_five:
                next_five = ""
        elif not next_five and self.needs_featured_five():
            next_five = random.choice(self.linkage_tier_5_char_id_lst)

        state = self.initialize_linkage_state()
        for key, value in self.initial_linkage_state(next_five).items():
            state[key] = value

    def initial_linkage_state(self, next_five=""):
        return {
            "must6": true,
            "must6Char": self.target,
            "must6Count": max(0, self.interval - self.draws_since_target()),
            "must6Level": 5,
            "next5": bool(next_five),
            "next5Char": next_five,
        }

    def describe_linkage(self):
        target = const_json_loader[CHARACTER_TABLE][self.target]["name"]
        five_star_targets = self.five_star_guarantee_names() or "当期概率上升的5星干员"
        description = [
            f"每{self.interval}次寻访必定能获得干员【{target}】，每次获得后重新累计次数。",
            f"如果前{self.FEATURED_FIVE_THRESHOLD}次寻访没有获得{five_star_targets}，下一名5星干员必定为其中一名。",
        ]
        if len(self.linkage_tier_5_char_id_lst) > 1:
            description.append(self.describe_five_star_pair("首次获得其中一名当期概率上升的5星干员后，下一名5星干员必定为另一名，仅限一次。"))
        description.append("连续50次未获得6星干员后，每次寻访提高2%的6星出率。该计数独立于其他寻访。")
        return self.title, "\n".join(description)
