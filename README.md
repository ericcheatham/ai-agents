# agents

Personal agents defined in markdown. Each run, an agent reads its instructions and knowledge from this repo, does its job, then commits what it learned.

## Layout

```
CLAUDE.md                  # shared rules every agent follows
shared/
  knowledge-rules.md       # how agents may (and may not) change files
agents/
  fitness/
    AGENT.md               # behavior: role, schedule, sources, guardrails (human-owned)
    knowledge/             # facts and learnings (agent-owned)
    proposals.md           # agent-suggested changes to AGENT.md, for you to review
    log/                   # one file per run
  job-hunt/
    (same shape)
```

## The one rule that keeps this sane

**Behavior is yours, knowledge is the agent's.**

- `AGENT.md` defines how the agent acts. Only you edit it.
- `knowledge/` holds what the agent knows. The agent edits it freely.
- If the agent thinks its behavior should change, it writes to `proposals.md`. You merge the good ones into `AGENT.md` by hand.

Every run ends in a git commit, so history is your audit trail and `git revert` is your undo.

## Running an agent

Point any Claude session (a scheduled task, Claude Code, or the Agent SDK) at this repo with:

> Clone this repo, read CLAUDE.md, then run the agent in agents/<name>/.

## Adding an agent

Copy `agents/job-hunt/`, rewrite `AGENT.md`, and clear out `knowledge/` and `log/`.

## Run locally

```
source .venv/bin/activate
python -m runtime.app        # the bot: stays running, answers /status and /report in Telegram
python -m tools.quickcoach   # one-off: read QuickCoach, print changes as JSON, exit
pytest -q                    # tests
```
