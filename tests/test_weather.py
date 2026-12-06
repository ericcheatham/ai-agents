import pytest

from tools.weather.forecast import forecast_url, summarize

HOURS = [f"2026-12-06T{h:02d}:00" for h in range(24)]
RAW = {
    "daily": {"temperature_2m_max": [61.2], "temperature_2m_min": [44.6], "precipitation_probability_max": [40],
              "wind_speed_10m_max": [12.3], "sunrise": ["2026-12-06T07:03"], "sunset": ["2026-12-06T16:29"]},
    "hourly": {"time": HOURS, "temperature_2m": [40 + h * 0.5 for h in range(24)],
               "relative_humidity_2m": [90 - h for h in range(24)],
               "precipitation_probability": [0] * 14 + [40] * 10},
    "daily_units": {"temperature_2m_max": "°F"},
}


def test_summarize_day_and_run_window():
    assert summarize(RAW) == {
        "high_f": 61, "low_f": 45, "rain_chance_max_pct": 40, "wind_max_mph": 12,
        "sunrise": "07:03", "sunset": "16:29",
        "morning_7_to_9": {"temp_f": "44-44", "humidity_pct": "81-83", "rain_chance_max_pct": 0},
        "rain_from": "14:00",
    }


def test_summarize_no_rain_window():
    raw = {**RAW, "hourly": {**RAW["hourly"], "precipitation_probability": [10] * 24}}
    assert summarize(raw)["rain_from"] is None


def test_summarize_rejects_celsius():
    with pytest.raises(ValueError):
        summarize({**RAW, "daily_units": {"temperature_2m_max": "°C"}})


def test_forecast_url_asks_for_fahrenheit_and_local_time():
    url = forecast_url(40.68, -73.94)
    assert "temperature_unit=fahrenheit" in url and "timezone=America%2FNew_York" in url and "forecast_days=1" in url
