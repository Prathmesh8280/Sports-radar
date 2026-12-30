"""Application settings, read from environment variables.

Secrets (API keys) only ever come from the environment or from an optional,
git-ignored `backend/.env` file. Nothing secret is stored in the code or the DB.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    """Minimal .env loader: KEY=VALUE lines; real env vars always win."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


@dataclass(frozen=True)
class FeedConfig:
    source_id: str
    name: str
    url: str
    sport: str
    attribution: str


DEFAULT_FEEDS: tuple[FeedConfig, ...] = (
    FeedConfig("rss-espn-nfl", "ESPN NFL (RSS)", "https://www.espn.com/espn/rss/nfl/news", "nfl", "Headlines from ESPN.com RSS"),
    FeedConfig("rss-espn-nba", "ESPN NBA (RSS)", "https://www.espn.com/espn/rss/nba/news", "nba", "Headlines from ESPN.com RSS"),
    FeedConfig("rss-bbc-f1", "BBC Sport F1 (RSS)", "https://feeds.bbci.co.uk/sport/formula1/rss.xml", "f1", "Headlines from BBC Sport RSS"),
    FeedConfig("rss-bbc-cricket", "BBC Sport Cricket (RSS)", "https://feeds.bbci.co.uk/sport/cricket/rss.xml", "cricket", "Headlines from BBC Sport RSS"),
    FeedConfig("rss-bbc-soccer", "BBC Sport Football (RSS)", "https://feeds.bbci.co.uk/sport/football/rss.xml", "soccer", "Headlines from BBC Sport RSS"),
    FeedConfig("rss-motorsport-motogp", "Motorsport.com MotoGP (RSS)", "https://www.motorsport.com/rss/motogp/news/", "motogp", "Headlines from Motorsport.com RSS"),
)


DEFAULT_SOCCER_LEAGUES = ("epl", "la-liga", "bundesliga", "serie-a", "ligue-1", "champions-league")
NBA_PROVIDERS = ("fixturedownload", "balldontlie")


@dataclass(frozen=True)
class Settings:
    database_url: str
    balldontlie_api_key: str | None
    http_timeout_seconds: float = 10.0  # per RSS feed; a slow feed must not stall the whole refresh
    provider_timeout_seconds: float = 120.0
    cors_origins: tuple[str, ...] = ("http://localhost:3000", "http://127.0.0.1:3000")
    feeds: tuple[FeedConfig, ...] = field(default_factory=lambda: DEFAULT_FEEDS)
    enable_news: bool = True
    # Exactly one NBA source runs, so the same game never appears twice.
    nba_provider: str = "fixturedownload"
    # TheSportsDB's public free key, published in its docs. Not a secret.
    thesportsdb_api_key: str = "123"
    soccer_leagues: tuple[str, ...] = DEFAULT_SOCCER_LEAGUES


def _csv(value: str | None, default: tuple[str, ...]) -> tuple[str, ...]:
    if not value:
        return default
    return tuple(v.strip() for v in value.split(",") if v.strip())


def load_settings() -> Settings:
    _load_dotenv(BACKEND_DIR / ".env")
    default_db = BACKEND_DIR / "data" / "sports_radar.db"
    nba = os.environ.get("SPORTS_RADAR_NBA_PROVIDER", "fixturedownload").strip().lower()
    if nba not in NBA_PROVIDERS:
        raise ValueError(f"SPORTS_RADAR_NBA_PROVIDER must be one of {NBA_PROVIDERS}, got '{nba}'")
    return Settings(
        database_url=os.environ.get("SPORTS_RADAR_DATABASE_URL", f"sqlite:///{default_db.as_posix()}"),
        balldontlie_api_key=os.environ.get("BALLDONTLIE_API_KEY", "").strip() or None,
        enable_news=os.environ.get("SPORTS_RADAR_ENABLE_NEWS", "1") != "0",
        nba_provider=nba,
        thesportsdb_api_key=os.environ.get("THESPORTSDB_API_KEY", "").strip() or "123",
        soccer_leagues=_csv(os.environ.get("SPORTS_RADAR_SOCCER_LEAGUES"), DEFAULT_SOCCER_LEAGUES),
    )
