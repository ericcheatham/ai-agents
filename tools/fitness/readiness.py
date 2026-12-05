"""Personal baselines and a readiness check computed in code, so the agent reasons over numbers it didn't invent.

Garmin's own Training Readiness score isn't available on the Personal API, so this uses the same inputs it
does (last night's sleep, HRV vs baseline, recent sleep and stress, acute load) and reports each one plainly.
Thresholds match agents/fitness/knowledge/baselines.md.
"""
from __future__ import annotations

from datetime import date, timedelta
from statistics import median

METRICS = ("hrv", "rhr", "sleep_h", "sleep_score", "stress")
MIN_DAYS = 7


def _back(as_of: str, n: int) -> str:
    return (date.fromisoformat(as_of) - timedelta(days=n)).isoformat()


def _values(store: dict, key: str, start: str, end: str) -> list:
    return [d[key] for k, d in store["days"].items() if start <= k <= end and d.get(key) is not None]


def baselines(store: dict, as_of: str, window: int = 28) -> dict:
    out = {}
    for m in METRICS:
        vals = _values(store, m, _back(as_of, window), _back(as_of, 1))
        out[m] = {"median": round(median(vals), 1) if len(vals) >= MIN_DAYS else None, "n": len(vals)}
    return out


def _day(store, d, key):
    return store["days"].get(d, {}).get(key)


def _avg(vals):
    return round(sum(vals) / len(vals), 1) if vals else None


def _load(store, start, end):
    return sum(a.get("load") or 0 for a in store["activities"].values() if start <= a["date"] <= end)


def readiness(store: dict, as_of: str, base: dict) -> dict:
    yday = _back(as_of, 1)
    hrv_b, rhr_b = base["hrv"]["median"], base["rhr"]["median"]
    hrv, rhr = _day(store, as_of, "hrv"), _day(store, as_of, "rhr")

    load_7d = _load(store, _back(as_of, 6), as_of)
    have_28 = bool(store["days"]) and min(store["days"]) <= _back(as_of, 27)
    weekly = _load(store, _back(as_of, 27), as_of) / 4 if have_28 else None
    ratio = round(load_7d / weekly, 2) if weekly else None

    flags = []
    if hrv_b and all((_day(store, d, "hrv") or hrv_b) < 0.85 * hrv_b for d in (yday, as_of)):
        flags.append("HRV below 85% of baseline 2+ days")
    if rhr_b and all((_day(store, d, "rhr") or 0) > rhr_b + 5 for d in (yday, as_of)):
        flags.append("RHR 5+ bpm above baseline 2+ days")
    last3 = [_day(store, _back(as_of, i), "sleep_h") for i in range(3)]
    if all(v is not None and v < 6 for v in last3):
        flags.append("sleep under 6h 3+ nights")
    if ratio is not None and ratio > 1.3:
        flags.append("7-day load over 130% of 4-week average")
    if ratio is not None and ratio < 0.7:
        flags.append("7-day load under 70% of 4-week average")

    return {
        "date": as_of,
        "sleep_score_last_night": _day(store, as_of, "sleep_score"),
        "hrv_vs_baseline_pct": round((hrv - hrv_b) / hrv_b * 100) if hrv is not None and hrv_b else None,
        "rhr_vs_baseline_bpm": round(rhr - rhr_b) if rhr is not None and rhr_b else None,
        "sleep_3_nights_avg_h": _avg([v for v in last3 if v is not None]),
        "stress_3_days_avg": _avg([v for i in range(3) if (v := _day(store, _back(as_of, i), "stress")) is not None]),
        "load_7d": load_7d,
        "load_28d_weekly_avg": weekly,
        "acute_chronic": ratio,
        "flags": flags,
    }
