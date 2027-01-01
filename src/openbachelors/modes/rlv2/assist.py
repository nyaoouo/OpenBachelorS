"""助战: one borrowed operator a run, on a ticket of the initial recruit step."""
from ...const.json_const import false, null
from ...util.assist_ext import build_assist_char_obj, profession_assist_lst_dict
from ...util.faketime import faketime
from ...util.helper import get_char_num_id, get_friend_uid_from_assist_lst_idx
from ...util.player_data import player_data_template
from ...util.run_random import Random
from .game import RUN_PROGRESS, roguelike_pending, roguelike_theme
from .nodes import normal_run
from .recruit import initial_recruit, initial_ticket_pools, is_obtainable, quote_recruits, ticket_traits


# Run progress: [ticket, profession, uid, charId] of the operator borrowed.
BORROWED = "initialAssist"
# Run progress: {class: how often its supports were searched}.
SEARCHES = "supportSearches"
# The supports of one search.
PAGE = 9


class AssistRoute:
    """The offer of a ticket and its two requests."""

    def initial_support_allowed(self, current):
        """Whether the run may borrow an operator."""
        return normal_run(self)

    def offer_initial_support(self, current, ticket):
        """When a ticket opens. A ticket which the squad adds to the initial ones has no offer."""
        if not self.initial_support_allowed(current) or not initial_recruit(current, ticket):
            return
        theme = roguelike_theme(self.theme_id)
        held = (item["id"] for _, item in current["inventory"]["relic"])
        if (
            BORROWED not in self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
            and ticket["id"] in theme["recruitTickets"]
            and "TIER_6" in theme["recruitTickets"][ticket["id"]]["rarityList"].copy()
            and not ticket_traits(theme, ticket["id"])[1]
            and not any(ticket["id"] in pool for pool, _ in initial_ticket_pools(theme, held))
            and self.can_afford_support(theme, current, ticket)
        ):
            ticket["needAssist"] = True

    def can_afford_support(self, theme, current, ticket):
        """Whether the hope of the run covers one of the operators the ticket would show."""
        hope = current["player"]["property"]["population"]
        return any(
            offer["recruit"]["population"] <= hope["max"] - hope["cost"]
            for profession in theme["recruitTickets"][ticket["id"]]["professionList"].copy()
            if profession in profession_assist_lst_dict
            for offer in self.initial_support_options(theme, current, ticket, profession)
        )

    def close_initial_support_offer(self, ticket):
        """When an opening run uses or closes a recruit ticket."""
        if "needAssist" not in ticket or not ticket["needAssist"]:
            return
        ticket["needAssist"] = False
        for key in ("assistList", "starFriendAssistList"):
            if key in ticket:
                del ticket[key]

    def initial_support(self, *, recruit):
        unavailable = {"result": 1, "error": "Unavailable initial support recruitment"}
        request = self.request_json
        ticket_id, profession = request.get("ticketIndex"), request.get("profession")
        if not isinstance(ticket_id, str) or not isinstance(profession, str):
            return unavailable
        current = self.player_data["rlv2"]["current"]
        tickets = current["inventory"]["recruit"]
        progress = self.player_data.extra_save.save_obj.get(RUN_PROGRESS, {})
        if ticket_id not in tickets or not self.initial_support_allowed(current):
            return unavailable
        ticket = tickets[ticket_id]
        receipt = [ticket_id, profession, request.get("assistUid"), request.get("assistCharId")]
        pending = roguelike_pending(current, "RECRUIT")
        if (
            pending is None or pending["content"]["recruit"]["ticket"] != ticket_id
            or ticket["state"] != 1 or not ticket["needAssist"]
            or not initial_recruit(current, ticket) or BORROWED in progress
        ):
            return unavailable
        theme = roguelike_theme(self.theme_id)
        definition = theme["recruitTickets"][ticket["id"]]
        if profession not in definition["professionList"].copy() or profession not in profession_assist_lst_dict:
            return unavailable
        lists = ticket["assistList"].copy() if "assistList" in ticket else {}
        if not recruit:
            searches = progress.setdefault(SEARCHES, {})
            search = searches.get(profession, 0)
            searches[profession] = search + 1
            lists[profession] = self.initial_support_options(theme, current, ticket, profession, search)
            ticket["assistList"] = lists
            ticket["starFriendAssistList"] = {}
            return self.response
        offer = next(
            (item for item in lists.get(profession, ())
             if item["orig"]["uid"] == receipt[2] and item["recruit"]["charId"] == receipt[3]),
            None,
        )
        if offer is None:
            return unavailable
        self.finish_recruit(current, ticket_id, offer["recruit"].copy())
        if "chars" in self.response:
            progress[BORROWED] = receipt
        return self.response

    def searched_supports(self, current, profession, search):
        """The operators which a search shows: the next ones in an order of the run, from the start again at its end."""
        owned = {char["charId"] for _, char in current["troop"]["chars"]}
        roster = player_data_template["troop"]["chars"]
        pool = [
            char_id for _, char_id in profession_assist_lst_dict[profession]
            if char_id not in owned and str(get_char_num_id(char_id)) in roster and is_obtainable(char_id)
        ]
        Random(f"{self.procedural_seed()}:support:{profession}").shuffle(pool)
        first = search * PAGE % max(len(pool), 1)
        return [*pool[first:], *pool[:first]][:PAGE]

    def initial_support_options(self, theme, current, ticket, profession, search=0):
        roster = player_data_template["troop"]["chars"]
        offers = []
        for char_id in self.searched_supports(current, profession, search):
            num_id = get_char_num_id(char_id)
            shared = build_assist_char_obj(self.player_data, char_id)
            option = self.run_recruit_option(roster[str(num_id)].copy(), str(len(offers)), limited=True)
            option["type"] = "ASSIST"
            quote_recruits(theme, current, [option], ticket["id"], initial=True)
            offers.append({
                "orig": {
                    "uid": get_friend_uid_from_assist_lst_idx(num_id), "nickName": "罗德岛", "nickNumber": "0000",
                    "level": 120, "lastOnlineTime": int(faketime()), "avatarId": "0", "avatar": {"type": "ICON", "id": "avatar_def_01"},
                    "aliasName": null, "assistSlotIndex": 0, "assistCharList": [shared, null, null],
                    "isFriend": false, "canRequestFriend": false, "isStarFriend": false,
                },
                "recruit": option,
            })
        return offers
