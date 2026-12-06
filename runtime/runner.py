"""Runs the fitness agent with the Claude Agent SDK and returns its Telegram report."""
from __future__ import annotations

import logging
import os
from pathlib import Path

log = logging.getLogger("runner")
REPO = Path(__file__).resolve().parent.parent
TOOLS = ["Read", "Glob", "Grep", "Edit", "Write"]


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


async def run_agent(prompt: str) -> tuple[str | None, float]:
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


def describe_error(e: Exception) -> str:
    """Short, useful reason for Telegram. Uses ResultError's fields when present."""
    parts = [str(getattr(e, a)) for a in ("subtype", "terminal_reason", "api_error_status")
             if getattr(e, a, None)]
    parts += [str(x) for x in (getattr(e, "errors", None) or [])]
    detail = "; ".join(parts) or str(e)
    return f"{type(e).__name__}: {detail}"[:400]
