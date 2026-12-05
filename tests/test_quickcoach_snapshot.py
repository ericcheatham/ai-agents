import json
from pathlib import Path

from tools.quickcoach.snapshot import build_snapshot, latest_snapshot, save_snapshot

FIX = Path(__file__).parent / "fixtures" / "quickcoach"


def raw():
    return {
        "taken_at": "2026-12-05T13:00:00",
        "home": (FIX / "home.txt").read_text(),
        "plans": {
            "47aeb": (FIX / "plan_in_progress.txt").read_text(),
            "ee234": (FIX / "plan_completed.txt").read_text(),
            "2f09d": (FIX / "plan_no_sections.txt").read_text(),
        },
    }


def test_build_snapshot_sets_status_from_home():
    snap = build_snapshot(raw())
    assert snap["taken_at"] == "2026-12-05T13:00:00"
    assert snap["plans"]["47aeb"]["status"] == "pending"
    assert snap["plans"]["ee234"]["status"] == "completed"
    assert snap["plans"]["2f09d"]["status"] == "pending"
    assert snap["plans"]["47aeb"]["title"] == "WORKOUT C (TOTAL BODY)"


def test_unknown_title_gets_unknown_status():
    r = raw()
    r["plans"] = {"x": "MYSTERY\nPowered by QuickCoach\nSkip plan"}
    assert build_snapshot(r)["plans"]["x"]["status"] == "unknown"


def test_save_and_load_latest(tmp_path):
    assert latest_snapshot(tmp_path) is None
    save_snapshot(tmp_path, {"taken_at": "2026-12-01T08:00:00", "plans": {}})
    save_snapshot(tmp_path, {"taken_at": "2026-12-05T08:00:00", "plans": {"a": {}}})
    assert latest_snapshot(tmp_path)["taken_at"] == "2026-12-05T08:00:00"
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "2026-12-01T0800.json", "2026-12-05T0800.json"]
    json.loads((tmp_path / "2026-12-05T0800.json").read_text())


# ---- health check -------------------------------------------------------
from tools.quickcoach.snapshot import looks_broken


def _snap(counts):
    return {"taken_at": "t", "plans": {
        str(i): {"title": f"P{i}", "exercises": [{}] * n} for i, n in enumerate(counts)}}


def test_healthy_snapshot():
    assert not looks_broken(_snap([3, 16, 5]))


def test_one_empty_plan_is_ok():
    assert not looks_broken(_snap([3, 0, 5]))


def test_no_plans_is_broken():
    assert looks_broken(_snap([]))


def test_mostly_empty_is_broken():
    # what the first live run produced: 1 good plan, 11 still loading
    assert looks_broken(_snap([3] + [0] * 11))


def test_placeholder_title_is_broken():
    snap = _snap([3, 4])
    snap["plans"]["1"]["title"] = "Plan"
    assert looks_broken(snap)
