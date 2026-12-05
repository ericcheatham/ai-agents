from datetime import date, timedelta

import pytest

STEADY = {"hrv": 60, "rhr": 50, "sleep_h": 8.0, "sleep_score": 85, "stress": 20}


@pytest.fixture
def make_store():
    """n days of steady wellness ending at `end`, one activity per day at `load`."""
    def make(n: int, end: str = "2026-12-05", load: int = 50, **override) -> dict:
        last = date.fromisoformat(end)
        days, acts = {}, {}
        for i in range(n):
            d = (last - timedelta(days=i)).isoformat()
            days[d] = {"date": d, **STEADY, **override}
            acts[d] = {"date": d, "load": load, "start": "07:00", "min": 45}
        return {"days": days, "activities": acts, "readiness_logged": {}}
    return make
