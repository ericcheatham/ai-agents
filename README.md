# ai-agents

Personal agents that work for Eric and report over Telegram. Each agent's behavior is written in markdown; Python code collects the data and does the math, and Claude (via the Agent SDK) does the reading, judging and writing.

| Agent | Status | What it does |
|---|---|---|
| [fitness](agents/fitness/README.md) | Deployed on Fly | Reads QuickCoach, Garmin and Strava, sends a 9:30 morning check-in, analyzes training and recovery on `/report`, learns patterns, answers notes with a status |
| [job-hunt](agents/job-hunt/README.md) | Spec only | Finds roles, tracks the pipeline, sends a weekday digest |

## How it fits together

```
agents/<name>/AGENT.md      behavior: what the agent does and must not do (yours)
agents/<name>/knowledge/    what it has learned (the agent's)
agents/<name>/proposals.md  changes the agent wants to its AGENT.md, for you to review
agents/<name>/log/          one file per run
shared/knowledge-rules.md   rules every agent follows when editing files
CLAUDE.md                   shared rules loaded into every agent run

tools/      data collection and math, no LLM: quickcoach/, garmin/, strava/, weather/, fitness/
runtime/    the Telegram bot and the code that runs agents
tests/      pytest
data/       local data: snapshots, Garmin history, notes (gitignored, private)
```

**Behavior is yours, knowledge is the agent's.** Only you edit `AGENT.md`. The agent edits `knowledge/` and, if it wants to behave differently, says so in `proposals.md`. Agents never commit. Locally their edits show up in `git status`; in production they live on the Fly volume (see Deploy).

## Run locally

Needs Python 3.12+.

```
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
playwright install chromium
cp .env.example .env        # fill in what you need, see below
pytest -q
```

`.env` (gitignored):

| Variable | Needed for | Where to get it |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | the bot | @BotFather |
| `TELEGRAM_CHAT_ID` | the bot | leave empty, message the bot, it replies with your ID |
| `ANTHROPIC_API_KEY` | any agent run | console.anthropic.com |
| `QUICKCOACH_URL` | fitness | your QuickCoach client link (secret) |
| `GARMIN_PERSONAL_API_KEY` | fitness | Garmin Connect web > Settings > Personal API Key |
| `STRAVA_ENABLED` | fitness | `1` after the one-time sign-in in [docs/strava-setup.md](docs/strava-setup.md) |

Then see each agent's README for its commands. Only one copy of the bot can run per Telegram token, so stop the local bot before the deployed one starts (and vice versa).

## Deploy

One Fly.io machine (1GB, always on) runs the bot and the agents. Agents work in `/data/workspace` on a Fly volume: `AGENT.md`, `CLAUDE.md` and `shared/` are refreshed from the image on every boot; `knowledge/`, `log/` and `proposals.md` persist and are only seeded when missing. Read them with `fly ssh console` or `fly ssh sftp`.

Deploys run from GitHub Actions (`.github/workflows/deploy.yml`, manual trigger for now) or `fly deploy --remote-only`.
