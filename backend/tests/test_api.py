"""API tests through FastAPI's TestClient with fake providers and a temp DB."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.db.models import DataSource
from app.main import create_app

from .conftest import FakeProvider, offline_client, simple_bundle


def make_client(settings, providers) -> TestClient:
    app = create_app(settings=settings, providers=providers, client_factory=offline_client)
    with app.state.session_factory() as s:
        for p in providers:
            if not s.get(DataSource, p.id):
                s.add(DataSource(id=p.id, name=p.id, is_mock=p.is_mock))
        s.commit()
    return TestClient(app)


def test_dashboard_empty_before_first_refresh(settings):
    client = make_client(settings, [])
    body = client.get("/api/dashboard").json()
    assert body["timezone"] == "Asia/Tokyo"
    assert body["today"] == [] and body["last_refresh"] is None


def test_refresh_then_dashboard_shows_events_with_importance(settings):
    soon = datetime.now(timezone.utc) + timedelta(days=2)
    client = make_client(settings, [FakeProvider("fake-nfl", "nfl", lambda ctx: simple_bundle("nfl", 2, start=soon))])
    run = client.post("/api/refresh").json()
    assert run["status"] == "ok"
    body = client.get("/api/dashboard").json()
    events = body["today"] + body["next_7_days"]
    assert len(events) == 2
    ev = events[0]
    assert ev["start_utc"].endswith("Z")
    assert ev["importance"]["reasons"] and "rules_version" in ev["importance"]
    assert ev["is_mock"] is False


def test_sport_filter_and_validation(settings):
    client = make_client(settings, [])
    assert client.get("/api/dashboard?sport=nfl").status_code == 200
    assert client.get("/api/dashboard?sport=curling").status_code == 400


def test_preferences_roundtrip_and_validation(settings):
    client = make_client(settings, [])
    prefs = client.get("/api/preferences").json()
    assert any(t["name"] == "Golden State Warriors" for t in prefs["favorite_teams"])  # seeded defaults
    prefs["timezone"] = "Europe/London"
    assert client.put("/api/preferences", json=prefs).json()["timezone"] == "Europe/London"
    prefs["timezone"] = "Not/AZone"
    assert client.put("/api/preferences", json=prefs).status_code == 422
