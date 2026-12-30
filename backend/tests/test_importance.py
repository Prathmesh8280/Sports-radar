"""Importance engine: cross-sport fairness, explanations, honest limitations."""
from __future__ import annotations

from datetime import datetime

from app.db.models import Competition, Event, EventParticipant, Standing
from app.services.importance import Context, assess
from app.services.preferences import Preferences


def prefs(**overrides) -> Preferences:
    base = dict(
        timezone="Asia/Tokyo",
        sports=[{"sport": s, "followed": True, "interest": 3} for s in ("nfl", "mlb", "nba", "f1", "cricket")],
        favorite_teams=[{"sport": "nfl", "name": "Kansas City Chiefs"},
                        {"sport": "mlb", "name": "Los Angeles Dodgers"},
                        {"sport": "nba", "name": "Golden State Warriors", "aliases": ["Warriors"]}],
    )
    base.update(overrides)
    return Preferences.model_validate(base)


def make_event(sport: str, names: list[str], stage: str = "Regular season", extra: dict | None = None,
               comp_name: str = "League", competition_id: int = 1, season_id: int = 1, is_mock: bool = False) -> Event:
    e = Event(sport_id=sport, name=" v ".join(names), stage=stage, start_utc=datetime(2027, 1, 10), status="scheduled",
              extra=extra or {}, source_id="test", is_mock=is_mock, competition_id=competition_id, season_id=season_id)
    e.competition = Competition(id=competition_id, sport_id=sport, name=comp_name)
    e.participants = [EventParticipant(role="side", display_name=n) for n in names]
    return e


def test_nfl_playoff_with_favourite_beats_mlb_regular_with_favourite():
    p, ctx = prefs(), Context()
    mlb = assess(make_event("mlb", ["Los Angeles Dodgers", "San Diego Padres"]), p, ctx)
    nfl = assess(make_event("nfl", ["Kansas City Chiefs", "Buffalo Bills"], stage="Wild Card",
                            extra={"game_type": "WC"}), p, ctx)
    assert mlb.personal == nfl.personal  # same personal connection...
    assert nfl.significance > mlb.significance  # ...very different sporting stakes
    assert nfl.total > mlb.total
    assert nfl.level == "must-watch" and mlb.level != "must-watch"


def test_reasons_explain_the_score():
    a = assess(make_event("nba", ["Golden State Warriors", "Los Angeles Lakers"]), prefs(), Context())
    assert any("favourites" in r for r in a.reasons)
    assert any("NBA" in r for r in a.reasons)
    assert any("Standings" in lim for lim in a.limitations)  # honest about missing context


def test_unfollowed_sport_never_becomes_must_watch():
    p = prefs(sports=[{"sport": "nfl", "followed": False, "interest": 3}])
    a = assess(make_event("nfl", ["A", "B"], stage="Super Bowl", extra={"game_type": "SB"}), p, Context())
    assert a.personal == 0 and a.significance == 100
    assert a.level != "must-watch"


def test_nfl_missing_standings_is_a_limitation_not_a_guess():
    a = assess(make_event("nfl", ["A", "B"], extra={"game_type": "REG", "week": 16}), prefs(), Context())
    assert any("No standings" in lim for lim in a.limitations)
    assert not any("winning records" in r for r in a.reasons)


def test_f1_title_open_late_in_season():
    ctx = Context(standings={(1, 1): [
        Standing(group_label="Drivers", display_name="Driver A", points=400.0, source_id="x"),
        Standing(group_label="Drivers", display_name="Driver B", points=380.0, source_id="x"),
    ]})
    finale = make_event("f1", [], stage="Grand Prix", extra={"round": 24, "total_rounds": 24})
    a = assess(finale, prefs(), ctx)
    assert any("Season finale" in r for r in a.reasons)
    assert any("Title still open" in r for r in a.reasons)


def test_f1_without_standings_reports_limitation():
    a = assess(make_event("f1", [], stage="Grand Prix", extra={"round": 1, "total_rounds": 24}), prefs(), Context())
    assert any("standings" in lim for lim in a.limitations)


def test_sample_events_are_flagged_in_limitations():
    a = assess(make_event("cricket", ["India", "England"], stage="Test", extra={"format": "Test"}, is_mock=True),
               prefs(), Context())
    assert any("Sample data" in lim for lim in a.limitations)
