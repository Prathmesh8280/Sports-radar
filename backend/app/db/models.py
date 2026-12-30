"""SQLAlchemy ORM models. See docs/architecture/data-model.md for the rationale.

All datetimes are naive UTC. Provider identifiers never appear as primary keys;
they live in `ExternalRef`.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


# --- Reference -------------------------------------------------------------

class Sport(Base):
    __tablename__ = "sport"
    id: Mapped[str] = mapped_column(String(20), primary_key=True)  # our own slug: nba, nfl, f1 ...
    name: Mapped[str] = mapped_column(String(50))
    kind: Mapped[str] = mapped_column(String(20))  # team | motorsport | individual


class DataSource(Base):
    __tablename__ = "data_source"
    id: Mapped[str] = mapped_column(String(50), primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    url: Mapped[str | None] = mapped_column(String(300))
    licence: Mapped[str | None] = mapped_column(String(200))
    attribution: Mapped[str | None] = mapped_column(String(300))
    is_mock: Mapped[bool] = mapped_column(Boolean, default=False)
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_error: Mapped[str | None] = mapped_column(Text)


class ExternalRef(Base):
    """Crosswalk: (source, entity_type, external_id) -> internal id. Prevents duplicates."""

    __tablename__ = "external_ref"
    __table_args__ = (UniqueConstraint("source_id", "entity_type", "external_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[str] = mapped_column(ForeignKey("data_source.id"))
    entity_type: Mapped[str] = mapped_column(String(20))  # competition | team | athlete | event
    external_id: Mapped[str] = mapped_column(String(100))
    entity_id: Mapped[int] = mapped_column(Integer)


# --- Sports structure ------------------------------------------------------

class Competition(Base):
    __tablename__ = "competition"
    id: Mapped[int] = mapped_column(primary_key=True)
    sport_id: Mapped[str] = mapped_column(ForeignKey("sport.id"))
    name: Mapped[str] = mapped_column(String(150))
    short_name: Mapped[str | None] = mapped_column(String(50))
    kind: Mapped[str] = mapped_column(String(20), default="league")


class Season(Base):
    __tablename__ = "season"
    __table_args__ = (UniqueConstraint("competition_id", "label"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    competition_id: Mapped[int] = mapped_column(ForeignKey("competition.id"))
    label: Mapped[str] = mapped_column(String(20))


class Team(Base):
    __tablename__ = "team"
    id: Mapped[int] = mapped_column(primary_key=True)
    sport_id: Mapped[str] = mapped_column(ForeignKey("sport.id"))
    name: Mapped[str] = mapped_column(String(100))
    short_name: Mapped[str | None] = mapped_column(String(50))
    abbreviation: Mapped[str | None] = mapped_column(String(10))
    aliases: Mapped[list] = mapped_column(JSON, default=list)
    conference: Mapped[str | None] = mapped_column(String(50))
    division: Mapped[str | None] = mapped_column(String(50))


class Athlete(Base):
    __tablename__ = "athlete"
    id: Mapped[int] = mapped_column(primary_key=True)
    sport_id: Mapped[str] = mapped_column(ForeignKey("sport.id"))
    name: Mapped[str] = mapped_column(String(100))
    team_id: Mapped[int | None] = mapped_column(ForeignKey("team.id"))
    nationality: Mapped[str | None] = mapped_column(String(50))


# --- Events and results ----------------------------------------------------

class Event(Base):
    __tablename__ = "event"
    id: Mapped[int] = mapped_column(primary_key=True)
    sport_id: Mapped[str] = mapped_column(ForeignKey("sport.id"), index=True)
    competition_id: Mapped[int] = mapped_column(ForeignKey("competition.id"))
    season_id: Mapped[int | None] = mapped_column(ForeignKey("season.id"))
    name: Mapped[str] = mapped_column(String(200))
    stage: Mapped[str | None] = mapped_column(String(60))
    round_label: Mapped[str | None] = mapped_column(String(60))
    start_utc: Mapped[datetime] = mapped_column(DateTime, index=True)
    end_utc: Mapped[datetime | None] = mapped_column(DateTime)
    start_time_known: Mapped[bool] = mapped_column(Boolean, default=True)
    status: Mapped[str] = mapped_column(String(20), default="scheduled")
    venue: Mapped[str | None] = mapped_column(String(150))
    result_summary: Mapped[str | None] = mapped_column(String(300))
    extra: Mapped[dict] = mapped_column(JSON, default=dict)
    source_id: Mapped[str] = mapped_column(ForeignKey("data_source.id"))
    is_mock: Mapped[bool] = mapped_column(Boolean, default=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime)
    updated_at: Mapped[datetime] = mapped_column(DateTime)

    competition: Mapped[Competition] = relationship()
    participants: Mapped[list[EventParticipant]] = relationship(
        back_populates="event", cascade="all, delete-orphan", order_by="EventParticipant.id"
    )


class EventParticipant(Base):
    __tablename__ = "event_participant"
    __table_args__ = (UniqueConstraint("event_id", "role", "display_name"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("event.id"))
    role: Mapped[str] = mapped_column(String(20))  # home | away | entrant | side
    team_id: Mapped[int | None] = mapped_column(ForeignKey("team.id"))
    athlete_id: Mapped[int | None] = mapped_column(ForeignKey("athlete.id"))
    display_name: Mapped[str] = mapped_column(String(100))
    score: Mapped[str | None] = mapped_column(String(50))
    position: Mapped[int | None] = mapped_column(Integer)
    is_winner: Mapped[bool | None] = mapped_column(Boolean)

    event: Mapped[Event] = relationship(back_populates="participants")


class Standing(Base):
    __tablename__ = "standing"
    id: Mapped[int] = mapped_column(primary_key=True)
    competition_id: Mapped[int] = mapped_column(ForeignKey("competition.id"))
    season_id: Mapped[int | None] = mapped_column(ForeignKey("season.id"))
    group_label: Mapped[str | None] = mapped_column(String(60))
    team_id: Mapped[int | None] = mapped_column(ForeignKey("team.id"))
    athlete_id: Mapped[int | None] = mapped_column(ForeignKey("athlete.id"))
    display_name: Mapped[str] = mapped_column(String(100))
    position: Mapped[int | None] = mapped_column(Integer)
    played: Mapped[int | None] = mapped_column(Integer)
    wins: Mapped[int | None] = mapped_column(Integer)
    losses: Mapped[int | None] = mapped_column(Integer)
    draws: Mapped[int | None] = mapped_column(Integer)
    points: Mapped[float | None] = mapped_column(Float)
    is_computed: Mapped[bool] = mapped_column(Boolean, default=False)
    extra: Mapped[dict] = mapped_column(JSON, default=dict)
    source_id: Mapped[str] = mapped_column(ForeignKey("data_source.id"))
    fetched_at: Mapped[datetime] = mapped_column(DateTime)


# --- News ------------------------------------------------------------------

class NewsArticle(Base):
    __tablename__ = "news_article"
    __table_args__ = (UniqueConstraint("source_id", "guid"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[str] = mapped_column(ForeignKey("data_source.id"))
    guid: Mapped[str] = mapped_column(String(400))
    title: Mapped[str] = mapped_column(String(400))
    summary: Mapped[str | None] = mapped_column(Text)
    url: Mapped[str] = mapped_column(String(600))
    published_utc: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    sport_id: Mapped[str | None] = mapped_column(ForeignKey("sport.id"))
    categories: Mapped[list] = mapped_column(JSON, default=list)
    is_mock: Mapped[bool] = mapped_column(Boolean, default=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime)

    links: Mapped[list[NewsLink]] = relationship(cascade="all, delete-orphan")


class NewsLink(Base):
    __tablename__ = "news_link"
    __table_args__ = (UniqueConstraint("article_id", "entity_type", "entity_key"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    article_id: Mapped[int] = mapped_column(ForeignKey("news_article.id"))
    entity_type: Mapped[str] = mapped_column(String(20))  # team | athlete | competition
    entity_key: Mapped[str] = mapped_column(String(150))  # internal id or favourite name
    reason: Mapped[str] = mapped_column(String(200))


# --- User and operations ---------------------------------------------------

class UserProfile(Base):
    __tablename__ = "user_profile"
    id: Mapped[int] = mapped_column(primary_key=True)
    display_name: Mapped[str] = mapped_column(String(100), default="Me")
    preferences: Mapped[dict] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime)


class RefreshRun(Base):
    __tablename__ = "refresh_run"
    id: Mapped[int] = mapped_column(primary_key=True)
    started_at: Mapped[datetime] = mapped_column(DateTime)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(20), default="running")  # running | ok | partial | failed

    results: Mapped[list[RefreshProviderResult]] = relationship(cascade="all, delete-orphan", order_by="RefreshProviderResult.id")


class RefreshProviderResult(Base):
    __tablename__ = "refresh_provider_result"
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("refresh_run.id"))
    source_id: Mapped[str] = mapped_column(ForeignKey("data_source.id"))
    status: Mapped[str] = mapped_column(String(20))  # ok | error | skipped
    message: Mapped[str | None] = mapped_column(Text)
    items_upserted: Mapped[int] = mapped_column(Integer, default=0)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
