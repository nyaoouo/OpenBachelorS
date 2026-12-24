# Exact ticket eligibility from the V079 LocalArknights GPGoodList (5cd68ae).
GIFT_PACKAGE_TICKETS = {
    "GP_gM_96_M_1": "giftPackageTicket_3_2",
    "GP_gM_96_M_2": "giftPackageTicket_1_2",
    "GP_gM_96_M_4": "giftPackageTicket_1_5",
    "GP_gM_96_M_5": "giftPackageTicket_1_3",
    "GP_gM_96_M_6": "giftPackageTicket_1_5",
}


def gift_package_ticket_ids(good_id):
    ticket_id = GIFT_PACKAGE_TICKETS.get(good_id)
    return [ticket_id] if ticket_id is not None else []
