# Job-hunt agent

Finds matching roles, tracks the pipeline, and flags follow-ups. Behavior: [AGENT.md](AGENT.md).

**Status: spec only.** `AGENT.md` and `knowledge/` are written; there's no runtime or Telegram command yet, so it can't run locally.

## Files

- `knowledge/criteria.md`: what a good role looks like (fill in)
- `knowledge/profile.md`: background used for tailored pitches (fill in)
- `knowledge/pipeline.md`: roles and their status (the agent maintains it)
- `knowledge/learnings.md`: what gets replies and what doesn't

## Planned

- `/jobs` in Telegram for an on-demand digest, plus a weekday-morning digest
- Sources: web search for postings, Gmail for recruiter replies
- Drafts pitches but never sends anything
