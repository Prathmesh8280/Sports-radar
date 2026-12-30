"""The provider contract.

A provider adapter fetches data from ONE source and returns normalized DTOs.
It never touches the database and never knows about the frontend. That is what
makes providers interchangeable: swap the adapter, keep everything else.

DTOs carry the provider's *external* identifiers. The ingest service maps them
to internal IDs through the `external_ref` crosswalk.
"""
from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal, Protocol

import httpx
from pydantic import BaseModel, Field, field_validator

from ..config import Settings
from ..services.timeutil import to_naive_utc

EventStatus = Literal["scheduled", "live", "final", "postponed", "cancelled", "tbd"]
ParticipantRole = Literal["home", "away", "entrant", "side"]


class CompetitionDTO(BaseModel):
    external_id: str
    name: str
    short_name: str | None = None
    kind: Literal["league", "tournament", "series", "championship"] = "league"


class TeamDTO(BaseModel):
    external_id: str
    name: str
    short_name: str | None = None
    abbreviation: str | None = None
    aliases: list[str] = Field(default_factory=list)
    conference: str | None = None
    division: str | None = None


class AthleteDTO(BaseModel):
    external_id: str
    name: str
    team_external_id: str | None = None
    nationality: str | None = None


class ParticipantDTO(BaseModel):
    role: ParticipantRole
    display_name: str
    team_external_id: str | None = None
    athlete_external_id: str | None = None
    score: str | None = None
    position: int | None = None
    is_winner: bool | None = None


class EventDTO(BaseModel):
    """Common core shared by every sport. Sport-specific facts go in `extra`."""

    external_id: str
    competition_external_id: str
    season_label: str | None = None
    name: str
    stage: str | None = None
    round_label: str | None = None
    start_utc: datetime
    end_utc: datetime | None = None
    start_time_known: bool = True
    status: EventStatus = "scheduled"
    venue: str | None = None
    result_summary: str | None = None
    participants: list[ParticipantDTO] = Field(default_factory=list)
    extra: dict[str, Any] = Field(default_factory=dict)

    @field_validator("start_utc", "end_utc")
    @classmethod
    def _utc(cls, v: datetime | None) -> datetime | None:
        return to_naive_utc(v) if v is not None else None


class StandingDTO(BaseModel):
    competition_external_id: str
    season_label: str | None = None
    group_label: str | None = None
    team_external_id: str | None = None
    athlete_external_id: str | None = None
    display_name: str
    position: int | None = None
    played: int | None = None
    wins: int | None = None
    losses: int | None = None
    draws: int | None = None
    points: float | None = None
    is_computed: bool = False
    extra: dict[str, Any] = Field(default_factory=dict)


class ProviderBundle(BaseModel):
    """Everything one provider returned for one sport."""

    sport: str
    competitions: list[CompetitionDTO] = Field(default_factory=list)
    teams: list[TeamDTO] = Field(default_factory=list)
    athletes: list[AthleteDTO] = Field(default_factory=list)
    events: list[EventDTO] = Field(default_factory=list)
    standings: list[StandingDTO] = Field(default_factory=list)
    # When True, standings for each (competition, season) in this bundle replace older ones.
    replace_standings: bool = True
    # Non-fatal problems (e.g. one of several competitions failed). The refresh records
    # the provider as "partial" and shows these messages in the UI.
    warnings: list[str] = Field(default_factory=list)


@dataclass
class FetchContext:
    now_utc: datetime
    settings: Settings
    # Sports with a real provider configured; the sample provider skips these.
    real_sports: frozenset[str] = frozenset()


class Provider(Protocol):
    id: str  # matches data_source.id
    sports: tuple[str, ...]
    is_mock: bool
    coverage: str  # one line shown in the UI, e.g. "Big Bash League only"

    def available(self, settings: Settings) -> tuple[bool, str]:
        """Return (usable, reason). E.g. (False, 'BALLDONTLIE_API_KEY not set')."""
        ...

    async def fetch(self, client: httpx.AsyncClient, ctx: FetchContext) -> list[ProviderBundle]:
        ...


class RateLimiter:
    """Minimum spacing between calls to one provider (simple and good enough locally)."""

    def __init__(self, min_interval_seconds: float) -> None:
        self.min_interval = min_interval_seconds
        self._last = 0.0

    async def wait(self) -> None:
        delay = self.min_interval - (time.monotonic() - self._last)
        if delay > 0:
            await asyncio.sleep(delay)
        self._last = time.monotonic()


class ProviderError(RuntimeError):
    """Raised by adapters for expected failures (bad status, unparseable payload)."""
