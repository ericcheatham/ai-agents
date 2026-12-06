"""One row per date: Garmin wellness, Garmin activities, and QuickCoach sessions side by side."""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta

from .notes import Note

WELLNESS = ("sleep_h", "sleep_score", "hrv", "hrv_status", "rhr", "stress", "bb_high", "bb_low", "steps")


def parse_qc_date(text: str | None) -> str | None:
    """'November 21st 2026 8:28 pm' -> '2026-11-21'."""
    m = re.match(r"([A-Za-z]+) (\d{1,2})(?:st|nd|rd|th)? (\d{4})", text or "")
    if not m:
        return None
    try:
        return datetime.strptime(" ".join(m.groups()), "%B %d %Y").date().isoformat()
    except ValueError:
        return None


def qc_sessions(snapshot: dict) -> list[dict]:
    out = []
    for p in snapshot.get("plans", {}).values():
        d = parse_qc_date(p.get("completed_on"))
        if p.get("status") == "completed" and d:
            ex = p.get("exercises", [])
            out.append({"date": d, "title": p.get("title"), "done": sum(1 for e in ex if e.get("done")),
                        "total": len(ex)})
    return out


KM_PER_MI = 1.609344


def _per_mile(pace_min_km: str) -> str:
    m, sec = pace_min_km.split(":")
    total = round((int(m) * 60 + int(sec)) * KM_PER_MI)
    return f"{total // 60}:{total % 60:02d}"


def _activity_line(a: dict) -> str:
    parts = [a.get("type") or "activity"]
    if a.get("km"):
        parts.append(f"{a['km'] / KM_PER_MI:.1f}mi")
    parts.append(f"{a.get('min')}min")
    if a.get("pace_min_km"):
        parts.append(f"pace {_per_mile(a['pace_min_km'])}/mi")
    if a.get("avg_hr"):
        parts.append(f"hr {a['avg_hr']}")
    if a.get("load") is not None:
        parts.append(f"load {a['load']}")
    if a.get("effect"):
        parts.append(a["effect"])
    if a.get("vo2"):
        parts.append(f"vo2 {a['vo2']}")
    return " ".join(parts)


def _strava_extra(s: dict) -> str:
    parts = []
    if s.get("temp_f") is not None:
        parts.append(f"{s['temp_f']}F" + (f" {s['humidity']}% humidity" if s.get("humidity") is not None else ""))
    if s.get("elev_ft"):
        parts.append(f"{s['elev_ft']}ft gain")
    if s.get("cadence"):
        parts.append(f"cadence {s['cadence']}")
    if s.get("prs"):
        parts.append(f"{s['prs']} PR{'' if s['prs'] == 1 else 's'}")
    return ", ".join(parts)


def _strava_line(s: dict) -> str:
    head = [f"Strava {s['type']}"]
    if s.get("mi"):
        head.append(f"{s['mi']}mi")
    if s.get("moving_min") is not None:
        head.append(f"{s['moving_min']}min")
    if s.get("pace_s_mi"):
        head.append(f"pace {s['pace_s_mi'] // 60}:{s['pace_s_mi'] % 60:02d}/mi")
    extra = _strava_extra(s)
    return " ".join(head) + (f", {extra}" if extra else "")


def _minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def _match(garmin: dict, strava: list[dict]) -> dict | None:
    # Same workout recorded twice: the watch syncs to both, so start times agree within minutes.
    if not garmin.get("start"):
        return None
    for s in strava:
        if s.get("start") and abs(_minutes(s["start"]) - _minutes(garmin["start"])) <= 15:
            return s
    return None


def _dates(start: str, end: str):
    d, last = date.fromisoformat(start), date.fromisoformat(end)
    while d <= last:
        yield d.isoformat()
        d += timedelta(days=1)


def build_timeline(store: dict, sessions: list[dict], start: str, end: str,
                   notes: list[Note] | None = None) -> list[dict]:
    rows = []
    for d in _dates(start, end):
        well = store["days"].get(d, {})
        row = {"date": d, **{k: well.get(k) for k in WELLNESS}}
        strava = [s for s in store.get("strava", {}).values() if s["date"] == d]
        row["training"] = []
        for a in (a for a in store["activities"].values() if a["date"] == d):
            s = _match(a, strava)
            extra = _strava_extra(s) if s else ""
            row["training"].append(_activity_line(a) + (f" | Strava: {extra}" if extra else ""))
            if s:
                strava.remove(s)
        row["training"] += [_strava_line(s) for s in strava]
        row["training"] += [f"QuickCoach: {s['title']} {s['done']}/{s['total']}" for s in sessions if s["date"] == d]
        row["notes"] = [f"{n.at:%H:%M} {n.text}" for n in notes or [] if n.at.date().isoformat() == d]
        rows.append(row)
    return rows
