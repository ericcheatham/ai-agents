import json

import pytest

from tools.garmin.client import BASE_URL, TOKEN_PATH, GarminClient, GarminError


class FakeGarmin:
    """Records requests; answers from a queue of (status, body)."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def __call__(self, method, url, headers):
        self.calls.append((method, url, headers))
        return self.responses.pop(0)


def test_token_plain_text_then_bearer_get():
    fake = FakeGarmin((200, "tok123"), (200, json.dumps([{"a": 1}])))
    c = GarminClient("KEY", send=fake)
    assert c.get_json("/sleep-service/sleep/dailySleepSummariesByDate",
                      {"startDate": "2026-12-01", "endDate": "2026-12-05"}) == [{"a": 1}]
    method, url, headers = fake.calls[0]
    assert (method, url) == ("POST", BASE_URL + TOKEN_PATH)
    assert headers["Authorization"] == "ApiKey KEY"
    method, url, headers = fake.calls[1]
    assert method == "GET"
    assert url == BASE_URL + "/sleep-service/sleep/dailySleepSummariesByDate?startDate=2026-12-01&endDate=2026-12-05"
    assert headers["Authorization"] == "Bearer tok123"


def test_token_json_body():
    fake = FakeGarmin((200, json.dumps({"access_token": "abc", "expires_in": 86400})), (200, "{}"))
    GarminClient("KEY", send=fake).get_json("/x")
    assert fake.calls[1][2]["Authorization"] == "Bearer abc"


def test_token_is_reused():
    fake = FakeGarmin((200, "t"), (200, "{}"), (200, "{}"))
    c = GarminClient("KEY", send=fake)
    c.get_json("/a")
    c.get_json("/b")
    assert [m for m, _, _ in fake.calls] == ["POST", "GET", "GET"]


def test_401_on_data_refreshes_token_once():
    fake = FakeGarmin((200, "old"), (401, ""), (200, "new"), (200, '{"ok": true}'))
    assert GarminClient("KEY", send=fake).get_json("/a") == {"ok": True}
    assert fake.calls[3][2]["Authorization"] == "Bearer new"


def test_bad_key_error_never_contains_key():
    fake = FakeGarmin((401, "denied for SECRETKEY"))
    with pytest.raises(GarminError) as e:
        GarminClient("SECRETKEY", send=fake).get_json("/a")
    assert "SECRETKEY" not in str(e.value)
    assert "key" in str(e.value).lower()


def test_other_http_error_raises():
    fake = FakeGarmin((200, "t"), (500, "boom"))
    with pytest.raises(GarminError, match="500"):
        GarminClient("KEY", send=fake).get_json("/a")


def test_empty_body_is_none():
    fake = FakeGarmin((200, "t"), (204, ""))
    assert GarminClient("KEY", send=fake).get_json("/a") is None


def test_get_error_includes_start_of_body():
    from tools.garmin.client import GarminClient, GarminError
    calls = iter([(200, '{"access_token": "t"}'), (403, "<html>Access denied by WAF " + "x" * 500)])
    c = GarminClient("key", send=lambda m, u, h: next(calls))
    try:
        c.get_json("/sleep")
        raise AssertionError("expected GarminError")
    except GarminError as e:
        assert "HTTP 403" in str(e) and "Access denied by WAF" in str(e) and len(str(e)) < 250


def test_token_error_includes_start_of_body_but_not_the_key():
    from tools.garmin.client import GarminClient, GarminError
    c = GarminClient("SECRETKEY", send=lambda m, u, h: (500, '{"message": "Internal error", "ref": "abc"}'))
    try:
        c.get_json("/sleep")
        raise AssertionError("expected GarminError")
    except GarminError as e:
        assert "HTTP 500" in str(e) and "Internal error" in str(e) and "SECRETKEY" not in str(e)
