"""User preferences: a validated JSON document stored on the user_profile row.

Favourites are stored by name + aliases (not internal IDs) so they work before a
provider has loaded the team, and survive swapping providers.
"""
from __future__ import annotations

from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy.orm import Session

from ..db.models import UserProfile
from .timeutil import utcnow

SportSlug = Literal["nba", "nfl", "mlb", "cricket", "f1", "motogp", "soccer", "tennis"]
USER_ID = 1  # single implicit user in v0.1


class SportPref(BaseModel):
    sport: SportSlug
    followed: bool = True
    interest: int = Field(3, ge=1, le=5)


class FavoriteTeam(BaseModel):
    sport: SportSlug
    name: str = Field(min_length=1, max_length=100)
    aliases: list[str] = Field(default_factory=list)


class FavoriteAthlete(BaseModel):
    sport: SportSlug
    name: str = Field(min_length=1, max_length=100)
    aliases: list[str] = Field(default_factory=list)


class PreferredCompetition(BaseModel):
    sport: SportSlug
    name: str = Field(min_length=1, max_length=150)


class Preferences(BaseModel):
    timezone: str = "Asia/Tokyo"
    sports: list[SportPref] = Field(default_factory=list)
    favorite_teams: list[FavoriteTeam] = Field(default_factory=list)
    favorite_athletes: list[FavoriteAthlete] = Field(default_factory=list)
    preferred_competitions: list[PreferredCompetition] = Field(default_factory=list)

    @field_validator("timezone")
    @classmethod
    def _valid_tz(cls, v: str) -> str:
        try:
            ZoneInfo(v)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError(f"Unknown time zone: {v}") from exc
        return v

    @model_validator(mode="after")
    def _unique_sports(self) -> Preferences:
        seen = [s.sport for s in self.sports]
        if len(seen) != len(set(seen)):
            raise ValueError("Each sport may appear only once in 'sports'")
        return self

    # --- helpers used by the engines ----------------------------------------
    def sport_pref(self, sport: str) -> SportPref | None:
        return next((s for s in self.sports if s.sport == sport), None)

    def followed_sports(self) -> list[str]:
        return [s.sport for s in self.sports if s.followed]


def load_preferences(session: Session) -> Preferences:
    row = session.get(UserProfile, USER_ID)
    return Preferences.model_validate(row.preferences if row else {})


def save_preferences(session: Session, prefs: Preferences) -> Preferences:
    row = session.get(UserProfile, USER_ID)
    if row is None:
        row = UserProfile(id=USER_ID, display_name="Me", preferences={}, updated_at=utcnow())
        session.add(row)
    row.preferences = prefs.model_dump()
    row.updated_at = utcnow()
    session.commit()
    return prefs
