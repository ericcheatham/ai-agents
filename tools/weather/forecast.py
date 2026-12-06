"""Today's forecast from Open-Meteo (free, no key), reduced to what a morning check-in uses."""
from __future__ import annotations

from urllib.parse import urlencode

BROOKLYN = (40.68, -73.94)  # where the Strava runs start
RAIN_LIKELY_PCT = 30


def forecast_url(lat: float, lon: float) -> str:
    q = {"latitude": lat, "longitude": lon, "forecast_days": 1, "timezone": "America/New_York",
         "temperature_unit": "fahrenheit", "wind_speed_unit": "mph",
         "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max,wind_speed_10m_max,"
                  "sunrise,sunset",
         "hourly": "temperature_2m,relative_humidity_2m,precipitation_probability"}
    return "https://api.open-meteo.com/v1/forecast?" + urlencode(q)


def _span(values: list[float]) -> str:
    return f"{round(min(values))}-{round(max(values))}"


def summarize(raw: dict) -> dict:
    unit = raw.get("daily_units", {}).get("temperature_2m_max")
    if unit != "°F":
        raise ValueError(f"expected °F from Open-Meteo, got {unit!r}")
    d, h = raw["daily"], raw["hourly"]
    hours = [t[11:13] for t in h["time"]]
    # The usual run starts around 7-10am, so that window matters more than the daily high.
    window = [i for i, hh in enumerate(hours) if 7 <= int(hh) <= 9]
    rain = h["precipitation_probability"]
    rain_from = next((h["time"][i][11:16] for i, p in enumerate(rain) if (p or 0) >= RAIN_LIKELY_PCT), None)
    return {
        "high_f": round(d["temperature_2m_max"][0]), "low_f": round(d["temperature_2m_min"][0]),
        "rain_chance_max_pct": d["precipitation_probability_max"][0], "wind_max_mph": round(d["wind_speed_10m_max"][0]),
        "sunrise": d["sunrise"][0][11:16], "sunset": d["sunset"][0][11:16],
        "morning_7_to_9": {"temp_f": _span([h["temperature_2m"][i] for i in window]),
                           "humidity_pct": _span([h["relative_humidity_2m"][i] for i in window]),
                           "rain_chance_max_pct": max(rain[i] or 0 for i in window)},
        "rain_from": rain_from,
    }


async def fetch_forecast(lat: float = BROOKLYN[0], lon: float = BROOKLYN[1]) -> dict:
    import aiohttp

    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20)) as s:
        async with s.get(forecast_url(lat, lon)) as r:
            r.raise_for_status()
            return summarize(await r.json())
