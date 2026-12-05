from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

Label = Literal["overreaching", "building", "maintaining", "recovering", "run-down"]

HRV_STRAINED_PCT = -15
READINESS_STRAINED = 50


class StatusCandidate(BaseModel):
    label: Label | None
    reasons: list[str]


def candidate(readiness: dict, estimate: dict) -> StatusCandidate:
    ratio, hrv_pct, est = readiness["acute_chronic"], readiness["hrv_vs_baseline_pct"], estimate.get("score")
    if ratio is None:
        return StatusCandidate(label=None, reasons=["needs 28 days of history to judge load"])
    reasons = [f"7-day load {ratio}x the 4-week average"]
    if hrv_pct is not None and hrv_pct <= HRV_STRAINED_PCT:
        reasons.append(f"HRV {-hrv_pct}% below baseline")
    if est is not None and est < READINESS_STRAINED:
        reasons.append(f"readiness estimate {est}")
    reasons += readiness["flags"]
    strained = len(reasons) > 1
    # Strain with rising load is the training; strain without it is something else (sleep, illness, life).
    if strained:
        label = "overreaching" if ratio >= 1.0 else "run-down"
    else:
        label = "building" if ratio > 1.0 else "maintaining" if ratio >= 0.8 else "recovering"
    return StatusCandidate(label=label, reasons=reasons)
