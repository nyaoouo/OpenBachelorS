from ....util import run_random as random


_WEATHER_TECH_RUNES = {
    "sandbox_2_tech_explore_4": "sandbox_v3_weather_heat[ex]",
    "sandbox_2_tech_explore_12": "sandbox_v3_weather_storm[ex]",
    "sandbox_2_tech_explore_15": "sandbox_v3_weather_lightning[ex]",
    "sandbox_2_tech_explore_17": "sandbox_v3_weather_rain[ex]",
}


def weather_tech_runes(unlocked_tech):
    return [rune for tech_id, rune in _WEATHER_TECH_RUNES.items() if tech_id in unlocked_tech]


def expedition_forecast(config):
    # No expedition weights are published. The base has its own unrelated distribution.
    weather = random.choice([key for key, _ in config["weatherData"]])
    wind = random.randrange(4) if weather == "weather_wind" else 0
    return weather, wind
