"""Fetch the last N days from Garmin, keep the raw copy for debugging, return the compact summary."""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

from .client import GarminClient
from .fetch import fetch_range
from .summary import summarize


def read_week(api_key: str, days: int = 7, raw_dir: Path | None = None) -> dict:
    end = date.today()
    start = end - timedelta(days=days - 1)
    raw = fetch_range(GarminClient(api_key), start.isoformat(), end.isoformat())
    if raw_dir is not None:
        raw_dir.mkdir(parents=True, exist_ok=True)
        (raw_dir / f"{end.isoformat()}.json").write_text(json.dumps(raw))
    return summarize(raw)
