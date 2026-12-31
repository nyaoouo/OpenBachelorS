"""act12d6 刻俄柏的灰蕈迷境: 安全屋."""

# Counts from the choice descriptions of the topic table; PRTS: three of the four, drawn.
REST_CORNER = {
    "enter": "scene_rest_enter",
    "first": {
        "choice_rest_1": ("act12d6_hp", 5),
        "choice_rest_2": ("act12d6_upgrade_ticket_all", 1),
        "choice_rest_3": ("act12d6_population", 3),
        "choice_rest_4": ("act12d6_squad_capacity", 1),
    },
    "free": True,
    "scenes": {"scene_rest_enter", *(f"scene_rest_{number}" for number in range(1, 5))},
}
