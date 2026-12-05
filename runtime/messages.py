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


MIN_PAIRS = 14  # keep in step with tools.fitness.estimate.MIN_PAIRS


def parse_tr(args: list[str], today: str) -> tuple[str, int] | str:
    """'/tr 46' or '/tr 2026-12-04 46' -> (date, score), or an error message."""
    usage = "Send your Garmin Training Readiness like /tr 46 (or /tr 2026-12-04 52 for another day)."
    if len(args) not in (1, 2):
        return usage
    day = today if len(args) == 1 else args[0]
    try:
        from datetime import date
        if date.fromisoformat(day).isoformat() > today:
            return "That date is in the future."
        score = int(args[-1])
    except ValueError:
        return usage
    if not 1 <= score <= 100:
        return "Training Readiness runs from 1 to 100."
    return day, score


def format_tr(day: str, score: int, est: dict | None, logged: int) -> str:
    lines = [f"Saved {score} for {day}."]
    if est and est.get("score") is not None:
        lines.append(f"My estimate: {est['score']} ({est['band']}, held down by {est['limiter']}), "
                     f"off by {abs(est['score'] - score)}.")
    if logged < MIN_PAIRS:
        lines.append(f"{MIN_PAIRS - logged} more days of scores and I'll calibrate the estimate to you.")
    elif est and est.get("typical_error") is not None:
        lines.append(f"Calibrated on {logged} days, typically off by {est['typical_error']}.")
    return "\n".join(lines)


def logged_value(day: str, score: int, today: str, now_hhmm: str) -> dict:
    """Readiness changes through the day, so keep the time it was read (known only for today)."""
    return {"score": score, "at": now_hhmm if day == today else None}


CONFIG_NAMES = ("ANTHROPIC_API_KEY", "GARMIN_PERSONAL_API_KEY", "QUICKCOACH_URL", "TELEGRAM_BOT_TOKEN",
                "TELEGRAM_CHAT_ID", "STRAVA_ENABLED")


def config_summary(env) -> str:
    present = sorted(n for n in CONFIG_NAMES if env.get(n))
    missing = sorted(n for n in CONFIG_NAMES if not env.get(n))
    return f"config set: {', '.join(present) or '-'}; missing: {', '.join(missing) or '-'}"


def format_progress(baseline: bool, changes: int, logged: int, context: dict | None,
                    garmin_error: str | None, strava: bool) -> str:
    """What each source returned, so the wait before the report says something."""
    values = f"{logged} logged value{'' if logged == 1 else 's'}"
    if baseline:
        qc = f"QuickCoach: first read ({values})"
    elif changes:
        qc = f"QuickCoach: {changes} change{'' if changes == 1 else 's'} ({values})"
    else:
        qc = f"QuickCoach: no changes since the last read ({values})"
    if context is None:
        garmin = f"Garmin: couldn't read today ({garmin_error})" if garmin_error else "Garmin: not connected"
    elif garmin_error:
        garmin = f"Garmin: couldn't read today ({garmin_error}); using {context['history_days']} saved days"
    else:
        last = context["timeline"][-1]["date"] if context.get("timeline") else None
        through = f" through {last[5:7]}/{last[8:10]}" if last else ""
        garmin = f"Garmin: {context['history_days']} days of history{through}"
    lines = [qc, garmin] + (["Strava: on"] if strava else []) + ["Analyzing…"]
    return "\n".join(lines)
