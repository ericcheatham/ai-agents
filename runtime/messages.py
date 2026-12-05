"""Plain-text messages for Telegram. No Telegram imports, so it's easy to test."""
from __future__ import annotations


def is_allowed(chat_id: int, allowed: str | None) -> bool:
    return bool(allowed) and str(chat_id) == str(allowed).strip()


def format_report(result: dict, plan_count: int) -> str:
    if result["baseline"]:
        return f"QuickCoach: first read saved ({plan_count} plans). Changes show up from the next report."
    changes = result["changes"]
    if not changes:
        return "QuickCoach: no changes since the last read."

    lines = ["QuickCoach changes", ""]
    for c in changes:
        if c["type"] == "plan_completed":
            lines.append(f"✅ Completed: {c['plan']} ({c['completed_on']})")

    done: dict[str, list[str]] = {}
    for c in changes:
        if c["type"] == "exercise_done":
            done.setdefault(c["plan"], []).append(c["exercise"])
    for plan, names in done.items():
        lines.append(f"🏋️ Done: {plan}: {', '.join(names)}")

    logged = [c for c in changes if c["type"] == "logged"]
    if logged:
        lines.append("📝 Logged:")
        for c in logged:
            arrow = f"{c['before']} → {c['after']}" if c["before"] else c["after"]
            lines.append(f"  • {c['exercise']}: {arrow}")

    for c in changes:
        if c["type"] == "plan_added":
            lines.append(f"🆕 New plan: {c['plan']}")
        elif c["type"] == "plan_removed":
            lines.append(f"🗑️ Removed: {c['plan']}")
    return "\n".join(lines)


def format_status(snap: dict | None) -> str:
    if snap is None:
        return "No QuickCoach read yet. Send /report to run one."
    plans = list(snap["plans"].values())
    nxt = [p["title"] for p in plans if p["status"] == "next"]
    pending = sum(p["status"] == "pending" for p in plans)
    completed = sum(p["status"] == "completed" for p in plans)
    when = snap["taken_at"][:16].replace("T", " ")
    return "\n".join([
        f"Last QuickCoach read: {when}",
        f"Next: {nxt[0] if nxt else '—'}",
        f"Pending: {pending} · Completed: {completed}",
    ])
