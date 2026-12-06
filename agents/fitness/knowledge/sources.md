# Sources and how to reach them

The code reads every source; this file is background for interpreting the data.

## Garmin
Official Garmin Personal API (`tools/garmin`): daily summaries, sleep, HRV and the activity list. Not available on it: Training Readiness, training status, endurance/hill score, race predictions. `tools/fitness/estimate.py` approximates readiness from the published inputs.

## QuickCoach
Client link: stored as secret `QUICKCOACH_URL` (no login needed, so anyone with the link sees your plans; never commit it).

What's there (checked 2026-12-05):
- Home: Next plan, Pending plans, Completed plans.
- Each plan (`/plan/<id>`): blocks (Warm up, Block A–C, Stretch) with "X/Y completed".
- Each exercise: name, prescribed REPS / SETS / REST / OTHER (load or pace target), a Result field, a Done/Complete state, and "Last:" (the latest logged result).

How it's read: no API; it's a Meteor app, so `tools/quickcoach` uses headless Chromium, opens each plan and reads the page text. Read-only: it never clicks Complete, Done, Submit plan, Skip plan, Add Exercise, or the survey buttons.

Data quality: you can only analyze what's logged. Exercises marked Done with no result give completion but not load.

## Notes
Free text Eric sends the bot, saved with date and time, shown in the timeline row for that day.

## Strava
Official Strava MCP (https://mcp.strava.com/mcp), read-only, needs a Strava subscription. Strava only registers clients named "Claude Code", so a small Haiku run of the bundled Claude Code CLI calls list_activities and code reads the result; the sign-in is in CLAUDE_CONFIG_DIR on the volume. Garmin stays the source of record. On runs both recorded, the timeline adds Strava's weather, elevation gain, cadence and PR count; Strava-only activities get their own line. Personal use only.
