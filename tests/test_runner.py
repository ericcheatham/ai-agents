import json
from types import SimpleNamespace

from runtime.prompts import build_fitness_prompt
from runtime.runner import report_from_result, agent_options_kwargs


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
    assert "Garmin isn't connected" in p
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


# ---- fitness context in the prompt -------------------------------------

CTX = {
    "today": "2026-12-05", "history_days": 7, "last_quickcoach_session": None,
    "readiness_estimate": {"score": 41, "band": "Low", "limiter": "sleep", "calibrated": False, "typical_error": None},
    "baselines": {"hrv": None, "rhr": None},
    "readiness": {"date": "2026-12-05", "hrv_vs_baseline_pct": None, "flags": []},
    "timeline": [{"date": "2026-12-04", "hrv": 42, "training": ["running 9.7km 54min load 74"]},
                 {"date": "2026-12-05", "hrv": 40, "training": []}],
}


def test_prompt_includes_timeline_one_row_per_line():
    p = build_fitness_prompt(CHANGES, "x.json", context=CTX)
    assert '{"date": "2026-12-04", "hrv": 42, "training": ["running 9.7km 54min load 74"]}' in p
    assert json.dumps(CTX["readiness"]) in p
    assert "night that ended that morning" in p
    assert "not connected" not in p


def test_prompt_says_when_history_is_short():
    p = build_fitness_prompt(CHANGES, "x.json", context=CTX)
    assert "7 days of Garmin history" in p


def test_prompt_with_garmin_error_still_uses_saved_history():
    p = build_fitness_prompt(CHANGES, "x.json", context=CTX, garmin_error="Garmin refused the personal API key")
    assert "Garmin couldn't be read today (Garmin refused the personal API key)" in p
    assert '"date": "2026-12-04"' in p


def test_prompt_with_garmin_error_and_no_history():
    p = build_fitness_prompt(CHANGES, "x.json", garmin_error="boom")
    assert "Garmin couldn't be read today (boom)" in p


def test_prompt_labels_readiness_estimate_as_ours():
    p = build_fitness_prompt(CHANGES, "x.json", context=CTX)
    assert "Readiness estimate (ours, not Garmin's; uncalibrated guess)" in p
    cal = dict(CTX, readiness_estimate=dict(CTX["readiness_estimate"], calibrated=True, typical_error=6.5))
    assert "calibrated against your logged scores, typically off by 6.5" in build_fitness_prompt(CHANGES, "x.json", context=cal)


# ---- status reply to a note -------------------------------------------------

STATUS_CTX = dict(CTX, status_candidate={"label": "overreaching", "reasons": ["7-day load 1.2x the 4-week average"]})


def test_status_prompt_has_note_candidate_and_data():
    from runtime.prompts import build_status_prompt
    p = build_status_prompt("Felt okay considering I went out last night", STATUS_CTX)
    assert "Felt okay considering I went out last night" in p
    assert '"label": "overreaching"' in p
    assert "overreaching, building, maintaining, recovering, run-down" in p
    assert '"date": "2026-12-04"' in p
    assert "Status: <label>" in p
    assert "Do not update hypothesis tallies" in p
    assert "Do not commit" in p


def test_status_prompt_without_garmin():
    from runtime.prompts import build_status_prompt
    p = build_status_prompt("ran", None, garmin_error="boom")
    assert "Garmin couldn't be read today (boom)" in p


import pytest


def test_tool_calls_lists_tool_use_names():
    from runtime.runner import tool_calls
    msg = SimpleNamespace(content=[SimpleNamespace(text="hi"),
                                   SimpleNamespace(name="mcp__strava__list_activities", input={})])
    assert tool_calls(msg) == ["mcp__strava__list_activities"]


@pytest.mark.parametrize("msg, expected", [
    (SimpleNamespace(subtype="init", data={"mcp_servers": [{"name": "strava", "status": "connected"}]}),
     ["strava=connected"]),
    (SimpleNamespace(subtype="init", data={}), []),
    (SimpleNamespace(subtype="other", data={"mcp_servers": [{"name": "strava", "status": "failed"}]}), []),
])
def test_mcp_status_reads_init_message(msg, expected):
    from runtime.runner import mcp_status
    assert mcp_status(msg) == expected


STRAVA_CTX = {"history_days": 28, "baselines": {}, "readiness": {}, "readiness_estimate": None,
       "last_quickcoach_session": None,
       "timeline": [{"date": "2026-11-22", "training": []}, {"date": "2026-12-05", "training": []}]}


def test_main_run_has_no_strava():
    kw = agent_options_kwargs(repo="/r", model="sonnet", budget_usd=0.5)
    assert "mcp_servers" not in kw
    assert not [t for t in kw["allowed_tools"] if t.startswith("mcp__")]


def test_strava_fetch_options_are_minimal():
    from runtime.strava_fetch import options as strava_fetch_options
    kw = strava_fetch_options("/r")
    assert kw["model"] == "haiku"
    assert kw["allowed_tools"] == ["mcp__strava__list_activities"]
    assert kw["mcp_servers"] == {"strava": {"type": "http", "url": "https://mcp.strava.com/mcp"}}
    assert kw["setting_sources"] == []
    assert kw["max_turns"] <= 3


def test_strava_fetch_prompt_names_range():
    from runtime.strava_fetch import prompt as strava_fetch_prompt
    p = strava_fetch_prompt("2026-11-22", "2026-12-05")
    assert "2026-11-22T00:00:00" in p and "2026-12-05T23:59:59" in p and "use_preferred_units" in p


LIST_RESULT = '{"activities": [], "value_units": {"distance": "miles"}}'


@pytest.mark.parametrize("content", [LIST_RESULT, [{"type": "text", "text": LIST_RESULT}]])
def test_strava_result_reads_tool_output(content):
    from runtime.strava_fetch import result_from as strava_result
    msgs = [SimpleNamespace(content=[SimpleNamespace(id="t1", name="mcp__strava__list_activities", input={})]),
            SimpleNamespace(content=[SimpleNamespace(tool_use_id="t1", content=content, is_error=False)])]
    assert strava_result(msgs) == {"activities": [], "value_units": {"distance": "miles"}}


def test_strava_result_none_on_error_or_missing():
    from runtime.strava_fetch import result_from as strava_result
    err = [SimpleNamespace(content=[SimpleNamespace(id="t1", name="mcp__strava__list_activities", input={})]),
           SimpleNamespace(content=[SimpleNamespace(tool_use_id="t1", content="auth failed", is_error=True)])]
    assert strava_result(err) is None
    assert strava_result([]) is None


WEATHER = {"high_f": 61, "low_f": 45, "morning_7_to_9": {"temp_f": "44-46"}, "rain_from": "14:00"}


def test_morning_prompt_has_body_weather_and_shape():
    from runtime.prompts import build_morning_prompt
    p = build_morning_prompt(STRAVA_CTX, WEATHER)
    assert '"rain_from": "14:00"' in p
    assert "2026-12-05" in p  # timeline rows
    assert "Good morning" in p
    assert "sleep_h" in p  # the not-synced-yet rule names the field it checks
    assert "Do not suggest workouts" in p


def test_morning_prompt_without_weather_says_so():
    from runtime.prompts import build_morning_prompt
    p = build_morning_prompt(STRAVA_CTX, None, weather_error="timeout")
    assert "Forecast unavailable (timeout)" in p
