"""python -m tools.quickcoach  ->  read QuickCoach, save a snapshot, print the diff as JSON.

Env: QUICKCOACH_URL (required), DATA_DIR (default: data). Snapshots go to $DATA_DIR/quickcoach/.
Exit 2 if nothing parsed (likely a site change); the last good snapshot is kept.
"""
import asyncio
import json
import os
import sys
from pathlib import Path

from .diff import diff
from .read import read_raw
from .snapshot import build_snapshot, latest_snapshot, save_snapshot


def main() -> int:
    url = os.environ.get("QUICKCOACH_URL")
    if not url:
        print("QUICKCOACH_URL is not set", file=sys.stderr)
        return 1
    directory = Path(os.environ.get("DATA_DIR", "data")) / "quickcoach"

    snap = build_snapshot(asyncio.run(read_raw(url)))
    if not snap["plans"] or not any(p["exercises"] for p in snap["plans"].values()):
        print("QuickCoach parsed 0 plans/exercises; the page may have changed. Snapshot not saved.",
              file=sys.stderr)
        return 2

    result = diff(latest_snapshot(directory), snap)
    save_snapshot(directory, snap)
    print(json.dumps(result, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
