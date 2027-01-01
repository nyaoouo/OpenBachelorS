from fastapi import APIRouter, Request, Response

from ..util.faketime import faketime
from ..push_message import toast
from ..modes.sandbox_perm.topics import reclamation_available
from ..modes.sandbox_perm.shop import (
    buy_opening_reclamation_good,
    reclamation_shop_catalog,
    reclamation_shop_topic,
)
from ..side_story.events import is_side_story_shop, live_side_stories, side_story_shop_id
from ..shop.template_shop import buy_side_story_good, side_story_market_listing
from ..util.player_data import player_data_decorator

router = APIRouter()


@router.post("/templateShop/getGoodList")
@player_data_decorator
async def templateShop_getGoodList(player_data, request: Request):
    request_json = await request.json()
    shop_id = request_json.get("shopId")
    if player_data.is_opening and shop_id is not None:
        timestamp = int(faketime())
        for activity_id in live_side_stories(timestamp):
            if shop_id == side_story_shop_id(activity_id):
                return side_story_market_listing(player_data, timestamp, activity_id)
        if is_side_story_shop(shop_id):
            return {"result": 1, "error": "Activity rewards are unavailable"}
    if player_data.is_opening and reclamation_shop_topic(shop_id):
        if not reclamation_available(player_data):
            return {"result": 1, "error": "Reclamation Algorithm is locked"}
        return reclamation_shop_catalog(player_data, shop_id, int(faketime()))
    return {
        "data": {
            "shopId": "fake_shop",
            "type": "SHOP_RARITY_GROUP",
        },
        "nextSyncTime": -1,
    }


@router.post("/templateShop/buyGood")
@player_data_decorator
async def templateShop_buyGood(player_data, request: Request):
    if not player_data.is_opening:
        return Response(status_code=404)
    request_json = await request.json()
    shop_id = request_json.get("shopId")
    timestamp = int(faketime())
    if shop_id is not None:
        for activity_id in live_side_stories(timestamp):
            if shop_id == side_story_shop_id(activity_id):
                response = buy_side_story_good(
                    player_data, request_json.get("goodId"), request_json.get("count"), timestamp, activity_id
                )
                if response.get("result"):
                    text = "兑换未完成，请确认商店开放时间、库存和活动代币余额。"
                    return toast(text, **response, shopId=shop_id, itemList=[])
                return response
    if is_side_story_shop(shop_id):
        return toast(
            "活动商店已关闭，本次未兑换。",
            result=1, error="Activity rewards are unavailable", shopId=shop_id, itemList=[],
        )
    if not reclamation_shop_topic(shop_id):
        return Response(status_code=404)
    if not reclamation_available(player_data):
        return {"result": 1, "error": "Reclamation Algorithm is locked"}
    return buy_opening_reclamation_good(
        player_data, shop_id, request_json["goodId"], request_json["count"], int(faketime())
    )
