from runtime.messages import format_tr, parse_tr


def test_parse_score_for_today():
    assert parse_tr(["46"], "2026-12-05") == ("2026-12-05", 46)


def test_parse_score_for_a_date():
    assert parse_tr(["2026-12-04", "52"], "2026-12-05") == ("2026-12-04", 52)


def test_parse_rejects_bad_input():
    for args in ([], ["abc"], ["0"], ["101"], ["2026-13-01", "50"], ["2026-12-06", "50"]):
        assert isinstance(parse_tr(args, "2026-12-05"), str), args


def test_reply_compares_with_estimate():
    est = {"score": 41, "band": "Low", "limiter": "sleep", "calibrated": False, "typical_error": None}
    msg = format_tr("2026-12-05", 46, est, logged=3)
    assert "Saved 46 for 2026-12-05" in msg
    assert "My estimate: 41 (Low, held down by sleep), off by 5" in msg
    assert "11 more days" in msg


def test_reply_without_estimate():
    assert format_tr("2026-12-05", 46, None, logged=1) .startswith("Saved 46 for 2026-12-05.")


def test_logged_value_records_time_only_for_today():
    from runtime.messages import logged_value
    assert logged_value("2026-12-05", 46, "2026-12-05", "16:02") == {"score": 46, "at": "16:02"}
    assert logged_value("2026-12-04", 52, "2026-12-05", "16:02") == {"score": 52, "at": None}


def test_morning_is_scheduled_daily_at_9_30_new_york():
    from datetime import time
    from zoneinfo import ZoneInfo

    from runtime.bot import schedule_morning

    calls = []

    class FakeQueue:
        def run_daily(self, callback, time, name):
            calls.append((time, name))

    schedule_morning(type("App", (), {"job_queue": FakeQueue()})())
    assert calls == [(time(9, 30, tzinfo=ZoneInfo("America/New_York")), "morning")]
