"""Pulls Garmin and Strava into the history store and builds what the agent is shown."""
from __future__ import annotations

import asyncio
import json
import logging
import os
from datetime import date, timedelta
from pathlib import Path

from runtime import strava_fetch
from tools.fitness.context import build_context
from tools.fitness.history import load_store, merge_summary, save_store
from tools.fitness.notes import load_notes
from tools.garmin.week import read_week
from tools.strava.store import merge_strava, parse_activities

log = logging.getLogger("gather")
FULL_DAYS = 28  # first pull fills the baseline window; after that a week keeps it current


def data_dir() -> Path:
    return Path(os.environ.get("DATA_DIR", "data"))


def history_path() -> Path:
    return data_dir() / "fitness" / "history.json"


def notes_path() -> Path:
    return data_dir() / "fitness" / "notes.jsonl"


async def _pull_garmin(store: dict) -> tuple[dict, str | None]:
    key = os.environ.get("GARMIN_PERSONAL_API_KEY")
    if not key:
        log.warning("GARMIN_PERSONAL_API_KEY not set, skipping")
        return store, None
    days = 7 if len(store["days"]) >= FULL_DAYS else FULL_DAYS
    try:
        summary = await asyncio.to_thread(read_week, key, days, data_dir() / "garmin" / "raw")
    except Exception as e:  # the report still goes out, from saved history
        log.exception("garmin read failed")
        return store, str(e)[:200]
    store = merge_summary(store, summary)
    log.info("garmin: fetched %d days, %d activities; history %d days",
             len(summary["days"]), len(summary["activities"]), len(store["days"]))
    for name, err in summary["errors"].items():
        log.warning("garmin: %s failed: %s", name, err)
    return store, None


async def _pull_strava(store: dict) -> dict:
    """A failure only costs the Strava fields."""
    today = date.today()
    days = 7 if store.get("strava") else FULL_DAYS
    try:
        raw = await strava_fetch.fetch((today - timedelta(days=days - 1)).isoformat(), today.isoformat())
        if raw is None:
            return store
        raw_dir = data_dir() / "strava" / "raw"
        raw_dir.mkdir(parents=True, exist_ok=True)
        (raw_dir / f"{today.isoformat()}.json").write_text(json.dumps(raw))
        acts = parse_activities(raw)
    except Exception:
        log.exception("strava fetch failed")
        return store
    store = merge_strava(store, acts)
    log.info("strava: fetched %d activities; history %d", len(acts), len(store["strava"]))
    return store


async def fitness_context(snap: dict) -> tuple[dict | None, str | None]:
    """Returns (context, garmin_error). Context is None only when there is no history at all."""
    store, error = await _pull_garmin(load_store(history_path()))
    if strava_fetch.enabled():
        store = await _pull_strava(store)
    save_store(history_path(), store)
    if not store["days"]:
        return None, error
    return build_context(snap, store, date.today().isoformat(), notes=load_notes(notes_path())), error
