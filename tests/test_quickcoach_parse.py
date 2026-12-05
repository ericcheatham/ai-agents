from pathlib import Path

from tools.quickcoach.parse import parse_home, parse_plan

FIX = Path(__file__).parent / "fixtures" / "quickcoach"


def load(name):
    return (FIX / name).read_text()


# ---- home ---------------------------------------------------------------

def test_home_lists_next_pending_and_completed():
    home = parse_home(load("home.txt"))
    assert home["next"] == ["Stretch Session 1x a week"]
    assert home["pending"] == [
        "Tools for Self Care",
        "ARMS / CORE",
        "WORKOUT C (TOTAL BODY)",
        "WORKOUT D (TOTAL BODY)",
        "WORKOUT E (TOTAL BODY)",
    ]
    assert home["completed"][0] == {"title": "WORKOUT B (TOTAL BODY)", "date": "Nov 21, 2026"}
    assert home["completed"][-1] == {"title": "LEGS", "date": "Oct 21, 2026"}
    assert len(home["completed"]) == 6


# ---- plans --------------------------------------------------------------

def test_in_progress_plan_sections_and_counts():
    plan = parse_plan(load("plan_in_progress.txt"))
    assert plan["title"] == "WORKOUT C (TOTAL BODY)"
    assert plan["completed_on"] is None
    assert [(s["name"], s["done"], s["total"]) for s in plan["sections"]] == [
        ("WARM UP", 4, 7),
        ("BLOCK A", 0, 1),
        ("BLOCK B", 0, 3),
        ("BLOCK C", 0, 3),
        ("STRETCH", 0, 2),
    ]
    assert len(plan["exercises"]) == 16


def test_collapsed_done_exercise():
    plan = parse_plan(load("plan_in_progress.txt"))
    ex = plan["exercises"][0]
    assert ex == {
        "section": "WARM UP",
        "name": "Chest Supported Y",
        "done": True,
        "reps": None,
        "sets": None,
        "rest": None,
        "other": None,
        "result": None,
        "last": None,
    }


def test_open_exercise_with_all_fields():
    plan = parse_plan(load("plan_in_progress.txt"))
    rower = next(e for e in plan["exercises"] if e["name"] == "C2 Rower")
    assert rower == {
        "section": "BLOCK A",
        "name": "C2 Rower",
        "done": False,
        "reps": "500M",
        "sets": "5",
        "rest": "2min",
        "other": "1:50/500M PACE",
        "result": None,
        "last": "41, 38,38",
    }


def test_exercise_without_video_line():
    plan = parse_plan(load("plan_in_progress.txt"))
    step = next(e for e in plan["exercises"] if e["name"] == "DB step")
    assert step["other"] == "35lb+"
    assert step["last"] == "35"


def test_completed_plan():
    plan = parse_plan(load("plan_completed.txt"))
    assert plan["title"] == "PULL"
    assert plan["completed_on"] == "November 10th 2026 8:26 am"
    assert all(e["done"] for e in plan["exercises"])
    row = plan["exercises"][0]
    assert row["name"] == "BB bent over row"
    assert row["section"] == "Superset"
    assert row["last"] == "90,115,135,140,145,150,155,160"


def test_plan_without_sections_or_fields():
    plan = parse_plan(load("plan_no_sections.txt"))
    assert plan["sections"] == []
    names = [e["name"] for e in plan["exercises"]]
    assert names == ["Lacrosse Ball For Your Shoulders", "Foam Rolling", "Banded Shoulder Stretch"]
    assert plan["exercises"][0]["section"] is None
    assert plan["exercises"][0]["reps"] is None


def test_inline_last_value():
    plan = parse_plan(load("plan_no_sections.txt"))
    assert plan["exercises"][2]["last"] == "Untracked"


def test_zero_width_and_blank_lines_ignored():
    text = "PUSH\nPowered by QuickCoach\n\nSquat\nComplete\n​\nLast:\n100\nSkip plan"
    plan = parse_plan(text)
    assert plan["exercises"][0]["name"] == "Squat"
    assert plan["exercises"][0]["last"] == "100"
