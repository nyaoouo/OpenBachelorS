"""gachaRuleType GACHAWITHSPECIFIED6 特选干员定向寻访: standard headhunting with the pool's own 6-stars."""
from ..const.json_const import null
from ..util.const_json_loader import ConstJson
from .normal import AdvancedGachaNormalManager
from .pools import get_opening_pool


def _row(kind, param=null, style=0):
    return {"gachaObject": kind, "type": style, "imageType": 0, "param": param}


class AdvancedGachaSpecified6Manager(AdvancedGachaNormalManager):
    def get_avail_char_info(self):
        available = super().get_avail_char_info().copy()
        available["TIER_6"]["char_id_lst"] = get_opening_pool(self.pool_id)["dynMeta"]["charIdList"].copy()
        return ConstJson(available)

    def get_up_char_info(self):
        return ConstJson({})

    def gacha_getPoolDetail(self):
        super().gacha_getPoolDetail()
        rows = self.response["detailInfo"]["gachaObjList"]
        head, rules = rows[:2], rows[-1]
        self.response["detailInfo"]["gachaObjList"] = [
            *head,
            _row("TEXT", "本寻访只会出现以下6星干员", 2),
            _row("GACHA_WITH_SPECIFIED_6"),
            _row("TEXT", "全部可能出现的干员", 1),
            _row("AVAIL_CHAR"),
            _row("TEXT", "该寻访为【标准寻访】"),
            rules,
        ]
