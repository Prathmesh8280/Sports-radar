"""API response models (the contract the frontend relies on)."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from ..services.importance import Assessment


class SourceOut(BaseModel):
    id: str
    name: str
    attribution: str | None
    licence: str | None
    url: str | None
    is_mock: bool
    last_success_at: str | None
    last_error: str | None


class ParticipantOut(BaseModel):
    name: str
    role: str
    score: str | None
    position: int | None
    is_winner: bool | None


class EventOut(BaseModel):
    id: int
    sport: str
    sport_name: str
    competition: str
    name: str
    stage: str | None
    round_label: str | None
    start_utc: str
    end_utc: str | None
    start_time_known: bool
    local_date: str
    status: str
    venue: str | None
    result_summary: str | None
    participants: list[ParticipantOut]
    is_mock: bool
    source_id: str
    fetched_at: str | None
    importance: Assessment
    extra: dict[str, Any]


class NewsOut(BaseModel):
    id: int
    title: str
    summary: str | None
    url: str
    published_utc: str | None
    sport: str | None
    source_id: str
    source_name: str
    attribution: str | None
    categories: list[str]
    relevance: str  # favourite | followed
    matched: list[str]
    is_mock: bool


class ProviderResultOut(BaseModel):
    source_id: str
    source_name: str
    status: str
    message: str | None
    items_upserted: int
    duration_ms: int


class RefreshRunOut(BaseModel):
    id: int
    started_at: str
    finished_at: str | None
    status: str
    results: list[ProviderResultOut]


class SportOut(BaseModel):
    id: str
    name: str
    kind: str
    followed: bool
    interest: int
    data_mode: str  # real | sample | none
    provider_note: str


class DashboardOut(BaseModel):
    generated_at: str
    timezone: str
    today_local: str
    sport_filter: str | None
    sports: list[SportOut]
    today: list[EventOut]
    next_7_days: list[EventOut]
    later: list[EventOut]
    recent_results: list[EventOut]
    must_watch: list[EventOut]
    news: list[NewsOut]
    sources: list[SourceOut]
    last_refresh: RefreshRunOut | None
    refresh_running: bool
