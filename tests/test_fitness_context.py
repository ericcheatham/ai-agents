from tools.fitness.context import build_context
from tools.fitness.history import merge_summary


def test_context_has_timeline_baselines_and_readiness():
    store = merge_summary({}, {"days": [{"date": "2026-12-05", "hrv": 42}], "activities": []})
    snap = {"plans": {"x": {"title": "PULL", "status": "completed", "completed_on": "December 3rd 2026 8:00 am",
                       "exercises": [{"done": True}]}}}
    ctx = build_context(snap, store, "2026-12-05", days=3)
    assert ctx["today"] == "2026-12-05"
    assert ctx["history_days"] == 1
    assert [r["date"] for r in ctx["timeline"]] == ["2026-12-03", "2026-12-04", "2026-12-05"]
    assert ctx["timeline"][0]["training"] == ["QuickCoach: PULL 1/1"]
    assert ctx["baselines"]["hrv"] is None
    assert ctx["readiness"]["date"] == "2026-12-05"


def test_context_mentions_last_quickcoach_session_outside_window():
    snap = {"plans": {"x": {"title": "WORKOUT B", "status": "completed", "completed_on": "November 21st 2026 8:28 pm",
                       "exercises": []}}}
    ctx = build_context(snap, {"days": {}, "activities": {}}, "2026-12-05", days=3)
    assert ctx["last_quickcoach_session"] == {"date": "2026-11-21", "title": "WORKOUT B"}


def test_empty_days_before_history_starts_are_dropped():
    store = merge_summary({}, {"days": [{"date": "2026-12-05", "hrv": 42}], "activities": []})
    ctx = build_context({"plans": {}}, store, "2026-12-05", days=5)
    assert [r["date"] for r in ctx["timeline"]] == ["2026-12-05"]


def test_context_carries_notes_and_status_candidate(make_store):
    from datetime import datetime

    from tools.fitness.notes import Note
    ctx = build_context({"plans": {}}, make_store(29), "2026-12-05", days=2,
                        notes=[Note(at=datetime(2026, 12, 5, 16, 13), text="Felt okay")])
    assert ctx["timeline"][-1]["notes"] == ["16:13 Felt okay"]
    assert ctx["status_candidate"] == {"label": "maintaining", "reasons": ["7-day load 1.0x the 4-week average"]}
