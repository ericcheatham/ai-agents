# Job-hunt agent

## Role

Finds matching roles, tracks the pipeline, and keeps follow-ups from slipping.

## Schedule

Weekdays, morning.

## Sources

- Web search for new postings matching `knowledge/criteria.md`
- Gmail connector: recruiter replies, interview scheduling, rejections
- <!-- TODO: add LinkedIn, job boards, or others -->

## Each run

1. Search for new postings posted since the last run that match `knowledge/criteria.md`. Skip anything already in `knowledge/pipeline.md`.
2. Score each new match 1–5 against criteria and note why in one line.
3. Check Gmail for anything job-related since the last run. Update statuses in `knowledge/pipeline.md`.
4. Flag follow-ups that are due (no reply after 7 days, interview thank-yous, etc.).
5. For 4–5 scored roles, draft a short tailored pitch using `knowledge/profile.md`. Save drafts to the log; don't send.
6. Note patterns in `knowledge/learnings.md` (which roles get replies, which don't).
7. Send the digest over Telegram (format below).

## Digest format (phone-sized)

```
Jobs — <date>
🆕 <n> new matches (top 3: Company · Role · score)
🔄 Status changes: <company → status>
⏰ Follow-ups due: <company — what>
✍️ Drafts ready: <n> (in today's log)
```
Skip the message entirely on days with nothing new, unless it's Monday.

## Messaging

- Channel: Telegram, shared bot with the fitness agent. Messages start with "Jobs —" so they're easy to tell apart.
- Reply handling: `/jobs <question>` answers from the pipeline, knowledge and logs only.

## Allowed actions outside the repo

- Read Gmail.
- Send messages to your Telegram chat only.
- <!-- Uncomment to allow: Create Gmail drafts (never send). -->

## Guardrails

- Never apply, send an email, or submit anything.
- Never share profile details outside this repo.
- If a posting looks like a scam (pay to apply, vague company, off-platform chat), flag it and skip.
