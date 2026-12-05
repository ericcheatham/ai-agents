from tools.fitness.history import load_store, merge_summary, save_store
from tools.fitness.timeline import build_timeline, parse_qc_date, qc_sessions


def day(date, **kw):
    row = {"date": date, "sleep_h": None, "sleep_score": None, "hrv": None, "rhr": None, "stress": None}
    row.update(kw)
    return row


RUN = {"date": "2026-12-02", "type": "running", "name": "Easy", "min": 58, "km": 10.4,
       "avg_hr": 133, "max_hr": 160, "load": 86, "effect": "AEROBIC_BASE", "pace_min_km": "5:34"}


# ---- history store ------------------------------------------------------

def test_merge_adds_and_replaces_by_date():
    store = merge_summary({}, {"days": [day("2026-12-01", hrv=40)], "activities": [RUN]})
    store = merge_summary(store, {"days": [day("2026-12-01", hrv=45), day("2026-12-02", hrv=50)],
                                  "activities": [RUN]})
    assert store["days"]["2026-12-01"]["hrv"] == 45
    assert sorted(store["days"]) == ["2026-12-01", "2026-12-02"]
    assert len(store["activities"]) == 1  # same activity isn't duplicated


def test_store_roundtrip(tmp_path):
    f = tmp_path / "fitness" / "history.json"
    assert load_store(f) == {"days": {}, "activities": {}, "readiness_logged": {}}
    save_store(f, merge_summary({}, {"days": [day("2026-12-01")], "activities": []}))
    assert "2026-12-01" in load_store(f)["days"]


# ---- QuickCoach sessions ------------------------------------------------

def test_parse_qc_date():
    assert parse_qc_date("November 21st 2026 8:28 pm") == "2026-11-21"
    assert parse_qc_date("December 2nd 2026 7:01 am") == "2026-12-02"
    assert parse_qc_date("garbage") is None
    assert parse_qc_date(None) is None


def test_qc_sessions_are_completed_plans_with_dates():
    snap = {"plans": {
        "a": {"title": "WORKOUT B", "status": "completed", "completed_on": "December 2nd 2026 7:01 am",
         "exercises": [{"done": True}, {"done": True}, {"done": False}]},
        "b": {"title": "WORKOUT C", "status": "pending", "completed_on": None, "exercises": []},
    }}
    assert qc_sessions(snap) == [{"date": "2026-12-02", "title": "WORKOUT B", "done": 2, "total": 3}]


# ---- timeline -------------------------------------------------------------

def test_timeline_lines_up_sources_by_date_including_empty_days():
    store = merge_summary({}, {"days": [day("2026-12-01", hrv=38), day("2026-12-02", hrv=55)],
                               "activities": [RUN]})
    sessions = [{"date": "2026-12-02", "title": "WORKOUT B", "done": 18, "total": 18}]
    rows = build_timeline(store, sessions, "2026-12-01", "2026-12-03")
    assert [r["date"] for r in rows] == ["2026-12-01", "2026-12-02", "2026-12-03"]
    assert rows[0]["training"] == []
    assert rows[1]["hrv"] == 55
    assert rows[1]["training"] == [
        "running 6.5mi 58min pace 8:58/mi hr 133 load 86 AEROBIC_BASE",
        "QuickCoach: WORKOUT B 18/18",
    ]
    assert rows[2]["hrv"] is None and rows[2]["training"] == []


def test_timeline_activity_without_distance():
    lift = {"date": "2026-12-01", "type": "strength_training", "name": "Strength", "min": 50, "km": None,
            "avg_hr": 110, "max_hr": None, "load": 30, "effect": None, "pace_min_km": None}
    store = merge_summary({}, {"days": [], "activities": [lift]})
    assert build_timeline(store, [], "2026-12-01", "2026-12-01")[0]["training"] == [
        "strength_training 50min hr 110 load 30"]


def test_merge_keeps_logged_readiness():
    store = merge_summary({"days": {}, "activities": {}, "readiness_logged": {"2026-12-05": 46}},
                          {"days": [], "activities": []})
    assert store["readiness_logged"] == {"2026-12-05": 46}
