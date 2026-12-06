"""python -m runtime.dry_run  ->  print the exact prompt the fitness agent would get. No network, no Claude call.

Uses the last two QuickCoach snapshots and data/fitness/history.json (or, before the bot has built that,
every saved raw Garmin file).
"""
import json
import os
import sys
from datetime import date
from pathlib import Path

from tools.fitness.context import build_context
from tools.fitness.history import load_store, merge_summary
from tools.garmin.summary import summarize
from tools.quickcoach.diff import diff

from .prompts import build_fitness_prompt


def main() -> int:
    data = Path(os.environ.get("DATA_DIR", "data"))
    snaps = sorted((data / "quickcoach").glob("*.json"))
    if not snaps:
        print("No QuickCoach snapshots yet. Send /report once.", file=sys.stderr)
        return 1
    new = json.loads(snaps[-1].read_text())
    changes = diff(json.loads(snaps[-2].read_text()), new) if len(snaps) > 1 else {"baseline": True, "changes": []}
    store = load_store(data / "fitness" / "history.json")
    if not store["days"]:
        for raw in sorted((data / "garmin" / "raw").glob("*.json")):
            store = merge_summary(store, summarize(json.loads(raw.read_text())))
    today = sys.argv[1] if len(sys.argv) > 1 else date.today().isoformat()
    context = build_context(new, store, today) if store["days"] else None
    prompt = build_fitness_prompt(changes, str(snaps[-1]), context=context)
    print(prompt)
    print(f"\n--- {len(prompt)} chars, about {len(prompt) // 4} tokens before the agent reads any files", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
