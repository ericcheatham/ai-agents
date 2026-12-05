from tools.quickcoach.diff import diff


def ex(name, done=False, last=None, result=None, section="BLOCK A"):
    return {"section": section, "name": name, "done": done, "reps": None, "sets": None,
            "rest": None, "other": None, "result": result, "last": last}


def plan(title, status, exercises, completed_on=None):
    return {"title": title, "status": status, "completed_on": completed_on,
            "sections": [], "exercises": exercises}


def snap(**plans):
    return {"taken_at": "2026-12-05T13:00:00", "plans": plans}


def test_first_run_is_baseline():
    new = snap(p1=plan("PUSH", "pending", [ex("Bench")]))
    assert diff(None, new) == {"baseline": True, "changes": []}


def test_no_changes():
    s = snap(p1=plan("PUSH", "pending", [ex("Bench")]))
    assert diff(s, s) == {"baseline": False, "changes": []}


def test_plan_completed():
    old = snap(p1=plan("PUSH", "pending", [ex("Bench")]))
    new = snap(p1=plan("PUSH", "completed", [ex("Bench", done=True, last="50,55")],
                       completed_on="December 6th 2026 8:00 am"))
    changes = diff(old, new)["changes"]
    assert {"type": "plan_completed", "plan": "PUSH",
            "completed_on": "December 6th 2026 8:00 am"} in changes


def test_exercise_done_and_logged():
    old = snap(p1=plan("PUSH", "pending", [ex("Bench", last="45,50")]))
    new = snap(p1=plan("PUSH", "pending", [ex("Bench", done=True, last="50,55")]))
    changes = diff(old, new)["changes"]
    assert {"type": "exercise_done", "plan": "PUSH", "section": "BLOCK A", "exercise": "Bench"} in changes
    assert {"type": "logged", "plan": "PUSH", "section": "BLOCK A", "exercise": "Bench",
            "before": "45,50", "after": "50,55"} in changes


def test_result_change_counts_as_logged():
    old = snap(p1=plan("PUSH", "pending", [ex("Bench", done=True)]))
    new = snap(p1=plan("PUSH", "pending", [ex("Bench", done=True, result="60x10")]))
    changes = diff(old, new)["changes"]
    assert changes == [{"type": "logged", "plan": "PUSH", "section": "BLOCK A", "exercise": "Bench",
                        "before": None, "after": "60x10"}]


def test_plan_added_and_removed():
    old = snap(p1=plan("PUSH", "pending", []))
    new = snap(p2=plan("PULL", "pending", []))
    changes = diff(old, new)["changes"]
    assert {"type": "plan_added", "plan": "PULL", "status": "pending"} in changes
    assert {"type": "plan_removed", "plan": "PUSH"} in changes


def test_same_exercise_name_in_two_sections_tracked_separately():
    old = snap(p1=plan("C", "pending", [ex("plank", section="WARM UP"), ex("plank", section="CORE")]))
    new = snap(p1=plan("C", "pending", [ex("plank", section="WARM UP"),
                                         ex("plank", done=True, section="CORE")]))
    changes = diff(old, new)["changes"]
    assert changes == [{"type": "exercise_done", "plan": "C", "section": "CORE", "exercise": "plank"}]
