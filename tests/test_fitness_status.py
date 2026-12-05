import pytest

from tools.fitness.status import candidate


def signals(ratio, hrv_pct=0, est=80, flags=()):
    return {"acute_chronic": ratio, "hrv_vs_baseline_pct": hrv_pct, "flags": list(flags)}, {"score": est}


@pytest.mark.parametrize("ratio, hrv_pct, est, flags, label", [
    (1.2, -19, 48, (), "overreaching"),     # today's numbers: load up, recovery down
    (1.4, 0, 80, (), "building"),
    (1.1, 0, 80, (), "building"),
    (0.9, 0, 80, (), "maintaining"),
    (0.7, 0, 80, (), "recovering"),
    (0.7, -20, 80, (), "run-down"),         # body strained without the training to explain it
    (0.9, 0, 80, ("RHR 5+ bpm above baseline 2+ days",), "run-down"),
    (1.0, 0, 45, (), "overreaching"),
])
def test_label_grid(ratio, hrv_pct, est, flags, label):
    r, e = signals(ratio, hrv_pct, est, flags)
    assert candidate(r, e).label == label


def test_reasons_cite_the_numbers():
    r, e = signals(1.2, -19, 48)
    assert candidate(r, e).reasons == ["7-day load 1.2x the 4-week average",
                                       "HRV 19% below baseline", "readiness estimate 48"]


def test_no_label_without_load_history():
    r, e = signals(None, -19, 48)
    c = candidate(r, e)
    assert c.label is None and c.reasons == ["needs 28 days of history to judge load"]
