"""Turn QuickCoach page text (body innerText) into plain dicts."""
from __future__ import annotations

import re

PROGRESS = re.compile(r"^(\d+)/(\d+) completed$")
FIELDS = {"REPS": "reps", "SETS": "sets", "REST": "rest", "OTHER": "other"}
END = {"Add Exercise", "Submit plan", "Skip plan", "Back to home"}
STATUS = {"Complete", "Done"}


def _lines(text: str) -> list[str]:
    out = []
    for line in text.splitlines():
        line = line.replace("​", "").strip()
        if line:
            out.append(line)
    return out


def _value(v: str) -> str | None:
    return None if v in ("", "-") else v


def parse_home(text: str) -> dict:
    lines = _lines(text)
    home = {"next": [], "pending": [], "completed": []}
    section = None
    i = 0
    while i < len(lines):
        line = lines[i]
        if line == "NEXT PLAN":
            section = "next"
        elif line == "PENDING PLANS":
            section = "pending"
        elif line == "COMPLETED PLANS":
            section = "completed"
        elif line in ("Previous", "Next"):
            section = None
        elif section == "next" and line != "UP NEXT":
            home["next"].append(line)
        elif section == "pending":
            home["pending"].append(line)
        elif section == "completed" and i + 1 < len(lines):
            home["completed"].append({"title": line, "date": lines[i + 1]})
            i += 3  # title, date, "Done"
            continue
        i += 1
    return home


def _is_exercise_start(lines: list[str], i: int) -> bool:
    nxt = lines[i + 1] if i + 1 < len(lines) else ""
    return nxt in STATUS or nxt.startswith("Result:")


def parse_plan(text: str) -> dict:
    lines = _lines(text)
    plan = {"title": lines[0], "completed_on": None, "sections": [], "exercises": []}
    section = None
    i = 1
    while i < len(lines):
        line = lines[i]
        nxt = lines[i + 1] if i + 1 < len(lines) else ""

        if line in END:
            break
        if line == "Powered by QuickCoach":
            i += 1
        elif line == "Plan completed on":
            plan["completed_on"] = nxt
            i += 2
        elif PROGRESS.match(nxt):
            done, total = map(int, PROGRESS.match(nxt).groups())
            section = line
            plan["sections"].append({"name": line, "done": done, "total": total})
            i += 2
        elif _is_exercise_start(lines, i):
            ex, i = _parse_exercise(lines, i, section)
            plan["exercises"].append(ex)
        else:
            i += 1  # unknown line: skip rather than fail
    return plan


def _parse_exercise(lines: list[str], i: int, section: str | None) -> tuple[dict, int]:
    ex = {"section": section, "name": lines[i], "done": False, "reps": None, "sets": None,
          "rest": None, "other": None, "result": None, "last": None}
    j = i + 1
    while j < len(lines):
        tok = lines[j]
        if tok == "Done":
            ex["done"] = True
            j += 1
        elif tok == "Complete":
            j += 1
        elif tok.startswith("Result:"):
            ex["result"] = _value(tok[len("Result:"):].strip())
            j += 1
        elif tok in FIELDS and j + 1 < len(lines):
            ex[FIELDS[tok]] = _value(lines[j + 1])
            j += 2
        elif tok == "Video":
            j += 1
        elif tok.startswith("Last:"):
            inline = tok[len("Last:"):].strip()
            if inline:
                ex["last"] = _value(inline)
                j += 1
            else:
                ex["last"] = _value(lines[j + 1]) if j + 1 < len(lines) else None
                j += 2
            break
        else:
            break  # next exercise / section / end
    return ex, j
