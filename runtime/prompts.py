"""The text each agent run is given. Numbers arrive pre-computed; the agent only interprets them."""
from __future__ import annotations

import json


def _estimate_line(est: dict | None) -> str:
    if not est or est.get("score") is None:
        return "Readiness estimate: not enough data yet."
    how = (f"calibrated against your logged scores, typically off by {est['typical_error']}" if est.get("calibrated")
           else "uncalibrated guess")
    return f"Readiness estimate (ours, not Garmin's; {how}): {json.dumps(est)}"


def _body_section(context: dict | None, garmin_error: str | None) -> str:
    failed = f"Garmin couldn't be read today ({garmin_error}). Say so in one short line. " if garmin_error else ""
    if context is None:
        return failed or "Garmin isn't connected. Analyze QuickCoach only and mention it in one short line."
    timeline = "\n".join(json.dumps(r) for r in context["timeline"])
    short = (f"Only {context['history_days']} days of Garmin history so far, so baselines are empty until 7 days "
             "exist and 4-week load until 28. Say what can't be judged yet instead of guessing. "
             if context["history_days"] < 28 else "")
    return f"""{failed}{short}Body and training, computed in code from Garmin, Strava and QuickCoach. Use these numbers; don't recompute them.

Dates: sleep, HRV and resting HR on a date are for the night that ended that morning, so training on day D shows up in day D+1's row. Garmin's own Training Readiness score isn't available on its Personal API; the readiness block uses the same inputs.

Baselines (28-day medians, today excluded): {json.dumps(context["baselines"])}
Readiness today: {json.dumps(context["readiness"])}
{_estimate_line(context.get("readiness_estimate"))}
Last QuickCoach session: {json.dumps(context["last_quickcoach_session"])}

Timeline, one row per day (training: Garmin activities, with Strava's weather, elevation, cadence and PRs after "| Strava:" when both recorded it; Strava-only activities; completed QuickCoach sessions. notes: what Eric texted that day):
{timeline}"""


def build_fitness_prompt(changes: dict, snapshot_path: str, context: dict | None = None,
                         garmin_error: str | None = None) -> str:
    if changes["baseline"]:
        focus = ("This is the first read, so there are no changes yet. Give a short overview instead: "
                 "what's completed recently, what's pending, and the logged numbers worth watching.")
    else:
        focus = "Analyze these changes since the last read."
    sources = _body_section(context, garmin_error)
    return f"""Run the fitness agent. Follow agents/fitness/AGENT.md, shared/knowledge-rules.md, and the knowledge files in agents/fitness/knowledge/.

QuickCoach has already been read for you. Do not run tools.quickcoach. {focus}

Changes since the last read:
{json.dumps(changes, indent=1)}

Full current snapshot (read it only if you need context or history): {snapshot_path}

{sources}

You may update files in agents/fitness/knowledge/ and write today's log in agents/fitness/log/. Do not commit or push. Do not touch anything else.

Your final message is sent to Telegram as-is: plain text, no markdown, phone-sized, using the report format in AGENT.md."""


def build_status_prompt(note: str, context: dict | None, garmin_error: str | None = None) -> str:
    cand = json.dumps(context["status_candidate"]) if context else "none (no Garmin data)"
    return f"""Run the fitness agent in status mode. Follow agents/fitness/AGENT.md ("Notes and status"), shared/knowledge-rules.md, and the knowledge files in agents/fitness/knowledge/.

Eric just sent this note. It's saved and also appears in today's timeline row:
{note}

Status candidate from code: {cand}
Labels: overreaching, building, maintaining, recovering, run-down. Keep the candidate unless the note or the timeline gives a concrete reason to change it; if you change it, say why in one line.

{_body_section(context, garmin_error)}

Do not update hypothesis tallies; /report does that. You may add one hypothesis to agents/fitness/knowledge/hypotheses.md if the note suggests one that the timeline can test. Do not write a log file. Do not commit or push. Do not touch anything else.

Your final message is sent to Telegram as-is, plain text, no markdown:
Status: <label>
then 2-3 short lines on why, citing numbers from the inputs and the note."""


def build_morning_prompt(context: dict | None, weather: dict | None, garmin_error: str | None = None,
                         weather_error: str | None = None) -> str:
    sky = (f"Weather today (Open-Meteo forecast for Brooklyn, computed in code): {json.dumps(weather)}"
           if weather else f"Forecast unavailable ({weather_error or 'unknown'}). Say so in one short line.")
    return f"""Run the fitness agent's morning check-in. Follow agents/fitness/AGENT.md, shared/knowledge-rules.md, and the knowledge files in agents/fitness/knowledge/.

Garmin, Strava (when connected) and the forecast were pulled for you just now. QuickCoach was not read; the last session below comes from the saved snapshot.

If today's row has no sleep_h, last night hasn't synced from the watch yet: say that in one line and make no claims about last night's sleep, HRV or resting HR.

{_body_section(context, garmin_error)}

{sky}

If the new day tests an open hypothesis, update its tally in agents/fitness/knowledge/hypotheses.md under the Learning rules in AGENT.md. Do not write a log file. Do not commit or push. Do not touch anything else. Do not suggest workouts; describe the body and the day.

Your final message is sent to Telegram as-is: plain text, no markdown, phone-sized, in this shape:
Good morning. Pulled last night's sleep, today's readiness and the weather.
Sleep: hours, score, and how it compares with the 3-night average.
Readiness: the estimate, its band and its limiting factor.
Body: HRV and resting HR against baseline, plus HRV status.
Recovery: what recent training is still costing, from the timeline.
Weather: the 7-9am window for a run, the high and low, and when rain is likely.
Learning: only if a tally changed this morning, one line per change."""
