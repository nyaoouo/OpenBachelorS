import random


# Local forecast for the three-day RA-EX-1 expedition.
_NEXT_WEATHER = {
    1: "weather_rain",
    2: "weather_normal",
}


def next_expedition_weather(node_id: str, difficulty_id: str, completed_day: int) -> str | None:
    if node_id != "sandbox_2_node_20" or difficulty_id != "difficulty_0":
        return None
    return _NEXT_WEATHER.get(completed_day)


def expedition_forecast(config, node_id, difficulty_id, day):
    weather = next_expedition_weather(node_id, difficulty_id, day)
    if weather is None:
        # No expedition weights are published. The base has its own unrelated distribution.
        weather = random.choice([key for key, _ in config["weatherData"]])
    wind = random.randrange(4) if weather == "weather_wind" else 0
    return weather, wind
