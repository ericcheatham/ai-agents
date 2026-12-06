"""Strava activities through the official MCP.

Strava only registers clients named "Claude Code", so a tiny Haiku run of the bundled
Claude Code CLI makes the one call and we read the tool result off the message stream.
"""
from __future__ import annotations

import json
import logging
import os

from runtime.runner import REPO, mcp_status

log = logging.getLogger("strava")
MCP = {"type": "http", "url": "https://mcp.strava.com/mcp"}
LIST_TOOL = "mcp__strava__list_activities"


def enabled() -> bool:
    # Off until the sign-in exists on the volume; an unauthenticated server
    # would only add a failed connection to every run.
    return os.environ.get("STRAVA_ENABLED") == "1"


def options(repo: str) -> dict:
    return {
        "cwd": repo,
        "model": "haiku",
        "allowed_tools": [LIST_TOOL],
        "disallowed_tools": ["Bash", "WebFetch", "WebSearch", "Read", "Write", "Edit", "Glob", "Grep"],
        "mcp_servers": {"strava": MCP},
        "max_turns": 3,
        "max_budget_usd": 0.05,
        "setting_sources": [],  # no CLAUDE.md or AGENT.md: this run only makes one call
    }


def prompt(start: str, end: str) -> str:
    return (f"Call {LIST_TOOL} exactly once with range_start {start}T00:00:00, range_end {end}T23:59:59, "
            "first 100, use_preferred_units true. Then reply with the single word done.")


def result_from(messages) -> dict | None:
    """The tool's JSON, taken straight from the stream so the model never retypes it."""
    blocks = [b for m in messages for b in getattr(m, "content", None) or []]
    call_ids = {b.id for b in blocks if getattr(b, "name", None) == LIST_TOOL}
    for b in blocks:
        if getattr(b, "tool_use_id", None) not in call_ids or getattr(b, "is_error", False):
            continue
        text = b.content if isinstance(b.content, str) else "".join(x.get("text", "") for x in b.content or [])
        try:
            return json.loads(text)
        except ValueError:
            log.warning("tool result wasn't JSON: %s", text[:150])
    return None


async def fetch(start: str, end: str) -> dict | None:
    from claude_agent_sdk import ClaudeAgentOptions, ResultMessage, query

    opts = ClaudeAgentOptions(**options(os.environ.get("AGENT_WORKSPACE", str(REPO))))
    messages = []
    async for message in query(prompt=prompt(start, end), options=opts):
        messages.append(message)
        if servers := mcp_status(message):
            log.info("mcp: %s", ", ".join(servers))
    cost = sum(m.total_cost_usd or 0 for m in messages if isinstance(m, ResultMessage))
    raw = result_from(messages)
    log.info("fetch: $%.4f, %s", cost, "ok" if raw is not None else "no result")
    return raw
