"""Everything the fitness agent gets about the body and the training, aligned by date."""
from __future__ import annotations

from datetime import date, timedelta

from .estimate import estimate, fit
from .notes import Note
from .readiness import baselines, readiness
from .status import candidate
from .timeline import build_timeline, qc_sessions


def build_context(snapshot: dict, store: dict, today: str, days: int = 14,
                  notes: list[Note] | None = None) -> dict:
    start = (date.fromisoformat(today) - timedelta(days=days - 1)).isoformat()
    sessions = qc_sessions(snapshot)
    base = baselines(store, today)
    last = max(sessions, key=lambda s: s["date"], default=None)
    rows = build_timeline(store, sessions, start, today, notes)
    while rows and not rows[0]["training"] and not rows[0]["notes"] and all(
            v is None for k, v in rows[0].items() if k not in ("date", "training", "notes")):
        rows.pop(0)  # nothing recorded yet: skip instead of spending tokens on empty rows
    ready = readiness(store, today, base)
    est = estimate(store, today, fit(store, store.get("readiness_logged", {})))
    return {
        "today": today,
        "history_days": len(store["days"]),
        "baselines": {m: b["median"] for m, b in base.items()},
        "readiness": ready,
        "readiness_estimate": est,
        "status_candidate": candidate(ready, est).model_dump(),
        "last_quickcoach_session": {"date": last["date"], "title": last["title"]} if last else None,
        "timeline": rows,
    }
