"""Shared test fixtures. Tests never touch the network or the real database."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

# Point the module-level app at a throwaway DB *before* app.main is imported anywhere.
_TMP = Path(tempfile.mkdtemp(prefix="sports-radar-tests-"))
os.environ["SPORTS_RADAR_DATABASE_URL"] = f"sqlite:///{(_TMP / 'import.db').as_posix()}"
os.environ.pop("BALLDONTLIE_API_KEY", None)

import httpx  # noqa: E402
import pytest  # noqa: E402

from app.config import Settings  # noqa: E402
from app.providers.base import CompetitionDTO, EventDTO, ParticipantDTO, ProviderBundle, TeamDTO  # noqa: E402


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(database_url=f"sqlite:///{(tmp_path / 'test.db').as_posix()}", balldontlie_api_key=None,
                    feeds=(), enable_news=False)


def offline_client() -> httpx.AsyncClient:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="network disabled in tests")
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


class FakeProvider:
    """A provider whose output (or failure) is controlled by the test."""

    def __init__(self, pid: str, sport: str, bundle_fn, is_mock: bool = False) -> None:
        self.id = pid
        self.sports = (sport,)
        self.is_mock = is_mock
        self.bundle_fn = bundle_fn
        self.calls = 0

    def available(self, settings):
        return True, "test"

    async def fetch(self, client, ctx):
        self.calls += 1
        return [self.bundle_fn(ctx)]


def simple_bundle(sport: str = "nfl", n: int = 2, start=None) -> ProviderBundle:
    from datetime import datetime, timedelta, timezone
    start = start or datetime.now(timezone.utc) + timedelta(days=1)
    teams = [TeamDTO(external_id=f"T{i}", name=f"Team {i}") for i in range(n + 1)]
    return ProviderBundle(
        sport=sport,
        competitions=[CompetitionDTO(external_id="c1", name="Test League")],
        teams=teams,
        events=[EventDTO(external_id=f"e{i}", competition_external_id="c1", season_label="2026",
                         name=f"Game {i}", start_utc=start + timedelta(hours=i),
                         participants=[ParticipantDTO(role="home", display_name=f"Team {i}", team_external_id=f"T{i}"),
                                       ParticipantDTO(role="away", display_name=f"Team {i+1}", team_external_id=f"T{i+1}")])
                for i in range(n)],
    )
