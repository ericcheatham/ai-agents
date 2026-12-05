import json
from types import SimpleNamespace

from runtime.runner import build_fitness_prompt, report_from_result, agent_options_kwargs


CHANGES = {"baseline": False, "changes": [
    {"type": "logged", "plan": "PUSH", "section": "A", "exercise": "Bench", "before": "45,50", "after": "50,55"}]}


def test_prompt_contains_changes_and_snapshot_path():
    p = build_fitness_prompt(CHANGES, "data/quickcoach/2026-12-05T1453.json")
    assert json.dumps(CHANGES, indent=1) in p
    assert "data/quickcoach/2026-12-05T1453.json" in p


def test_prompt_sets_boundaries():
    p = build_fitness_prompt(CHANGES, "x.json")
    assert "agents/fitness/AGENT.md" in p
    assert "Do not run tools.quickcoach" in p
    assert "Garmin and Strava are not connected yet" in p
    assert "Do not commit" in p
    assert "plain text" in p


def test_baseline_prompt_asks_for_overview():
    p = build_fitness_prompt({"baseline": True, "changes": []}, "x.json")
    assert "first read" in p


def test_report_from_successful_result():
    r = SimpleNamespace(is_error=False, result="Week of Dec 1\n✅ 3/5", total_cost_usd=0.0421)
    assert report_from_result(r) == ("Week of Dec 1\n✅ 3/5", 0.0421)


def test_report_from_error_result():
    r = SimpleNamespace(is_error=True, result=None, total_cost_usd=0.01, subtype="error_max_budget_usd")
    text, cost = report_from_result(r)
    assert text is None and cost == 0.01


def test_options_are_read_and_edit_only_with_budget():
    kw = agent_options_kwargs(repo="/repo", model="sonnet", budget_usd=0.25)
    assert kw["cwd"] == "/repo"
    assert kw["max_budget_usd"] == 0.25
    assert "Bash" not in kw["allowed_tools"]
    assert "Bash" in kw["disallowed_tools"]
    assert set(kw["allowed_tools"]) == {"Read", "Glob", "Grep", "Edit", "Write"}


def test_describe_error_includes_reason_fields():
    from runtime.runner import describe_error

    class FakeResultError(Exception):
        subtype = "error_max_budget_usd"
        terminal_reason = None
        errors = ["Reached maximum budget ($0.50)"]
        api_error_status = None

    assert describe_error(FakeResultError("x")) == \
        "FakeResultError: error_max_budget_usd; Reached maximum budget ($0.50)"


def test_describe_error_plain_exception():
    from runtime.runner import describe_error
    assert describe_error(ValueError("bad")) == "ValueError: bad"
