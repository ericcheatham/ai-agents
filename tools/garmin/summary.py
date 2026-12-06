"""Shrink a raw Garmin week (~100KB) to a compact summary the agent can read cheaply."""
from __future__ import annotations


def _ok(raw: dict, name: str):
    v = raw.get(name)
    return None if v is None or (isinstance(v, dict) and "error" in v) else v


def _get(d: dict | None, *path):
    for p in path:
        if not isinstance(d, dict):
            return None
        d = d.get(p)
    return d


def _hours(seconds) -> float | None:
    return round(seconds / 3600, 1) if seconds else None


def _int(x):
    return round(x) if isinstance(x, (int, float)) else None


def _pace(speed_mps) -> str | None:
    if not speed_mps:
        return None
    sec = round(1000 / speed_mps)
    return f"{sec // 60}:{sec % 60:02d}"


def summarize(raw: dict) -> dict:
    missing = [n for n in ("daily", "sleep", "hrv", "activities") if _ok(raw, n) is None]
    errors = {n: raw[n]["error"] if isinstance(raw.get(n), dict) and "error" in raw[n] else "empty response"
              for n in missing}

    daily = {d["calendarDate"]: d for d in (_get(_ok(raw, "daily"), "data") or []) if d.get("calendarDate")}
    sleep = {s["calendarDate"]: s for s in (_ok(raw, "sleep") or []) if s.get("calendarDate")}
    hrv_list = _get(_ok(raw, "hrv"), "hrvSummaries") or []
    hrv = {h["calendarDate"]: h for h in hrv_list if h.get("calendarDate")}

    days = []
    for date in sorted(set(daily) | set(sleep) | set(hrv)):
        d, s, h = daily.get(date, {}), sleep.get(date, {}), hrv.get(date, {})
        moderate, vigorous = _get(d, "intensityMinutes", "moderate"), _get(d, "intensityMinutes", "vigorous")
        days.append({
            "date": date,
            "sleep_h": _hours(s.get("sleepTimeSeconds")),
            "sleep_score": _get(s, "sleepScores", "overall", "value"),
            "deep_h": _hours(s.get("deepSleepSeconds")),
            "rem_h": _hours(s.get("remSleepSeconds")),
            "hrv": h.get("lastNightAvg"),
            "hrv_status": h.get("status"),
            "rhr": _get(d, "heartRate", "restingValue"),
            "stress": _get(d, "stress", "avgLevel"),
            "bb_high": _get(d, "bodyBattery", "maxValue"),
            "bb_low": _get(d, "bodyBattery", "minValue"),
            "steps": _get(d, "movement", "steps", "value"),
            "intensity_min": (moderate or 0) + (vigorous or 0) if d else None,
        })

    activities = []
    for a in sorted(_ok(raw, "activities") or [], key=lambda a: a.get("startTimeLocal", "")):
        km = round(a["distance"] / 1000, 1) if a.get("distance") else None
        activities.append({
            "date": (a.get("startTimeLocal") or "")[:10],
            "type": _get(a, "activityType", "typeKey"),
            "name": a.get("activityName"),
            "min": _int((a.get("duration") or 0) / 60),
            "km": km,
            "avg_hr": _int(a.get("averageHR")),
            "max_hr": _int(a.get("maxHR")),
            "load": _int(a.get("activityTrainingLoad")),
            "effect": a.get("trainingEffectLabel"),
            "pace_min_km": _pace(a.get("averageSpeed")) if km else None,
            "start": (a.get("startTimeLocal") or "")[11:16] or None,
            "vo2": _int(a.get("vO2MaxValue")),
        })

    baseline = _get(hrv_list[-1], "baseline") if hrv_list else None
    return {
        "days": days,
        "activities": activities,
        "hrv_baseline": {"low": baseline.get("balancedLow"), "high": baseline.get("balancedUpper")} if baseline else None,
        "totals": {
            "activities": len(activities),
            "minutes": sum(a["min"] or 0 for a in activities),
            "km": round(sum(a["km"] or 0 for a in activities), 1),
            "load": sum(a["load"] or 0 for a in activities),
        },
        "missing": missing,
        "errors": errors,
    }
