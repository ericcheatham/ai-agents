"""python -m tools.quickcoach  ->  read QuickCoach, save a snapshot, print the diff as JSON.

Env: QUICKCOACH_URL (required), DATA_DIR (default: data). Snapshots go to $DATA_DIR/quickcoach/.
Exit 2 if the read looks incomplete (pages caught mid-load, or a site change); the last good snapshot is kept.
"""
import asyncio
import json
import os
import sys
from pathlib import Path

from .run import run


def main() -> int:
    url = os.environ.get("QUICKCOACH_URL")
    if not url:
        print("QUICKCOACH_URL is not set", file=sys.stderr)
        return 1
    out = asyncio.run(run(url, Path(os.environ.get("DATA_DIR", "data")) / "quickcoach"))
    if out is None:
        print("QuickCoach read looks incomplete. Snapshot not saved.", file=sys.stderr)
        return 2
    print(json.dumps(out[0], indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
