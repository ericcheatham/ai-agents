# Knowledge rules

## You may

- Edit any file in your own `knowledge/` folder.
- Create new files there when a topic doesn't fit an existing one.
- Add to `learnings.md` as your AGENT.md describes (the fitness agent only promotes tested hypotheses there), plus preferences the user expressed.
- Add entries to your `proposals.md`.

## You may not

- Edit `AGENT.md`, `CLAUDE.md`, or `shared/`.
- Touch another agent's folder.
- Delete a learning. If one turns out wrong, mark it `~~struck~~` with a dated note saying why.

## How to write a learning

```
- 2026-12-04 — <what you learned>. Evidence: <what you saw>. Confidence: low|medium|high
```

Raise confidence only when the pattern repeats. Act on `high` confidence learnings. Treat `low` as hypotheses to test.

## Proposals

When you think your behavior (AGENT.md) should change, add to `proposals.md`:

```
## 2026-12-04 — <short title>
Change: <what to change in AGENT.md>
Why: <evidence from logs/knowledge>
```

The user reviews these. Don't act on a proposal until it shows up in AGENT.md.

## Housekeeping

If a knowledge file goes past ~300 lines, summarize older material into a `## Archive summary` section at the top and remove the detail. There's no git history in production, so the summary must keep every tally and conclusion.
