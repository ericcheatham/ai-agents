import pytest

from tools.fitness.chart import next_step, parse_tallies, tally_chart

MD = """<!-- Agent maintains. -->

## H1 — HRV falls 10%+ below baseline the morning after a run with load over 80
Check: ...
Tally: supported 1 (11/30 tempo load 96 -> 12/1 HRV 38), contradicted 2 (11/29 load 86 -> 48). Checked through 2026-12-05.

## H3 — HRV the morning after a run is lower than on the run-day morning
Tally: supported 5 (a; b), contradicted 2 (c). 11/26 not counted.

## H4 — no tally yet
Check: something
"""


def test_parse_tallies_reads_each_hypothesis():
    assert parse_tallies(MD) == [
        ("H1", "HRV falls 10%+ below baseline the morning after a run with load over 80", 1, 2),
        ("H3", "HRV the morning after a run is lower than on the run-day morning", 5, 2),
    ]


@pytest.mark.parametrize("s, c, expected", [
    (5, 2, "1 more supported to promote"),
    (4, 1, "ready to promote"),
    (1, 2, "5 more supported to promote"),
    (1, 3, "would be struck"),
    (0, 0, "4 more supported to promote"),
])
def test_next_step_follows_agent_md_rules(s, c, expected):
    assert next_step(s, c) == expected


def test_tally_chart_is_png():
    assert tally_chart(parse_tallies(MD))[:8] == b"\x89PNG\r\n\x1a\n"


def test_tally_chart_none_without_tallies():
    assert tally_chart([]) is None
