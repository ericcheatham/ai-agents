# Fitness agent

Analyzes training and recovery. It never suggests workouts; your coach's QuickCoach program is the plan, and this agent measures how you executed it and how your body responded. Behavior: [AGENT.md](AGENT.md).

## Sources

| Source | How | Code |
|---|---|---|
| QuickCoach | headless browser reads your client page | `tools/quickcoach/` |
| Garmin | official Personal API | `tools/garmin/` |
| Your notes | anything you text the bot | `tools/fitness/notes.py` |
| Strava | official Strava MCP. Strava only registers Claude Code clients, so a Haiku run makes one `list_activities` call and code reads the result; weather, elevation, cadence and PRs are merged into the timeline. On when `STRAVA_ENABLED=1` | ~$0.01–0.02 per fetch (estimate) |
| Weather | Open-Meteo forecast for Brooklyn, morning check-in only | free |

Code lines everything up by date and computes baselines (28-day medians), load (7-day vs 4-week), a readiness estimate and a status label (`tools/fitness/`). The agent gets those numbers and doesn't recompute them.

## Architecture

```mermaid
flowchart TD
    You([You on Telegram]) -->|/report, /morning, notes, /tr| Bot
    Clock([9:30 daily job]) --> Bot

    subgraph Fly["Fly.io machine (1GB)"]
        Bot[runtime/bot.py]
        QC[tools/quickcoach<br/>headless Chromium]
        GA[tools/garmin<br/>Personal API client]
        ST[Haiku run<br/>Strava MCP list_activities]
        WX[tools/weather<br/>Open-Meteo]
        FIT[tools/fitness<br/>timeline, baselines, readiness,<br/>estimate, status candidate]
        Agent[Claude Agent SDK<br/>fitness agent]
        subgraph Vol["/data volume"]
            Data[(quickcoach snapshots<br/>history.json, notes.jsonl)]
            WS[(workspace/agents/fitness<br/>AGENT.md, knowledge/, log/)]
        end
    end

    Bot --> QC -->|diff vs last snapshot| Data
    Bot --> GA -->|7 or 28 days, merged| Data
    Bot --> ST -->|matched to Garmin by start time| Data
    Bot --> WX -->|morning only| Agent
    Data --> FIT -->|compact context, numbers computed in code| Agent
    Agent <-->|reads AGENT.md, tests and updates hypotheses| WS
    Agent -->|plain-text report or status| Bot --> You
    WS -->|hypothesis tallies| Chart[tally chart PNG] --> You

    QC -.->|reads| QCWeb[(QuickCoach website)]
    GA -.->|reads| GarminAPI[(Garmin Personal API)]
    Agent -.->|model calls| Anthropic[(Anthropic API)]
```

Code does everything deterministic: fetching, diffing, aligning by date, baselines, the readiness estimate and the candidate status label. The agent gets a compact context (about 1k tokens), adds judgment and the learning loop, and writes only to its own workspace.

## Telegram

| Message | What happens | Cost |
|---|---|---|
| 9:30 daily | morning check-in: sleep, readiness, HRV/RHR, recovery, weather; tests hypotheses | ~$0.10 (Sonnet) |
| `/morning` | the same check-in, now | ~$0.10 |
| `/report` | reads QuickCoach + Garmin + Strava, full analysis, tests hypotheses, then sends the hypothesis chart | ~$0.10 |
| any text | saved as a note; replies `Status: <label>` with why | ~$0.05–0.10 |
| `/tr 46` | logs Garmin's Training Readiness from your watch, compares with the estimate | free |
| `/status` | last QuickCoach read | free |
| `/help` | commands | free |

Status labels: overreaching, building, maintaining, recovering, run-down.

## How it learns

- `knowledge/hypotheses.md`: testable claims with a running tally. `/report` tests new days against each one.
- `knowledge/learnings.md`: hypotheses that held up (4+ supporting cases), used in later analysis.
- Readiness estimate: uncalibrated until you've logged 14 days with `/tr`, then fitted to your scores.

## Run locally

From the repo root, after the setup in the [main README](../../README.md):

```
python -m runtime.app            # start the bot; then use it from Telegram
python -m runtime.dry_run        # print the exact prompt /report would send (no network, no Claude)
python -m tools.quickcoach       # read QuickCoach once, print changes as JSON
python -m tools.garmin 7         # save 7 days of raw Garmin data, print sizes
python -m tools.garmin probe     # check which extra Garmin metrics your key can read
pytest -q                        # tests
```

`FITNESS_MODEL` (default `sonnet`) and `FITNESS_BUDGET_USD` (default `0.50`, per run) can go in `.env`.

Local data lives in `data/` (gitignored): `quickcoach/` snapshots, `garmin/raw/`, `fitness/history.json`, `fitness/notes.jsonl`.
