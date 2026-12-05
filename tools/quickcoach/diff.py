"""Compare two QuickCoach snapshots and list what changed."""
from __future__ import annotations


def _key(ex: dict, seen: dict) -> tuple:
    # (section, name, nth occurrence) so repeats in one section stay distinct
    base = (ex["section"], ex["name"])
    seen[base] = seen.get(base, 0) + 1
    return base + (seen[base],)


def _index(exercises: list[dict]) -> dict:
    seen: dict = {}
    return {_key(e, seen): e for e in exercises}


def diff(old: dict | None, new: dict) -> dict:
    if old is None:
        return {"baseline": True, "changes": []}

    changes = []
    old_plans, new_plans = old["plans"], new["plans"]

    for pid, p in new_plans.items():
        if pid not in old_plans:
            changes.append({"type": "plan_added", "plan": p["title"], "status": p["status"]})
            continue
        before = old_plans[pid]
        if p["status"] == "completed" and before["status"] != "completed":
            changes.append({"type": "plan_completed", "plan": p["title"],
                            "completed_on": p["completed_on"]})

        old_ex = _index(before["exercises"])
        for key, e in _index(p["exercises"]).items():
            o = old_ex.get(key)
            if o is None:
                continue
            where = {"plan": p["title"], "section": e["section"], "exercise": e["name"]}
            if e["done"] and not o["done"]:
                changes.append({"type": "exercise_done", **where})
            for field in ("result", "last"):
                if e[field] != o[field] and e[field] is not None:
                    change = {"type": "logged", **where, "before": o[field], "after": e[field]}
                    if e.get("other"):
                        change["target"] = e["other"]
                    if e.get("sets") or e.get("reps"):
                        change["prescribed"] = f"{e.get('sets') or '?'} x {e.get('reps') or '?'}"
                    changes.append(change)

    for pid, p in old_plans.items():
        if pid not in new_plans:
            changes.append({"type": "plan_removed", "plan": p["title"]})

    return {"baseline": False, "changes": changes}
