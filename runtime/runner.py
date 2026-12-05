"""Runs the fitness agent with the Claude Agent SDK and returns its Telegram report."""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path

log = logging.getLogger("runner")
REPO = Path(__file__).resolve().parent.parent
TOOLS = ["Read", "Glob", "Grep", "Edit", "Write"]


def build_fitness_prompt(changes: dict, snapshot_path: str) -> str:
    if changes["baseline"]:
        focus = ("This is the first read, so there are no changes yet. Give a short overview instead: "
                 "what's completed recently, what's pending, and the logged numbers worth watching.")
    else:
        focus = "Analyze these changes since the last read."
    return f"""Run the fitness agent. Follow agents/fitness/AGENT.md, shared/knowledge-rules.md, and the knowledge files in agents/fitness/knowledge/.

QuickCoach has already been read for you. Do not run tools.quickcoach. {focus}

Changes since the last read:
{json.dumps(changes, indent=1)}

Full current snapshot (read it only if you need context or history): {snapshot_path}

Garmin and Strava are not connected yet. Skip those parts and mention it in one short line.

You may update files in agents/fitness/knowledge/ and write today's log in agents/fitness/log/. Do not commit or push. Do not touch anything else.

Your final message is sent to Telegram as-is: plain text, no markdown, phone-sized, using the report format in AGENT.md."""


def agent_options_kwargs(repo: str, model: str, budget_usd: float) -> dict:
    return {
        "cwd": repo,
        "model": model,
        "allowed_tools": TOOLS,
        "disallowed_tools": ["Bash", "WebFetch", "WebSearch"],
        "permission_mode": "acceptEdits",
        "max_turns": 15,
        "max_budget_usd": budget_usd,
        "setting_sources": ["project"],
    }


def report_from_result(result) -> tuple[str | None, float]:
    cost = getattr(result, "total_cost_usd", None) or 0.0
    if getattr(result, "is_error", False) or not getattr(result, "result", None):
        log.warning("agent run failed: %s", getattr(result, "subtype", "unknown"))
        return None, cost
    return result.result.strip(), cost


async def run_fitness(changes: dict, snapshot_path: str) -> tuple[str | None, float]:
    from claude_agent_sdk import ClaudeAgentOptions, ResultMessage, query

    options = ClaudeAgentOptions(**agent_options_kwargs(
        repo=str(REPO),
        model=os.environ.get("FITNESS_MODEL", "sonnet"),
        budget_usd=float(os.environ.get("FITNESS_BUDGET_USD", "0.50")),
    ))
    final = None
    async for message in query(prompt=build_fitness_prompt(changes, snapshot_path), options=options):
        if isinstance(message, ResultMessage):
            final = message
    if final is None:
        return None, 0.0
    text, cost = report_from_result(final)
    log.info("fitness agent: $%.4f, %s turns", cost, getattr(final, "num_turns", "?"))
    return text, cost


def describe_error(e: Exception) -> str:
    """Short, useful reason for Telegram. Uses ResultError's fields when present."""
    parts = [str(getattr(e, a)) for a in ("subtype", "terminal_reason", "api_error_status")
             if getattr(e, a, None)]
    parts += [str(x) for x in (getattr(e, "errors", None) or [])]
    detail = "; ".join(parts) or str(e)
    return f"{type(e).__name__}: {detail}"[:400]
