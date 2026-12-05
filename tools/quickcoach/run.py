"""One full read: fetch, check, diff against the last snapshot, save."""
from __future__ import annotations

from pathlib import Path

from .diff import diff
from .read import read_raw
from .snapshot import build_snapshot, latest_snapshot, looks_broken, save_snapshot


async def run(url: str, directory: Path) -> tuple[dict, dict] | None:
    """Returns (diff_result, snapshot), or None if the read looked incomplete."""
    snap = build_snapshot(await read_raw(url))
    if looks_broken(snap):
        return None
    result = diff(latest_snapshot(directory), snap)
    save_snapshot(directory, snap)
    return result, snap
