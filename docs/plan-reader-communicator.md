> **Historical.** This was the first plan. It's out of date: there's no worker split, no MCP, and Garmin uses the Personal API. Current setup: `README.md` and `agents/fitness/README.md`.

# Plan: QuickCoach reader + Telegram communicator

## Goal

One always-on process on a small server that:
1. **Reads** QuickCoach (plus Garmin and Strava) on a schedule and turns it into compact, structured data.
2. **Communicates** over Telegram: it pushes the weekly report and alerts, and answers your questions.

The agents' behavior stays in `agents/*/AGENT.md`. This plan covers only the runtime around them.

## Architecture

```
            ┌──────────────── server (one container) ────────────────┐
 Telegram ◄─┤ bot.py ──► runner.py ──► Claude Agent SDK               │
   (you)  ──►  (long poll)   │            │  reads CLAUDE.md, AGENT.md, knowledge/
            │                │            │  tools: quickcoach (MCP), Garmin, Strava
 cron ─────►│ scheduler.py ──┘            ▼
            │                        git commit + push (knowledge/, log/)
            │ tools/quickcoach ── Playwright ──► app.quickcoach.fit
            └─────────────────────────────────────────────────────────┘
```

- **Language:** Python. Playwright, python-telegram-bot and the Agent SDK all have first-class Python support.
- **Single process:** the bot, the scheduler (APScheduler) and the runner run in one asyncio app. There's no queue or DB server, and SQLite holds chat state.
- **Durability:** git history plus idempotent runs. If a run fails, the next one picks up the same changes, so DBOS isn't needed.

## Part 1: QuickCoach reader

### What it does
Opens the client link headlessly, collects every plan and exercise, saves a JSON snapshot, and computes what changed since the last snapshot. **The agent reads only the diff**, which keeps token cost low.

### Data model
```
Snapshot { taken_at, plans: [Plan] }
Plan     { id, title, status: next|pending|completed, blocks: [Block] }
Block    { name, completed, total, exercises: [Exercise] }
Exercise { name, done, prescribed: {reps, sets, rest, other}, result, last }
```
Diff output: plans that changed status, exercises newly done, and results entered or changed.

### Approach: spike first (about 1 hour)
The app is Meteor, so its data arrives over a websocket (DDP). There are two ways to read it:

| Option | How | Pros | Cons |
|---|---|---|---|
| **A. DDP frames** | Listen to websocket `added`/`changed` messages | Structured JSON, survives UI redesigns | Undocumented collection shapes |
| **B. DOM** | Read rendered text and elements per plan | What you see is what you get | Breaks if the layout changes |

The spike captures both on your laptop. Pick A if the frames contain exercises and results, otherwise B.

### Read-only guarantee (enforced, not just promised)
- Navigate to plan URLs by their `href`. Never click anything.
- Use `page.route_web_socket` to **drop every outgoing DDP `method` message** (the writes) and allow only `sub` and `connect`. Even a bug can't tap "Done" or "Submit plan."

### Health checks
- If a run parses 0 plans or 0 exercises, treat it as a layout change: alert on Telegram and don't overwrite the last good snapshot.
- Validate snapshots with pydantic.
- Test against a saved page fixture (`tests/fixtures/`).

### Interface
- CLI: `python -m tools.quickcoach snapshot` and `... diff --since last`
- Then wrap it as a local **MCP server** with tools `quickcoach_snapshot` and `quickcoach_changes`, so the Agent SDK, Claude Code and anything else can use it the same way.
- Snapshots go in `data/quickcoach/YYYY-MM-DD.json`, committed so history is diffable. The repo must be private.

## Part 2: Telegram communicator

### Setup
1. Create the bot with @BotFather and store its token as `TELEGRAM_BOT_TOKEN`.
2. Message the bot once, read your chat ID from `getUpdates`, and store it as `TELEGRAM_CHAT_ID`.
3. Use **long polling**, so there's no public URL, webhook or TLS to manage.

### Security
- **Allowlist your chat ID.** Telegram bots are public, so anyone can message yours. Drop every update from any other chat without replying.
- Never echo secrets, and keep the QuickCoach link out of messages.

### Outbound (scheduled)
| When | What |
|---|---|
| Sun 7pm | Fitness weekly report (format in `agents/fitness/AGENT.md`) |
| Daily 7am | Fitness threshold check: sends a message only if something crosses `baselines.md` |
| Weekdays 8am | Job-hunt digest |

### Inbound (you ask, it answers)
- `/fitness <q>`, `/jobs <q>`: route to that agent. Plain text goes to the last-used agent.
- `/report`: run the weekly report now.
- `/status`: last run time per agent, source health, token spend this week.
- `/new`: clear conversation memory.
- Memory: the last 10 turns per agent, kept in SQLite.
- Send the "typing…" indicator while working, and split replies over Telegram's 4096-character limit.
- Use HTML parse mode (simpler escaping than MarkdownV2).

### Cost controls
- Q&A runs on a smaller model with `max_turns` capped. The weekly report runs on a bigger model.
- A daily token budget lives in config. If it's exceeded, the bot replies "budget hit, try tomorrow" instead of running.
- Each run logs its token use to the agent's `log/` file.

## Repo layout (additions)
```
runtime/
  app.py          # starts bot + scheduler
  bot.py          # Telegram handlers, chat allowlist
  scheduler.py    # cron jobs
  runner.py       # builds the Agent SDK call for an agent, commits results
  config.py       # env + budgets
tools/
  quickcoach/     # reader, diff, MCP server
tests/
data/quickcoach/
Dockerfile        # FROM mcr.microsoft.com/playwright/python
.env.example      # names only, no values
```

## Secrets (server env, never in git)
`ANTHROPIC_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `QUICKCOACH_URL`, a GitHub deploy key (write access to this repo only), and the Garmin and Strava credentials (see the open questions).

## Milestones
1. **Reader spike** on the laptop: choose DDP or DOM.
2. **Reader CLI:** snapshot, diff, read-only guard, tests.
3. **Bot skeleton:** allowlist, `/status`, echo. Run locally.
4. **Runner:** `/report` runs the fitness agent end to end on QuickCoach data only.
5. **Scheduler and git:** scheduled runs that commit and push.
6. **Deploy:** Fly.io, with the bot machine always on and the worker machine started per run (see open question 2).
   - **Claude API auth on Fly: Workload Identity Federation, not a key.** Locally, use `ANTHROPIC_API_KEY` in `.env`.
     1. In the Console, use Workload identity → Connect workload: register issuer `oidc.fly.io/<org>`, create a service account, and add a rule matching `sub` = `<org>:eric-ai-agents:*` and `aud` = `https://api.anthropic.com`.
     2. Set these on Fly (identifiers, not secrets): `ANTHROPIC_FEDERATION_RULE_ID`, `ANTHROPIC_ORGANIZATION_ID`, `ANTHROPIC_SERVICE_ACCOUNT_ID`, `ANTHROPIC_IDENTITY_TOKEN_FILE=/tmp/anthropic-oidc`.
     3. Before each agent run, the worker writes a fresh token from `POST /v1/tokens/oidc` on `/.fly/api` (with `aud=https://api.anthropic.com`) to that file.
     4. Never set `ANTHROPIC_API_KEY` on Fly. It takes precedence over federation.
7. **Add Garmin and Strava** (after open question 1 is settled).
8. **Job-hunt agent** on the same runtime.

Each step works on its own, so you get value from step 4 onward.

## Open questions
1. **Garmin and Strava outside claude.ai.** The athletedata and Strava connectors authenticate through claude.ai. The Agent SDK on your server needs its own access, through those MCP servers' own sign-in if they offer it, or through the Strava API and a Garmin library directly. Check this before milestone 7.
2. **Hosting:** **Fly.io Free plan** ($5 of usage each month, card required). The design splits into two machines so it fits under $5:
   - **bot**: shared-cpu-1x, 256MB, always on (about $2.19/mo). Handles Telegram long polling, the scheduler and SQLite on a 1GB volume ($0.15).
   - **worker**: shared-cpu-2x, 2GB, normally stopped. The bot starts it through the Machines API for each agent run (Agent SDK + Playwright), and it stops itself when done. At roughly 3 runs/day × 5 min it costs about $0.15/mo, plus around $0.30 for its stopped root filesystem.
   - Estimated total is about $3/mo, which the free allowance covers. Anything over $5 rolls into pay-as-you-go automatically, so set a spend alert.
   - Use one bot instance only (`min_machines_running=1`, `auto_stop_machines="off"` for bot). The worker has no services and is started and stopped explicitly.
   - Fallback: Railway Hobby (about $5–10/mo) as a single container.
3. **Python or TypeScript:** this plan assumes Python.
