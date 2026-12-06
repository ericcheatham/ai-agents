import json
from pathlib import Path

from tools.garmin.summary import summarize

RAW = json.loads((Path(__file__).parent / "fixtures" / "garmin" / "raw_week.json").read_text())


def test_one_row_per_day_with_key_metrics():
    s = summarize(RAW)
    assert [d["date"] for d in s["days"]] == ["2026-11-29", "2026-11-30"]
    assert s["days"][0] == {
        "date": "2026-11-29",
        "sleep_h": 8.0, "sleep_score": 85, "deep_h": 1.5, "rem_h": 1.7,
        "hrv": 62, "hrv_status": "BALANCED",
        "rhr": 50, "stress": 28, "bb_high": 95, "bb_low": 20,
        "steps": 12000, "intensity_min": 50,
    }


def test_missing_fields_are_none_not_errors():
    day = summarize(RAW)["days"][1]
    assert day["deep_h"] is None and day["rem_h"] is None
    assert day["sleep_h"] == 6.0 and day["hrv"] == 48


def test_activities_are_compact_and_drop_personal_fields():
    acts = summarize(RAW)["activities"]
    assert acts[0] == {
        "date": "2026-11-29", "type": "strength_training", "name": "Strength",
        "min": 50, "km": None, "avg_hr": 110, "max_hr": None,
        "load": 30, "effect": None, "pace_min_km": None, "start": "07:00", "vo2": None,
    }
    run = acts[1]
    assert run["km"] == 8.0 and run["min"] == 40 and run["load"] == 90
    assert run["effect"] == "TEMPO" and run["pace_min_km"] == "5:00" and run["vo2"] == 52
    assert "ownerFullName" not in run and "startLatitude" not in run


def test_hrv_baseline_kept_once():
    assert summarize(RAW)["hrv_baseline"] == {"low": 50, "high": 66}


def test_failed_endpoint_is_reported_not_fatal():
    raw = dict(RAW, sleep={"error": "Garmin GET /sleep failed (HTTP 500)."})
    s = summarize(raw)
    assert s["missing"] == ["sleep"]
    assert s["days"][0]["sleep_h"] is None
    assert s["days"][0]["hrv"] == 62


def test_totals():
    t = summarize(RAW)["totals"]
    assert t == {"activities": 2, "minutes": 90, "km": 8.0, "load": 120}


def test_errors_and_empty_responses_are_reported_separately():
    raw = dict(RAW, sleep={"error": "Garmin GET /sleep failed (HTTP 403): blocked"}, hrv=None)
    s = summarize(raw)
    assert s["missing"] == ["sleep", "hrv"]
    assert s["errors"] == {"sleep": "Garmin GET /sleep failed (HTTP 403): blocked", "hrv": "empty response"}


def test_records_without_calendar_date_are_skipped():
    # Seen at 7:00: an unfinished record has calendarDate null, which broke sorting the dates.
    from tools.garmin.summary import summarize
    raw = {"daily": {"data": [{"calendarDate": "2026-12-05"}, {"calendarDate": None}]},
           "sleep": [{"calendarDate": None, "sleepTimeSeconds": 100}, {"calendarDate": "2026-12-06"}],
           "hrv": {"hrvSummaries": [{"calendarDate": None}]}, "activities": []}
    assert [d["date"] for d in summarize(raw)["days"]] == ["2026-12-05", "2026-12-06"]
