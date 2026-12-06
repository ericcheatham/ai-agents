"""Keep every Garmin day and activity we've seen, so baselines and learnings can look back past 7 days."""
from __future__ import annotations

import json
from pathlib import Path


def _key(a: dict) -> str:
    return f"{a['date']}|{a.get('type')}|{a.get('name')}|{a.get('min')}"


def merge_summary(store: dict, summary: dict) -> dict:
    days = dict(store.get("days", {}))
    acts = dict(store.get("activities", {}))
    for d in summary.get("days", []):
        days[d["date"]] = d  # newer read wins: Garmin revises today's numbers during the day
    for a in summary.get("activities", []):
        acts[_key(a)] = a
    return {"days": dict(sorted(days.items())), "activities": dict(sorted(acts.items())),
            "readiness_logged": dict(store.get("readiness_logged", {})),
            "strava": dict(store.get("strava", {}))}


def load_store(path: Path) -> dict:
    if not path.exists():
        return {"days": {}, "activities": {}, "readiness_logged": {}}
    store = json.loads(path.read_text())
    store.setdefault("readiness_logged", {})
    return store


def save_store(path: Path, store: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(store, indent=1))
