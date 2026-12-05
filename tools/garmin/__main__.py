"""python -m tools.garmin [days]  ->  save raw Garmin data for the last N days (default 7).
python -m tools.garmin probe  ->  check which extra metrics (training readiness etc.) the API allows.

Writes data/garmin/raw/<end-date>.json (gitignored: raw health data) and prints a size per endpoint.
"""
import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

from .client import GarminClient, GarminError
from .fetch import PROBES, fetch_range


def main() -> int:
    key = os.environ.get("GARMIN_PERSONAL_API_KEY")
    if not key:
        print("GARMIN_PERSONAL_API_KEY is not set", file=sys.stderr)
        return 1
    if sys.argv[1:] == ["probe"]:
        return probe(GarminClient(key))
    days = int(sys.argv[1]) if len(sys.argv) > 1 else 7
    end = date.today()
    start = end - timedelta(days=days - 1)
    try:
        data = fetch_range(GarminClient(key), start.isoformat(), end.isoformat())
    except GarminError as e:  # token failures stop everything
        print(e, file=sys.stderr)
        return 2
    out = Path(os.environ.get("DATA_DIR", "data")) / "garmin" / "raw" / f"{end.isoformat()}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=1))
    for name, value in data.items():
        status = value["error"] if isinstance(value, dict) and "error" in value else f"{len(json.dumps(value))} bytes"
        print(f"{name:13} {status}")
    print(f"saved {out}")
    return 0


def probe(client) -> int:
    today = date.today().isoformat()
    for name, build in PROBES.items():
        path, params = build(today)
        try:
            body = client.get_json(path, params)
            print(f"{name:20} OK  {json.dumps(body)[:300]}")
        except GarminError as e:
            print(f"{name:20} no  {e}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
