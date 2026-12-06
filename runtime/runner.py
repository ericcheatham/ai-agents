"""Runs the fitness agent with the Claude Agent SDK and returns its Telegram report."""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path

log = logging.getLogger("runner")
REPO = Path(__file__).resolve().parent.parent
TOOLS = ["Read", "Glob", "Grep", "Edit", "Write"]
# Strava only registers clients named "Claude Code", so a tiny Haiku run of the bundled
# Claude Code CLI makes the call and our code reads the tool result off the message stream.
STRAVA_MCP = {"type": "http", "url": "https://mcp.strava.com/mcp"}
STRAVA_LIST = "mcp__strava__list_activities"

def _estimate_line(est: dict | None) -> str:
    if not est or est.get("score") is None:
        return "Readiness estimate: not enough data yet."
    how = (f"calibrated against your logged scores, typically off by {est['typical_error']}" if est.get("calibrated")
           else "uncalibrated guess")
    return f"Readiness estimate (ours, not Garmin's; {how}): {json.dumps(est)}"


def _body_section(context: dict | None, garmin_error: str | None) -> str:
    failed = f"Garmin couldn't be read today ({garmin_error}). Say so in one short line. " if garmin_error else ""
    if context is None:
        return failed or "Garmin isn't connected. Analyze QuickCoach only and mention it in one short line."
    timeline = "\n".join(json.dumps(r) for r in context["timeline"])
    short = (f"Only {context['history_days']} days of Garmin history so far, so baselines are empty until 7 days "
             "exist and 4-week load until 28. Say what can't be judged yet instead of guessing. "
             if context["history_days"] < 28 else "")
    return f"""{failed}{short}Body and training, computed in code from Garmin, Strava and QuickCoach. Use these numbers; don't recompute them.

Dates: sleep, HRV and resting HR on a date are for the night that ended that morning, so training on day D shows up in day D+1's row. Garmin's own Training Readiness score isn't available on its Personal API; the readiness block uses the same inputs.

Baselines (28-day medians, today excluded): {json.dumps(context["baselines"])}
Readiness today: {json.dumps(context["readiness"])}
{_estimate_line(context.get("readiness_estimate"))}
Last QuickCoach session: {json.dumps(context["last_quickcoach_session"])}

Timeline, one row per day (training: Garmin activities, with Strava's weather, elevation, cadence and PRs after "| Strava:" when both recorded it; Strava-only activities; completed QuickCoach sessions. notes: what Eric texted that day):
{timeline}"""


def build_fitness_prompt(changes: dict, snapshot_path: str, context: dict | None = None,
                         garmin_error: str | None = None) -> str:
    if changes["baseline"]:
        focus = ("This is the first read, so there are no changes yet. Give a short overview instead: "
                 "what's completed recently, what's pending, and the logged numbers worth watching.")
    else:
        focus = "Analyze these changes since the last read."
    sources = _body_section(context, garmin_error)
    return f"""Run the fitness agent. Follow agents/fitness/AGENT.md, shared/knowledge-rules.md, and the knowledge files in agents/fitness/knowledge/.

QuickCoach has already been read for you. Do not run tools.quickcoach. {focus}

Changes since the last read:
{json.dumps(changes, indent=1)}

Full current snapshot (read it only if you need context or history): {snapshot_path}

{sources}

You may update files in agents/fitness/knowledge/ and write today's log in agents/fitness/log/. Do not commit or push. Do not touch anything else.

Your final message is sent to Telegram as-is: plain text, no markdown, phone-sized, using the report format in AGENT.md."""


def build_status_prompt(note: str, context: dict | None, garmin_error: str | None = None) -> str:
    cand = json.dumps(context["status_candidate"]) if context else "none (no Garmin data)"
    return f"""Run the fitness agent in status mode. Follow agents/fitness/AGENT.md ("Notes and status"), shared/knowledge-rules.md, and the knowledge files in agents/fitness/knowledge/.

Eric just sent this note. It's saved and also appears in today's timeline row:
{note}

Status candidate from code: {cand}
Labels: overreaching, building, maintaining, recovering, run-down. Keep the candidate unless the note or the timeline gives a concrete reason to change it; if you change it, say why in one line.

{_body_section(context, garmin_error)}

Do not update hypothesis tallies; /report does that. You may add one hypothesis to agents/fitness/knowledge/hypotheses.md if the note suggests one that the timeline can test. Do not write a log file. Do not commit or push. Do not touch anything else.

Your final message is sent to Telegram as-is, plain text, no markdown:
Status: <label>
then 2-3 short lines on why, citing numbers from the inputs and the note."""


def build_morning_prompt(context: dict | None, weather: dict | None, garmin_error: str | None = None,
                         weather_error: str | None = None) -> str:
    sky = (f"Weather today (Open-Meteo forecast for Brooklyn, computed in code): {json.dumps(weather)}"
           if weather else f"Forecast unavailable ({weather_error or 'unknown'}). Say so in one short line.")
    return f"""Run the fitness agent's 7:00 morning check-in. Follow agents/fitness/AGENT.md, shared/knowledge-rules.md, and the knowledge files in agents/fitness/knowledge/.

Garmin, Strava (when connected) and the forecast were pulled for you just now. QuickCoach was not read; the last session below comes from the saved snapshot.

If today's row has no sleep_h, last night hasn't synced from the watch yet: say that in one line and make no claims about last night's sleep, HRV or resting HR.

{_body_section(context, garmin_error)}

{sky}

If the new day tests an open hypothesis, update its tally in agents/fitness/knowledge/hypotheses.md under the Learning rules in AGENT.md. Do not write a log file. Do not commit or push. Do not touch anything else. Do not suggest workouts; describe the body and the day.

Your final message is sent to Telegram as-is: plain text, no markdown, phone-sized, in this shape:
Good morning. Pulled last night's sleep, today's readiness and the weather.
Sleep: hours, score, and how it compares with the 3-night average.
Readiness: the estimate, its band and its limiting factor.
Body: HRV and resting HR against baseline, plus HRV status.
Recovery: what recent training is still costing, from the timeline.
Weather: the 7-9am window for a run, the high and low, and when rain is likely.
Learning: only if a tally changed this morning, one line per change."""


async def run_morning(context: dict | None, weather: dict | None, garmin_error: str | None = None,
                      weather_error: str | None = None) -> tuple[str | None, float]:
    return await _run_agent(build_morning_prompt(context, weather, garmin_error, weather_error))


def agent_options_kwargs(repo: str, model: str, budget_usd: float) -> dict:
    return {
        "cwd": repo,
        "model": model,
        "allowed_tools": TOOLS,
        "disallowed_tools": ["Bash", "WebFetch", "WebSearch"],
        "permission_mode": "acceptEdits",
        "max_turns": 20,
        "max_budget_usd": budget_usd,
        "setting_sources": ["project"],
    }


def strava_fetch_options(repo: str) -> dict:
    return {
        "cwd": repo,
        "model": "haiku",
        "allowed_tools": [STRAVA_LIST],
        "disallowed_tools": ["Bash", "WebFetch", "WebSearch", "Read", "Write", "Edit", "Glob", "Grep"],
        "mcp_servers": {"strava": STRAVA_MCP},
        "max_turns": 3,
        "max_budget_usd": 0.05,
        "setting_sources": [],  # no CLAUDE.md or AGENT.md: this run only makes one call
    }


def strava_fetch_prompt(start: str, end: str) -> str:
    return (f"Call {STRAVA_LIST} exactly once with range_start {start}T00:00:00, range_end {end}T23:59:59, "
            "first 100, use_preferred_units true. Then reply with the single word done.")


def strava_result(messages) -> dict | None:
    ids = {b.id for m in messages for b in getattr(m, "content", None) or []
           if getattr(b, "name", None) == STRAVA_LIST and hasattr(b, "id")}
    for m in messages:
        for b in getattr(m, "content", None) or []:
            if getattr(b, "tool_use_id", None) in ids and not getattr(b, "is_error", False):
                c = b.content
                text = c if isinstance(c, str) else "".join(x.get("text", "") for x in c or [])
                try:
                    return json.loads(text)
                except ValueError:
                    log.warning("strava: tool result wasn't JSON: %s", text[:150])
    return None


async def fetch_strava(start: str, end: str) -> dict | None:
    from claude_agent_sdk import ClaudeAgentOptions, query

    messages = []
    options = ClaudeAgentOptions(**strava_fetch_options(os.environ.get("AGENT_WORKSPACE", str(REPO))))
    async for message in query(prompt=strava_fetch_prompt(start, end), options=options):
        messages.append(message)
        if servers := mcp_status(message):
            log.info("strava fetch mcp: %s", ", ".join(servers))
    cost = next((getattr(m, "total_cost_usd", 0) or 0 for m in messages if hasattr(m, "total_cost_usd")), 0)
    raw = strava_result(messages)
    log.info("strava fetch: $%.4f, %s", cost, "ok" if raw is not None else "no result")
    return raw


def report_from_result(result) -> tuple[str | None, float]:
    cost = getattr(result, "total_cost_usd", None) or 0.0
    if getattr(result, "is_error", False) or not getattr(result, "result", None):
        log.warning("agent run failed: %s", getattr(result, "subtype", "unknown"))
        return None, cost
    return result.result.strip(), cost


def tool_calls(message) -> list[str]:
    return [b.name for b in getattr(message, "content", None) or [] if hasattr(b, "name") and hasattr(b, "input")]


def mcp_status(message) -> list[str]:
    # The init message is the only place a failed or unauthenticated MCP server shows up;
    # the agent otherwise just runs without its tools.
    if getattr(message, "subtype", None) != "init":
        return []
    return [f"{s.get('name')}={s.get('status')}" for s in (getattr(message, "data", None) or {}).get("mcp_servers", [])]


def strava_enabled() -> bool:
    # Off until the Strava sign-in exists on the volume; an unauthenticated server
    # would only add a failed connection to every run.
    return os.environ.get("STRAVA_ENABLED") == "1"


async def _run_agent(prompt: str) -> tuple[str | None, float]:
    from claude_agent_sdk import ClaudeAgentOptions, ResultMessage, query

    options = ClaudeAgentOptions(**agent_options_kwargs(
        repo=os.environ.get("AGENT_WORKSPACE", str(REPO)),
        model=os.environ.get("FITNESS_MODEL", "sonnet"),
        budget_usd=float(os.environ.get("FITNESS_BUDGET_USD", "0.50")),
    ))
    final = None
    tools: list[str] = []
    async for message in query(prompt=prompt, options=options):
        if isinstance(message, ResultMessage):
            final = message
        if servers := mcp_status(message):
            log.info("mcp: %s", ", ".join(servers))
        tools += tool_calls(message)
    log.info("agent tools: %s", ", ".join(tools) or "-")
    if final is None:
        return None, 0.0
    text, cost = report_from_result(final)
    log.info("fitness agent: $%.4f, %s turns", cost, getattr(final, "num_turns", "?"))
    return text, cost


async def run_fitness(changes: dict, snapshot_path: str, context: dict | None = None,
                      garmin_error: str | None = None) -> tuple[str | None, float]:
    return await _run_agent(build_fitness_prompt(changes, snapshot_path, context=context, garmin_error=garmin_error))


async def run_status(note: str, context: dict | None, garmin_error: str | None = None) -> tuple[str | None, float]:
    return await _run_agent(build_status_prompt(note, context, garmin_error))


def describe_error(e: Exception) -> str:
    """Short, useful reason for Telegram. Uses ResultError's fields when present."""
    parts = [str(getattr(e, a)) for a in ("subtype", "terminal_reason", "api_error_status")
             if getattr(e, a, None)]
    parts += [str(x) for x in (getattr(e, "errors", None) or [])]
    detail = "; ".join(parts) or str(e)
    return f"{type(e).__name__}: {detail}"[:400]
