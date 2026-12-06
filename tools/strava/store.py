"""Strava activities as returned by the MCP's list_activities, reduced to what Garmin lacks."""
from __future__ import annotations

from pydantic import BaseModel


class _Summary(BaseModel):
    distance: float | None = None
    moving_time: int | None = None
    elevation_gain: float | None = None
    avg_pace: float | None = None
    avg_cadence: float | None = None
    pr_count: int | None = None


class _Weather(BaseModel):
    temperature: float | None = None
    humidity: float | None = None


class _Activity(BaseModel):
    id: str
    sport_type: str
    start_local: str
    summary: _Summary = _Summary()
    weather: _Weather | None = None


def _round(v: float | None) -> int | None:
    return None if v is None else round(v)


def parse_activities(raw: dict) -> list[dict]:
    # The fetch asks for preferred units; a metric account would silently mislabel every number.
    unit = raw.get("value_units", {}).get("distance")
    if unit != "miles":
        raise ValueError(f"expected Strava distances in miles, got {unit!r}")
    out = []
    for a in (_Activity.model_validate(x) for x in raw.get("activities", [])):
        s, w = a.summary, a.weather or _Weather()
        out.append({
            "id": a.id, "date": a.start_local[:10], "start": a.start_local[11:16], "type": a.sport_type,
            "mi": s.distance, "moving_min": None if s.moving_time is None else round(s.moving_time / 60),
            "pace_s_mi": _round(s.avg_pace), "elev_ft": _round(s.elevation_gain), "cadence": _round(s.avg_cadence),
            "prs": s.pr_count, "temp_f": _round(w.temperature), "humidity": _round(w.humidity),
        })
    return out


def merge_strava(store: dict, activities: list[dict]) -> dict:
    strava = {**store.get("strava", {}), **{a["id"]: a for a in activities}}
    return {**store, "strava": dict(sorted(strava.items(), key=lambda kv: (kv[1]["date"], kv[1]["start"])))}
