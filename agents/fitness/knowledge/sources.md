# Sources and how to reach them

## Garmin
athletedata connector (also covers Garmin sleep/HRV). Request daily summaries, not activity streams.

## Strava
Strava connector. Use `list_activities` for the period and `get_activity_performance` only for key sessions.

## QuickCoach
Client link: stored as secret `QUICKCOACH_URL` (no login needed, so anyone with the link sees your plans; never commit it)

What's there (checked 2026-12-05):
- Home: Next plan, Pending plans, Completed plans.
- Each plan (`/plan/<id>`): blocks (Warm up, Block A–C, Stretch) with "X/Y completed".
- Each exercise: name, prescribed REPS / SETS / REST / OTHER (load or pace target), a Result field, a Done/Complete state, and "Last:" (previous result).

How to read it:
- No REST API. It's a Meteor app that loads data over a websocket, so plain HTTP fetches get an empty shell.
- Use a headless browser (Playwright): open the link, list plans, open each completed/changed plan, read page text.
- Read-only. Never click Complete, Done, Submit plan, Skip plan, Add Exercise, or the survey buttons.

Data quality: the agent can only analyze what's logged. Exercises marked Done with no Result give you completion but not load. Logging weights/times in Result makes progress tracking possible.

## Telegram
1. Create a bot with @BotFather → get the bot token.
2. Message the bot once, then get your chat ID from `https://api.telegram.org/bot<TOKEN>/getUpdates`.
3. Store token and chat ID as secrets in the runtime. **Never commit them here.**

## QuickCoach
Add `QUICKCOACH_URL` to the runtime secrets alongside the Telegram token.
