"""The run of a rogue_5 game."""
from ..game import RUN_PROGRESS, roguelike_pending
from ..items import apply_run_resource
from ..shop import shop_content
from ..node_scenes import NodeSceneRoute
from ..event_battle import WaitingBattleRoute
from ..merchant_battle import MerchantBattleRoute
from .coin_gain import CoinRoute
from .coin_moments import CoinMoments
from .duel import DuelMixin
from .masters import MasterRoute
from .relics import bank_share, battle_life_cost
from .rules import SKY_SHOP, SMOKE, RulesRoute
from .sky import SkyRoute, in_sky
from .sky_battle import SkyBattleRoute
from .sky_effects import SkyEffectRoute
from .sky_shop import SkyShopRoute
from .sky_swap import SkySwapRoute
from .band_24 import AgentRoute
from .refresh import (
    YAN_REFRESH,
    YAN_REFRESH_RULE,
    YAN_REFRESH_TALENT,
    spend_kit,
    kit_count,
    refresh_enabled,
    refresh_surcharge,
)
from .talents import BANK_SHARE, TalentRoute
from .throws import ThrowRoute
from .trial import TrialRoute
from .wrath import WrathRoute
from ..run import Rlv2BasicManager
from ....special_operator.in_run import run_masters


class Rlv2Theme5BasicManager(
    # DuelMixin and TrialRoute stand before SkyBattleRoute, which takes every other lost battle for one of its own.
    MerchantBattleRoute, DuelMixin, TrialRoute, SkyEffectRoute, SkyBattleRoute, SkyShopRoute, SkySwapRoute, SkyRoute,
    MasterRoute, WaitingBattleRoute, AgentRoute, TalentRoute, CoinMoments, CoinRoute, ThrowRoute, WrathRoute,
    RulesRoute, NodeSceneRoute, Rlv2BasicManager,
):
    def rlv2_createGame(self):
        super().rlv2_createGame()
        if not self.player_data.is_opening:
            self.player_data["rlv2"]["current"]["player"]["property"]["gold"] = 500
        if self.player_data.is_opening and self.procedural_seed() is not None:
            unlocked = self.player_data["rlv2"]["outer"][self.theme_id]["buff"]["unlocked"]
            owned = YAN_REFRESH_TALENT in unlocked and bool(unlocked[YAN_REFRESH_TALENT])
            if refresh_enabled(self.player_data["rlv2"]["current"]["game"], owned):
                self.player_data.extra_save.save_obj[RUN_PROGRESS][YAN_REFRESH] = {"version": 1, "nodes": {}}

    def give_up_relics(self, current, slots):
        for slot in slots:
            del current["inventory"]["relic"][slot]

    def pay_relic_battle(self, current, earn, *, perfect, squad=True):
        super().pay_relic_battle(current, earn, perfect=perfect, squad=squad)
        prop = current["player"]["property"]
        cost = battle_life_cost(current, self.player_data, self.request_json)
        if (paid := min(cost, prop["hp"]["current"] - 1)) > 0:
            apply_run_resource(prop, "HP", -paid)
            self.count_life_loss(current)
            self.record_item("item_spend", "rogue_5_hp", paid, "relic")
            earn["hp"] -= paid

    def rlv2_finishBattleReward(self):
        super().rlv2_finishBattleReward()
        current = self.player_data["rlv2"]["current"]
        settled = roguelike_pending(current, "GAME_SETTLE")
        if settled is not None and settled["content"]["result"]["brief"]["success"] and (share := bank_share(current)):
            self.player_data.extra_save.save_obj[RUN_PROGRESS][BANK_SHARE] = share

    def regenerate_shelf(self):
        """A fresh shelf that keeps the candle smoke when it is still unsold, since it is offered only once a run."""
        goods = self.get_good_lst()
        shelf = shop_content(roguelike_pending(self.player_data["rlv2"]["current"], "SHOP"))["goods"].copy()
        smoke = next(
            (good for good in shelf if good["itemId"] == SMOKE and good["count"] and not good.get("_sold")), None,
        )
        if smoke is not None and all(good["itemId"] != SMOKE for good in goods):
            goods.append({**smoke, "index": str(len(goods))})
        return goods

    def refresh_site(self, current):
        if in_sky(current):
            return super().refresh_site(current)
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        cursor = current["player"]["cursor"]
        event = roguelike_pending(current, "SHOP")
        if (
            YAN_REFRESH not in progress or cursor["position"] is None or current["player"]["state"] != "PENDING"
            or event is None or shop_content(event)["id"] == SKY_SHOP
            or self.node_type_name(self.get_current_node()) != "SHOP"
        ):
            return None
        consumable = current["inventory"]["consumable"]
        return {
            "key": f"{cursor['zone']}:{self.get_current_node()['index']}", "state_key": YAN_REFRESH,
            "rule": self.shop_refresh_rule(current, {
                **YAN_REFRESH_RULE, "surcharge": refresh_surcharge(current["game"]["modeGrade"]), "discount": 0,
            }),
            "regenerate": self.regenerate_shelf, "bought": self.shop_bought_items(current),
            "funds": lambda: kit_count(consumable), "pay": lambda cost: spend_kit(consumable, cost),
        }

    def get_raidian_buff_lst(self, stage_floor):
        raidian_buff_lst = []

        if stage_floor > 1:
            stage_floor -= 1

            raidian_buff_lst += [
                {
                    "key": "char_attribute_add",
                    "blackboard": [
                        {"key": "max_deploy_count", "value": 2},
                        {
                            "key": "selector.char",
                            "valueStr": "token_10051_radian_tower1|token_10052_radian_tower2|token_10053_radian_tower3",
                        },
                    ],
                },
            ]

        if stage_floor > 1:
            stage_floor -= 1

            raidian_buff_lst += [
                {
                    "key": "char_attribute_add",
                    "blackboard": [
                        {"key": "attack_speed", "value": 35},
                        {
                            "key": "selector.char",
                            "valueStr": "token_10051_radian_tower1|token_10052_radian_tower2|token_10053_radian_tower3",
                        },
                    ],
                },
            ]

        if stage_floor > 1:
            stage_floor -= 1

            raidian_buff_lst += [
                {
                    "key": "deck_card_buff",
                    "blackboard": [
                        {"key": "dont_occupy_deploy_cnt", "value": 1},
                        {
                            "key": "selector.char",
                            "valueStr": "token_10051_radian_tower1|token_10052_radian_tower2|token_10053_radian_tower3",
                        },
                    ],
                },
                {
                    "key": "char_ability_new_at_root",
                    "blackboard": [
                        {"key": "key", "valueStr": "rogue_2_occupy_zero[token]"},
                        {
                            "key": "selector.char",
                            "valueStr": "token_10051_radian_tower1|token_10052_radian_tower2|token_10053_radian_tower3",
                        },
                    ],
                },
            ]

        return raidian_buff_lst

    def get_unkeep_buff(self):
        unkeep_buff = super().get_unkeep_buff()
        if run_masters(self.player_data) is not None:
            # The levels of 电弧 give the run their own rows of these.
            return unkeep_buff

        stage_id = self.request_json["stageId"]
        stage_floor = self.get_stage_floor(stage_id)

        raidian_buff_lst = self.get_raidian_buff_lst(stage_floor)

        unkeep_buff += raidian_buff_lst

        return unkeep_buff

    def get_stage_buff_lst(self, floor_difficulty):
        stage_id = self.request_json["stageId"]

        stage_floor = self.get_stage_floor(stage_id)

        stage_buff_lst = []

        floor_difficulty_rate = 1 + 0.01 * floor_difficulty

        stage_buff_lst += [
            {
                "key": "zone_into_buff",
                "blackboard": [
                    {"key": "buff", "valueStr": "global_buff_normal"},
                    {"key": "key", "valueStr": "enemy_atk_down"},
                    {"key": "atk", "value": floor_difficulty_rate},
                    {
                        "key": "selector.enemy_exclude",
                        "valueStr": "enemy_10061_cjglon|enemy_10062_cjblon",
                    },
                ],
            },
            {
                "key": "zone_into_buff",
                "blackboard": [
                    {"key": "buff", "valueStr": "global_buff_normal"},
                    {"key": "key", "valueStr": "enemy_max_hp_down"},
                    {"key": "max_hp", "value": floor_difficulty_rate},
                    {
                        "key": "selector.enemy_exclude",
                        "valueStr": "enemy_1196_msfyin|enemy_1196_msfyin_2|enemy_1198_msfshu|enemy_1198_msfshu_2|enemy_1200_msfjin|enemy_1200_msfjin_2|enemy_1202_msfzhi|enemy_1202_msfzhi_2|enemy_1204_msfhu|enemy_1204_msfhu_2|enemy_1206_msfpin|enemy_1206_msfpin_2|enemy_1208_msfji|enemy_1208_msfji_2|enemy_1210_msfden|enemy_1210_msfden_2|enemy_10059_cjgfod|enemy_10060_cjbfod|enemy_2121_dyspl2|enemy_2101_dyspll",
                    },
                ],
            },
        ]

        for i in range(stage_floor):
            stage_buff_lst += [
                {
                    "key": "global_buff_normal",
                    "blackboard": [
                        {"key": "key", "valueStr": "enemy_atk_down"},
                        {"key": "atk", "value": floor_difficulty_rate},
                        {
                            "key": "selector.enemy_exclude",
                            "valueStr": "enemy_10061_cjglon|enemy_10062_cjblon",
                        },
                    ],
                },
                {
                    "key": "global_buff_normal",
                    "blackboard": [
                        {"key": "key", "valueStr": "enemy_max_hp_down"},
                        {"key": "max_hp", "value": floor_difficulty_rate},
                        {
                            "key": "selector.enemy_exclude",
                            "valueStr": "enemy_1196_msfyin|enemy_1196_msfyin_2|enemy_1198_msfshu|enemy_1198_msfshu_2|enemy_1200_msfjin|enemy_1200_msfjin_2|enemy_1202_msfzhi|enemy_1202_msfzhi_2|enemy_1204_msfhu|enemy_1204_msfhu_2|enemy_1206_msfpin|enemy_1206_msfpin_2|enemy_1208_msfji|enemy_1208_msfji_2|enemy_1210_msfden|enemy_1210_msfden_2|enemy_10059_cjgfod|enemy_10060_cjbfod|enemy_2121_dyspl2|enemy_2101_dyspll",
                        },
                    ],
                },
            ]
        return stage_buff_lst
