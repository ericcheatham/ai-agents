"""Estimate Garmin's Training Readiness from its published inputs.

Garmin lists the inputs (last night's sleep score, recovery time, HRV status, acute load, 3-night sleep,
3-day stress) but not the math. Each input becomes a 0-100 factor; the score is half weighted mean, half the
worst factor (a bad night caps the day), until `fit` tunes that against scores you logged with /tr.
Everything here is a guess until it's calibrated; the report says which.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from itertools import product

from .readiness import baselines, readiness

FACTORS = ("sleep", "sleep_history", "hrv", "stress_history", "acute_load", "recovery")
READ_AT = "07:00"            # readiness is judged in the morning
RECOVERY_H_PER_LOAD = 0.4    # guess: load 100 -> ~40h, in line with Garmin's typical 1-2 day recovery times
HRV_STATUS = {"BALANCED": 90, "UNBALANCED": 50, "LOW": 30, "POOR": 10}
MIN_PAIRS = 14


def band(score: int) -> str:
    for floor, name in ((95, "Prime"), (75, "High"), (50, "Moderate"), (25, "Low")):
        if score >= floor:
            return name
    return "Poor"


def _clamp(x: float) -> float:
    return max(0.0, min(100.0, x))


def _scale(x, good, bad):
    """100 at `good`, 0 at `bad`, linear between."""
    return None if x is None else round(_clamp((x - bad) / (good - bad) * 100))


def recovery_hours_left(store: dict, as_of: str, at: str = READ_AT) -> int:
    now = datetime.fromisoformat(f"{as_of}T{at}")
    left = 0.0
    for a in store["activities"].values():
        if not a.get("load") or not a.get("start"):
            continue
        end = datetime.fromisoformat(f"{a['date']}T{a['start']}") + timedelta(minutes=a.get("min") or 0)
        if end > now or now - end > timedelta(days=4):
            continue
        left = max(left, a["load"] * RECOVERY_H_PER_LOAD - (now - end).total_seconds() / 3600)
    return round(left)


def factors(store: dict, as_of: str, at: str = READ_AT) -> dict:
    day = lambda i, k: store["days"].get((datetime.fromisoformat(as_of) - timedelta(days=i)).date().isoformat(), {}).get(k)
    base = baselines(store, as_of)
    r = readiness(store, as_of, base)
    hrv, hrv_b = day(0, "hrv"), base["hrv"]["median"]
    if hrv is not None and hrv_b:
        hrv_f = _scale(hrv, hrv_b, 0.7 * hrv_b)
    else:
        hrv_f = HRV_STATUS.get(day(0, "hrv_status"))
    scores = [v for i in range(3) if (v := day(i, "sleep_score")) is not None]
    return {
        "sleep": day(0, "sleep_score"),
        "sleep_history": round(sum(scores) / len(scores)) if scores else None,
        "hrv": hrv_f,
        "stress_history": _scale(r["stress_3_days_avg"], 25, 75),
        "acute_load": _scale(r["acute_chronic"], 1.0, 1.5),
        "recovery": _scale(recovery_hours_left(store, as_of, at), 0, 48),
    }


def combine(f: dict, k: float = 0.5, weights: dict | None = None) -> dict:
    present = {n: v for n, v in f.items() if v is not None}
    if not present:
        return {"score": None, "limiter": None}
    w = {n: (weights or {}).get(n, 1.0) for n in present}
    mean = sum(present[n] * w[n] for n in present) / sum(w.values())
    limiter = min(present, key=present.get)
    return {"score": round((1 - k) * mean + k * present[limiter]), "limiter": limiter}


def estimate(store: dict, as_of: str, model: dict | None = None, at: str = READ_AT) -> dict:
    f = factors(store, as_of, at)
    out = combine(f, **({"k": model["k"], "weights": model["weights"]} if model else {}))
    return {
        "score": out["score"],
        "band": band(out["score"]) if out["score"] is not None else None,
        "limiter": out["limiter"],
        "factors": f,
        "calibrated": model is not None,
        "typical_error": model["mae"] if model else None,
    }


def fit(store: dict, actual: dict) -> dict | None:
    """Grid-search the blend and factor weights against logged Garmin scores. Needs MIN_PAIRS days."""
    pairs = []
    for d, v in sorted(actual.items()):
        if d in store["days"]:
            score, at = (v["score"], v.get("at") or READ_AT) if isinstance(v, dict) else (v, READ_AT)
            pairs.append((factors(store, d, at), score))
    if len(pairs) < MIN_PAIRS:
        return None

    def mae(k, weights):
        errs = [abs(combine(f, k, weights)["score"] - s) for f, s in pairs if combine(f, k, weights)["score"] is not None]
        return sum(errs) / len(errs) if errs else float("inf")

    default = mae(0.5, None)
    best = (default, 0.5, {n: 1.0 for n in FACTORS})
    for k in (0, 0.25, 0.5, 0.75, 1):
        for ws in product((0.5, 1.0, 2.0), repeat=len(FACTORS)):
            weights = dict(zip(FACTORS, ws))
            e = mae(k, weights)
            if e < best[0]:
                best = (e, k, weights)
    return {"k": best[1], "weights": best[2], "n": len(pairs), "mae": round(best[0], 1), "mae_default": round(default, 1)}
