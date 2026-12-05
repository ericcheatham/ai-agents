"""Pull one date range from each Garmin endpoint the fitness agent uses."""
from __future__ import annotations

from .client import GarminError

# name -> (path, params builder). Ranges are inclusive yyyy-mm-dd.
ENDPOINTS = {
    "daily": lambda a, b: ("/usersummary-service/v2/dailysummaries", {"startDate": a, "endDate": b}),
    "sleep": lambda a, b: ("/sleep-service/sleep/dailySleepSummariesByDate", {"startDate": a, "endDate": b}),
    "hrv": lambda a, b: (f"/hrv-service/hrv/daily/{a}/{b}", {}),
    "activities": lambda a, b: ("/activitylist-service/activities/search/activities",
                                {"startDate": a, "endDate": b, "start": "0", "limit": "50"}),
}

# Reported as 404 on the Personal API (Garmin forum, 2026-11-16). `python -m tools.garmin probe` checks.
PROBES = {
    "training_readiness": lambda d: (f"/metrics-service/metrics/trainingreadiness/{d}", {}),
    "training_status": lambda d: (f"/metrics-service/metrics/trainingstatus/aggregated/{d}", {}),
    "max_metrics": lambda d: (f"/metrics-service/metrics/maxmet/daily/{d}/{d}", {}),
}


def fetch_range(client, start: str, end: str) -> dict:
    out = {}
    for name, build in ENDPOINTS.items():
        path, params = build(start, end)
        try:
            out[name] = client.get_json(path, params)
        except GarminError as e:
            out[name] = {"error": str(e)}
    return out
