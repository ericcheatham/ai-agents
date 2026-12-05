"""Build, save and load snapshots. No browser here, so it's all testable."""
from __future__ import annotations

import json
from pathlib import Path

from .parse import parse_home, parse_plan


def build_snapshot(raw: dict) -> dict:
    home = parse_home(raw["home"])
    status = {t: "next" for t in home["next"]}
    status.update({t: "pending" for t in home["pending"]})
    status.update({c["title"]: "completed" for c in home["completed"]})

    plans = {}
    for pid, text in raw["plans"].items():
        plan = parse_plan(text)
        plan["status"] = status.get(plan["title"], "unknown")
        plans[pid] = plan
    return {"taken_at": raw["taken_at"], "plans": plans}


def _filename(taken_at: str) -> str:
    # 2026-12-05T13:00:00 -> 2026-12-05T1300.json
    return taken_at[:13] + taken_at[14:16] + ".json"


def save_snapshot(directory: Path, snap: dict) -> Path:
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / _filename(snap["taken_at"])
    path.write_text(json.dumps(snap, indent=1))
    return path


def latest_snapshot(directory: Path) -> dict | None:
    files = sorted(Path(directory).glob("*.json"))
    return json.loads(files[-1].read_text()) if files else None


def looks_broken(snap: dict) -> bool:
    """True if the read probably caught pages mid-load or the site changed."""
    plans = list(snap["plans"].values())
    if not plans:
        return True
    if any(p["title"] == "Plan" for p in plans):  # QuickCoach's loading placeholder
        return True
    empty = sum(1 for p in plans if not p["exercises"])
    return empty > len(plans) / 2
