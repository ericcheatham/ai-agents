from datetime import date, timedelta

from tools.fitness.estimate import band, combine, estimate, fit, recovery_hours_left

STEADY = {"hrv": 60, "rhr": 50, "sleep_h": 8.0, "sleep_score": 85, "stress": 20}


def store_of(n, end="2026-12-05", load=50, **override):
    last = date.fromisoformat(end)
    days, acts = {}, {}
    for i in range(n):
        d = (last - timedelta(days=i)).isoformat()
        days[d] = {"date": d, **STEADY, **override}
        acts[d] = {"date": d, "load": load, "start": "07:00", "min": 45}
    return {"days": days, "activities": acts}


def test_band_matches_garmin_labels():
    assert [band(s) for s in (97, 80, 60, 30, 10)] == ["Prime", "High", "Moderate", "Low", "Poor"]


def test_combine_is_pulled_down_by_the_worst_factor():
    out = combine({"sleep": 40, "hrv": 100, "stress": 100}, k=0.5)
    assert out["limiter"] == "sleep"
    assert out["score"] == round(0.5 * 80 + 0.5 * 40)  # half weighted mean, half minimum
    assert combine({"sleep": 40, "hrv": 100, "stress": 100}, k=0)["score"] == 80


def test_combine_skips_missing_factors():
    assert combine({"sleep": 70, "hrv": None}, k=0.5)["score"] == 70


def test_recovery_hours_left_decays_from_last_hard_session():
    s = {"days": {}, "activities": {"a": {"date": "2026-12-04", "start": "18:00", "min": 60, "load": 100}}}
    # load 100 -> ~40h of recovery; ended 19:00 the day before; readiness is read at 07:00 -> 12h elapsed
    assert recovery_hours_left(s, "2026-12-05") == 28
    assert recovery_hours_left({"days": {}, "activities": {}}, "2026-12-05") == 0


def test_estimate_steady_week_is_high_and_explained():
    s = store_of(29)
    e = estimate(s, "2026-12-05")
    assert e["score"] >= 75
    assert set(e["factors"]) == {"sleep", "sleep_history", "hrv", "stress_history", "acute_load", "recovery"}
    assert e["calibrated"] is False


def test_estimate_bad_night_lowers_score_and_names_sleep():
    s = store_of(29)
    s["days"]["2026-12-05"]["sleep_score"] = 30
    e = estimate(s, "2026-12-05")
    assert e["limiter"] == "sleep" and e["score"] < estimate(store_of(29), "2026-12-05")["score"]


def test_fit_needs_enough_pairs():
    assert fit(store_of(29), {"2026-12-05": 70}) is None


def test_fit_finds_parameters_that_reduce_error():
    s = store_of(40)
    actual = {}
    for i in range(20):  # actual Garmin scores track the sleep score closely
        d = (date(2026, 12, 5) - timedelta(days=i)).isoformat()
        s["days"][d]["sleep_score"] = 40 + i * 2
        actual[d] = 40 + i * 2
    model = fit(s, actual)
    assert model["n"] == 20
    assert model["mae"] <= model["mae_default"]
    assert estimate(s, "2026-12-05", model)["calibrated"] is True


def test_recovery_counts_todays_workout_when_logged_later():
    s = {"days": {}, "activities": {"a": {"date": "2026-12-05", "start": "10:16", "min": 38, "load": 82}}}
    assert recovery_hours_left(s, "2026-12-05") == 0               # morning: run hasn't happened
    assert recovery_hours_left(s, "2026-12-05", at="16:02") == 28  # 32.8h needed, ~5h elapsed


def test_estimate_at_a_time_and_fit_use_logged_times():
    s = store_of(40)
    actual = {}
    for i in range(20):
        d = (date(2026, 12, 5) - timedelta(days=i)).isoformat()
        actual[d] = {"score": 80, "at": "07:00"} if i % 2 else 80  # both stored forms
    assert fit(s, actual)["n"] == 20
    assert estimate(s, "2026-12-05", at="07:30")["factors"]["recovery"] == 100
