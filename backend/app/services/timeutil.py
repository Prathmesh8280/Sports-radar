"""Time helpers. Rule: store naive UTC, convert only at the edges."""
from __future__ import annotations

from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo


def utcnow() -> datetime:
    """Current time as naive UTC (the storage convention)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def to_naive_utc(dt: datetime) -> datetime:
    """Normalize any datetime to naive UTC. Naive input is assumed to already be UTC."""
    if dt.tzinfo is None:
        return dt
    return dt.astimezone(timezone.utc).replace(tzinfo=None)


def as_aware_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def local_date(dt_utc: datetime, tz: str) -> date:
    """Calendar date of a stored (naive UTC) instant in the user's time zone."""
    return as_aware_utc(dt_utc).astimezone(ZoneInfo(tz)).date()


def iso_z(dt: datetime | None) -> str | None:
    """Serialize a stored naive-UTC datetime as ISO-8601 with a Z suffix."""
    if dt is None:
        return None
    return as_aware_utc(dt).strftime("%Y-%m-%dT%H:%M:%SZ")
