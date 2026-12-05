# Strava setup on Fly

Strava's MCP only registers clients named "Claude Code", so the bot reaches Strava
through the Claude Code CLI bundled with the Agent SDK. That CLI needs one browser
sign-in, done once from inside the Fly machine. The login is stored in
`CLAUDE_CONFIG_DIR=/data/claude` on the volume, so it survives deploys.

Not verified until this runs once (marked ⚠ below):
- ⚠ the copy-the-redirect-URL trick in steps 4–5 completes the sign-in on a machine with no browser
- ⚠ the bot's agent picks up the sign-in made here (same server name `strava` and same URL)
- ⚠ Claude Code renews the Strava login on its own when it expires

## 1. Deploy the code
Delete `tools/strava/spike.py` and `tools/strava/probe_register.py` (dead ends), then commit and push.
The deploy adds `CLAUDE_CONFIG_DIR`. Strava stays off until step 7.

## 2. Open a shell on the machine
```
fly ssh console -a eric-ai-agents
```

## 3. Register the server and start Claude Code
```
export CLAUDE_CONFIG_DIR=/data/claude
mkdir -p $CLAUDE_CONFIG_DIR
CLAUDE=$(python -c "import claude_agent_sdk,os;print(os.path.join(os.path.dirname(claude_agent_sdk.__file__),'_bundled','claude'))")
$CLAUDE mcp add --scope user --transport http strava https://mcp.strava.com/mcp
cd /tmp && $CLAUDE
```
If it asks whether to use the API key from the environment, say yes. Then type `/mcp`, choose `strava`, then Authenticate.
It can't open a browser, so it prints a sign-in URL.

## 4. Sign in from your Mac
Open that URL on your Mac and approve on Strava. The browser then tries to load
`http://localhost:<port>/callback?code=...` and fails, because that address is on the Fly machine.
Copy the whole URL from the address bar. The code expires within minutes.

## 5. Deliver the callback to the machine (second terminal, first one left open)
```
fly ssh console -a eric-ai-agents -C "curl -s 'PASTE_THE_CALLBACK_URL_HERE'"
```
Back in the first terminal, `/mcp` should show `strava` as connected. Then exit Claude Code.

## 6. Hand the files to the bot's user
```
chown -R 1000:1000 /data/claude
ls -la /data/claude        # expect .claude.json and .credentials.json
exit
```

## 7. Turn it on
```
fly secrets set STRAVA_ENABLED=1 -a eric-ai-agents
```
This restarts the machine. Startup logs should list STRAVA_ENABLED under "config set".

## 8. Check
Send `/report` in Telegram. A Strava-only activity, if there is one, should be cited as Strava.
If it isn't, check `fly logs` around the "fitness agent: $..." line for MCP errors.

To turn Strava off: `fly secrets unset STRAVA_ENABLED -a eric-ai-agents`.

## If step 5 fails
Claude Code may instead offer to paste the callback URL into its own prompt. Try that.
If neither works, leave Strava off. Garmin already covers runs.
