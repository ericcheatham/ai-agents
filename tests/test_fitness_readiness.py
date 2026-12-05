from datetime import date, timedelta

from tools.fitness.readiness import baselines, readiness


def store_of(n_days, end="2026-12-05", **values):
    """n_days of identical wellness rows ending at `end`, plus one 50-load activity per day."""
    last = date.fromisoformat(end)
    days, acts = {}, {}
    for i in range(n_days):
        d = (last - timedelta(days=i)).isoformat()
        days[d] = {"date": d, "hrv": 60, "rhr": 50, "sleep_h": 8.0, "sleep_score": 80, "stress": 25, **values}
        acts[d] = {"date": d, "load": 50}
    return {"days": days, "activities": acts}


def test_baseline_is_28_day_median_excluding_today():
    s = store_of(29)
    s["days"]["2026-12-05"]["hrv"] = 10  # today must not move the baseline
    b = baselines(s, "2026-12-05")
    assert b["hrv"] == {"median": 60, "n": 28}
    assert b["rhr"]["median"] == 50


def test_baseline_needs_a_week_of_data():
    b = baselines(store_of(5), "2026-12-05")
    assert b["hrv"] == {"median": None, "n": 4}


def test_readiness_compares_today_to_baseline():
    s = store_of(29)
    s["days"]["2026-12-05"].update(hrv=48, rhr=56, sleep_score=46)
    r = readiness(s, "2026-12-05", baselines(s, "2026-12-05"))
    assert r["sleep_score_last_night"] == 46
    assert r["hrv_vs_baseline_pct"] == -20
    assert r["rhr_vs_baseline_bpm"] == 6
    assert r["sleep_3_nights_avg_h"] == 8.0
    assert r["stress_3_days_avg"] == 25


def test_acute_chronic_load():
    s = store_of(28)
    for i in range(7):  # last 7 days doubled
        s["activities"][(date(2026, 12, 5) - timedelta(days=i)).isoformat()]["load"] = 100
    r = readiness(s, "2026-12-05", baselines(s, "2026-12-05"))
    assert r["load_7d"] == 700
    assert r["load_28d_weekly_avg"] == 437.5   # (700 + 21*50) / 4
    assert r["acute_chronic"] == 1.6


def test_flags_follow_the_thresholds_in_baselines_md():
    s = store_of(29)
    for d in ("2026-12-04", "2026-12-05"):
        s["days"][d].update(hrv=50, rhr=56)  # <85% of 60, >50+5, two days running
    for d in ("2026-12-03", "2026-12-04", "2026-12-05"):
        s["days"][d]["sleep_h"] = 5.5
    r = readiness(s, "2026-12-05", baselines(s, "2026-12-05"))
    assert r["flags"] == ["HRV below 85% of baseline 2+ days", "RHR 5+ bpm above baseline 2+ days",
                          "sleep under 6h 3+ nights"]


def test_no_flags_without_baseline():
    s = store_of(3, hrv=10, rhr=90)
    r = readiness(s, "2026-12-05", baselines(s, "2026-12-05"))
    assert r["hrv_vs_baseline_pct"] is None
    assert "HRV" not in " ".join(r["flags"])
