from tools.garmin.fetch import ENDPOINTS, fetch_range
from tools.garmin.client import GarminError


class FakeClient:
    def __init__(self, fail=()):
        self.fail, self.calls = set(fail), []

    def get_json(self, path, params=None):
        self.calls.append((path, params))
        if path in self.fail:
            raise GarminError("HTTP 404")
        return {"path": path}


def test_fetches_every_endpoint_for_the_range():
    c = FakeClient()
    out = fetch_range(c, "2026-11-29", "2026-12-05")
    assert set(out) == set(ENDPOINTS)
    paths = dict(c.calls)
    assert "/hrv-service/hrv/daily/2026-11-29/2026-12-05" in paths
    assert paths["/usersummary-service/v2/dailysummaries"] == {"startDate": "2026-11-29", "endDate": "2026-12-05"}


def test_one_failing_endpoint_does_not_stop_the_rest():
    c = FakeClient(fail={"/sleep-service/sleep/dailySleepSummariesByDate"})
    out = fetch_range(c, "2026-11-29", "2026-12-05")
    assert out["sleep"] == {"error": "HTTP 404"}
    assert out["daily"] == {"path": "/usersummary-service/v2/dailysummaries"}
