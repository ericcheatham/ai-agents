import pytest

from tools.fitness.history import merge_summary
from tools.fitness.timeline import build_timeline
from tools.strava.store import merge_strava, parse_activities

RAW = {"activities": [
    {"id": "1", "sport_type": "Run", "start_local": "2026-12-05T10:16:37",
     "summary": {"distance": 4.5, "moving_time": 2300, "elevation_gain": 150.0, "avg_pace": 511.0,
                 "avg_cadence": 172.8, "pr_count": 2, "relative_effort": 70},
     "weather": {"temperature": 58.4, "humidity": 86}},
    {"id": "2", "sport_type": "Ride", "start_local": "2026-12-05T17:00:00",
     "summary": {"distance": 10.0, "moving_time": 3600, "elevation_gain": 0}},
], "value_units": {"distance": "miles"}}


def test_parse_keeps_fields_garmin_lacks():
    run, ride = parse_activities(RAW)
    assert run == {"id": "1", "date": "2026-12-05", "start": "10:16", "type": "Run", "mi": 4.5,
                   "moving_min": 38, "pace_s_mi": 511, "elev_ft": 150, "cadence": 173, "prs": 2,
                   "temp_f": 58, "humidity": 86}
    assert ride["temp_f"] is None and ride["pace_s_mi"] is None


def test_parse_rejects_non_imperial_units():
    with pytest.raises(ValueError):
        parse_activities({**RAW, "value_units": {"distance": "meters"}})


def test_merge_strava_keys_by_id_and_survives_garmin_merge(make_store):
    store = merge_strava(make_store(3), parse_activities(RAW))
    store = merge_strava(store, parse_activities(RAW))
    assert set(store["strava"]) == {"1", "2"}
    assert set(merge_summary(store, {"days": [], "activities": []})["strava"]) == {"1", "2"}


@pytest.mark.parametrize("garmin_start, matched", [("10:20", True), ("10:40", False), (None, False)])
def test_timeline_adds_strava_to_matching_garmin_run(garmin_start, matched):
    store = {"days": {}, "activities": {"k": {"date": "2026-12-05", "type": "running", "min": 38, "km": 7.2,
                                              "start": garmin_start}},
             "strava": {a["id"]: a for a in parse_activities(RAW)}}
    training = build_timeline(store, [], "2026-12-05", "2026-12-05")[0]["training"]
    run_lines = [t for t in training if t.startswith("running")]
    assert ("58F 86% humidity, 150ft gain, cadence 173, 2 PRs" in run_lines[0]) is matched
    strava_only = [t for t in training if t.startswith("Strava")]
    assert len(strava_only) == (1 if matched else 2)


def test_strava_only_activity_line():
    store = {"days": {}, "activities": {}, "strava": {a["id"]: a for a in parse_activities(RAW)}}
    training = build_timeline(store, [], "2026-12-05", "2026-12-05")[0]["training"]
    assert "Strava Run 4.5mi 38min pace 8:31/mi, 58F 86% humidity, 150ft gain, cadence 173, 2 PRs" in training
