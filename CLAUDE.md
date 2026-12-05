# Shared agent instructions

You are running one of the agents in `agents/`. The task prompt tells you which one.

## Every run

1. Read `shared/knowledge-rules.md`.
2. Read `agents/<name>/AGENT.md`. This is your behavior. Follow it.
3. Read everything in `agents/<name>/knowledge/`.
4. Read the 3 most recent files in `agents/<name>/log/` for continuity.
5. Do the job described in AGENT.md.
6. Update `knowledge/` per the rules.
7. Write a run log to `agents/<name>/log/YYYY-MM-DD.md` (append `-2`, `-3` if one exists), unless the task prompt says not to.

Never commit or push. Your files persist in your workspace (locally the repo, in production a volume); Eric reviews them.

## Always

- Never edit any `AGENT.md`, this file, or anything in `shared/`.
- Never send, submit, apply, buy, or delete anything outside this repo unless AGENT.md explicitly allows that action.
- If a data source fails, say so in the log and continue with what you have. Don't invent data to fill the gap.
- Keep the summary you send the user short. Details go in the log.
