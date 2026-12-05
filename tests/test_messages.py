from runtime.messages import format_report, format_status, is_allowed


# ---- allowlist ----------------------------------------------------------

def test_only_my_chat_is_allowed():
    assert is_allowed(123, "123")
    assert not is_allowed(999, "123")


def test_nobody_allowed_when_chat_id_unset():
    assert not is_allowed(123, None)
    assert not is_allowed(123, "")


# ---- /report ------------------------------------------------------------

def test_report_baseline():
    msg = format_report({"baseline": True, "changes": []}, plan_count=12)
    assert msg == "QuickCoach: first read saved (12 plans). Changes show up from the next report."


def test_report_no_changes():
    assert format_report({"baseline": False, "changes": []}, plan_count=12) == \
        "QuickCoach: no changes since the last read."


def test_report_groups_changes():
    result = {"baseline": False, "changes": [
        {"type": "plan_completed", "plan": "PUSH", "completed_on": "December 6th 2026 8:00 am"},
        {"type": "exercise_done", "plan": "PUSH", "section": "BLOCK A", "exercise": "Bench"},
        {"type": "exercise_done", "plan": "PUSH", "section": "BLOCK A", "exercise": "Fly"},
        {"type": "logged", "plan": "PUSH", "section": "BLOCK A", "exercise": "Bench",
         "before": "45,50", "after": "50,55"},
        {"type": "plan_added", "plan": "LEGS 2", "status": "pending"},
    ]}
    assert format_report(result, plan_count=13) == "\n".join([
        "QuickCoach changes",
        "",
        "✅ Completed: PUSH (December 6th 2026 8:00 am)",
        "🏋️ Done: PUSH: Bench, Fly",
        "📝 Logged:",
        "  • Bench: 45,50 → 50,55",
        "🆕 New plan: LEGS 2",
    ])


def test_report_logged_without_previous_value():
    result = {"baseline": False, "changes": [
        {"type": "logged", "plan": "C", "section": None, "exercise": "Row",
         "before": None, "after": "38"}]}
    assert "  • Row: 38" in format_report(result, plan_count=1)


# ---- /status ------------------------------------------------------------

def test_status_without_snapshot():
    assert format_status(None) == "No QuickCoach read yet. Send /report to run one."


def test_status_with_snapshot():
    snap = {"taken_at": "2026-12-05T14:33:07", "plans": {
        "a": {"title": "Stretch", "status": "next", "exercises": []},
        "b": {"title": "C", "status": "pending", "exercises": []},
        "c": {"title": "D", "status": "pending", "exercises": []},
        "d": {"title": "PUSH", "status": "completed", "exercises": []},
    }}
    assert format_status(snap) == "\n".join([
        "Last QuickCoach read: 2026-12-05 14:33",
        "Next: Stretch",
        "Pending: 2 · Completed: 1",
    ])


def test_config_summary_names_only_never_values():
    from runtime.messages import config_summary
    s = config_summary({"TELEGRAM_BOT_TOKEN": "secret-123", "GARMIN_PERSONAL_API_KEY": "", "QUICKCOACH_URL": "x"})
    assert "secret-123" not in s
    assert s.startswith("config set: QUICKCOACH_URL, TELEGRAM_BOT_TOKEN; missing: ")
    assert "GARMIN_PERSONAL_API_KEY" in s.split("missing: ")[1]


import pytest

from runtime.messages import format_progress

ROWS = [{"date": "2026-12-04"}, {"date": "2026-12-05"}]


@pytest.mark.parametrize("kwargs, expected", [
    (dict(baseline=False, changes=0, logged=7, context={"history_days": 28, "timeline": ROWS}, garmin_error=None,
          strava=True),
     "QuickCoach: no changes since the last read (7 logged values)\n"
     "Garmin: 28 days of history through 12/05\nStrava: on\nAnalyzing…"),
    (dict(baseline=False, changes=2, logged=7, context=None, garmin_error=None, strava=False),
     "QuickCoach: 2 changes (7 logged values)\nGarmin: not connected\nAnalyzing…"),
    (dict(baseline=True, changes=0, logged=1, context={"history_days": 3, "timeline": ROWS},
          garmin_error="HTTP 500", strava=False),
     "QuickCoach: first read (1 logged value)\nGarmin: couldn't read today (HTTP 500); using 3 saved days\nAnalyzing…"),
    (dict(baseline=False, changes=0, logged=0, context=None, garmin_error="HTTP 500", strava=False),
     "QuickCoach: no changes since the last read (0 logged values)\nGarmin: couldn't read today (HTTP 500)\nAnalyzing…"),
])
def test_format_progress(kwargs, expected):
    assert format_progress(**kwargs) == expected
