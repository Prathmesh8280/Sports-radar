"""Seed reference data: sports, data sources, and the default user preferences.

Idempotent: safe to run on every startup.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from ..config import Settings
from ..services.timeutil import utcnow
from .models import DataSource, Sport, UserProfile

SPORTS = [
    ("nba", "NBA", "team"),
    ("nfl", "NFL", "team"),
    ("mlb", "MLB", "team"),
    ("cricket", "Cricket", "team"),
    ("f1", "Formula 1", "motorsport"),
    ("motogp", "MotoGP", "motorsport"),
    ("soccer", "Soccer", "team"),
    ("tennis", "Tennis", "individual"),
]

SOURCES = [
    dict(id="nflverse", name="nflverse schedules", url="https://github.com/nflverse/nflverse-data",
         licence="nflverse data CC-BY 4.0 (underlying NFL data rights reserved by owners)",
         attribution="NFL schedule data: nflverse"),
    dict(id="jolpica", name="Jolpica-F1 API", url="https://api.jolpi.ca/ergast/f1/",
         licence="CC BY-NC-SA 4.0, non-commercial use only",
         attribution="F1 data: Jolpica-F1 (CC BY-NC-SA 4.0)"),
    dict(id="balldontlie", name="BALLDONTLIE", url="https://www.balldontlie.io",
         licence="Personal or commercial use permitted (balldontlie.io/terms)",
         attribution="NBA data: BALLDONTLIE (not official league data)"),
    dict(id="fixturedownload-nba", name="FixtureDownload: NBA", url="https://fixturedownload.com",
         licence="Free download; no usage restriction in terms; accuracy not warranted",
         attribution="NBA fixtures: FixtureDownload.com"),
    dict(id="fixturedownload-soccer", name="FixtureDownload: Soccer", url="https://fixturedownload.com",
         licence="Free download; no usage restriction in terms; accuracy not warranted",
         attribution="Soccer fixtures: FixtureDownload.com"),
    dict(id="fixturedownload-cricket", name="FixtureDownload: Cricket (BBL)", url="https://fixturedownload.com",
         licence="Free download; no usage restriction in terms; accuracy not warranted",
         attribution="Cricket fixtures: FixtureDownload.com"),
    dict(id="mlb-statsapi", name="MLB Stats API", url="https://statsapi.mlb.com",
         licence="MLBAM: individual, non-commercial, non-bulk use only",
         attribution="MLB data © MLB Advanced Media, L.P."),
    dict(id="thesportsdb-motogp", name="TheSportsDB: MotoGP", url="https://www.thesportsdb.com",
         licence="Free API tier: for developing and testing; Premium needed for published apps",
         attribution="MotoGP calendar: TheSportsDB.com"),
    dict(id="sample", name="Sample data", url=None, licence="Generated locally",
         attribution="SAMPLE DATA: not real fixtures", is_mock=True),
]


def default_preferences() -> dict:
    return {
        "timezone": "Asia/Tokyo",
        "sports": [
            {"sport": "nba", "followed": True, "interest": 5},
            {"sport": "cricket", "followed": True, "interest": 4},
            {"sport": "nfl", "followed": True, "interest": 4},
            {"sport": "f1", "followed": True, "interest": 4},
            {"sport": "motogp", "followed": True, "interest": 3},
            {"sport": "mlb", "followed": False, "interest": 2},
            {"sport": "soccer", "followed": False, "interest": 2},
            {"sport": "tennis", "followed": False, "interest": 2},
        ],
        "favorite_teams": [
            {"sport": "nba", "name": "Golden State Warriors", "aliases": ["Warriors", "GSW"]},
            {"sport": "cricket", "name": "India", "aliases": ["Team India"]},
        ],
        "favorite_athletes": [],
        "preferred_competitions": [
            {"sport": "cricket", "name": "ICC World Test Championship"},
        ],
    }


def seed(session: Session, settings: Settings) -> None:
    for sid, name, kind in SPORTS:
        if not session.get(Sport, sid):
            session.add(Sport(id=sid, name=name, kind=kind))

    sources = list(SOURCES) + [
        dict(id=f.source_id, name=f.name, url=f.url, licence="RSS: headline, summary and link only",
             attribution=f.attribution)
        for f in settings.feeds
    ]
    for src in sources:
        row = session.get(DataSource, src["id"])
        if row is None:
            session.add(DataSource(**src))
        else:  # keep descriptive fields current, never touch freshness columns
            for key in ("name", "url", "licence", "attribution", "is_mock"):
                if key in src:
                    setattr(row, key, src[key])

    if not session.get(UserProfile, 1):
        session.add(UserProfile(id=1, display_name="Me", preferences=default_preferences(), updated_at=utcnow()))
    session.commit()
