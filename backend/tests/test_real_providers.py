"""Tests for the v0.2 keyless providers and the real-vs-sample behaviour around them.

Payloads below are trimmed copies of real responses captured on 2026-12-31, so the
parsers are tested against the shapes the sources actually return. No network.
"""
from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.db.models import DataSource, Event, RefreshProviderResult
from app.main import create_app
from app.providers.base import FetchContext, ProviderError
from app.providers.fixturedownload import COMPETITIONS, FixtureDownloadProvider, parse_feed, season_start_year
from app.providers.mlb_statsapi import parse_schedule
from app.providers.motogp_thesportsdb import parse_season
from app.providers.nba_balldontlie import BalldontlieNbaProvider
from app.providers.registry import build_providers, real_sports_available
from app.services.timeutil import local_date

from .conftest import FakeProvider, simple_bundle

NOW = datetime(2026, 12, 30, 20, 0)  # naive UTC, as the app uses internally

FD_NBA = [
    {"MatchNumber": 467, "RoundNumber": 11, "DateUtc": "2026-12-30 03:30:00Z", "Location": "Crypto.com Arena",
     "HomeTeam": "Los Angeles Lakers", "AwayTeam": "Houston Rockets", "Group": None,
     "HomeTeamScore": 131, "AwayTeamScore": 113, "Winner": "Los Angeles Lakers"},
    {"MatchNumber": 473, "RoundNumber": 11, "DateUtc": "2026-12-31 03:00:00Z", "Location": "Chase Center",
     "HomeTeam": "Golden State Warriors", "AwayTeam": "Houston Rockets", "Group": None,
     "HomeTeamScore": None, "AwayTeamScore": None, "Winner": ""},
]
FD_BBL = [
    {"MatchNumber": 18, "RoundNumber": 3, "DateUtc": "2026-12-31 08:15:00Z", "Location": "Adelaide Oval",
     "HomeTeam": "Adelaide Strikers", "AwayTeam": "Melbourne Stars", "Group": None,
     "HomeTeamScore": None, "AwayTeamScore": None, "Winner": ""},
    {"MatchNumber": 43, "RoundNumber": 7, "DateUtc": "2027-01-23 08:30:00Z", "Location": "TBA",
     "HomeTeam": "To be announced", "AwayTeam": "To be announced", "Group": None,
     "HomeTeamScore": None, "AwayTeamScore": None, "Winner": ""},
    {"MatchNumber": 44, "RoundNumber": 8, "DateUtc": "2027-01-26 08:30:00Z", "Location": "TBA",
     "HomeTeam": "To be announced", "AwayTeam": "To be announced", "Group": None,
     "HomeTeamScore": None, "AwayTeamScore": None, "Winner": ""},
]
FD_IPL_WINNER_ONLY = [
    {"MatchNumber": 74, "RoundNumber": 11, "DateUtc": "2026-05-31 14:00:00Z", "Location": "Narendra Modi Stadium",
     "HomeTeam": "Royal Challengers Bengaluru", "AwayTeam": "Gujarat Titans", "Group": None,
     "HomeTeamScore": None, "AwayTeamScore": None, "Winner": "Royal Challengers Bengaluru"},
]


# --- FixtureDownload ---------------------------------------------------------

def test_fixturedownload_parses_utc_scores_and_status():
    b = parse_feed(FD_NBA, COMPETITIONS["nba"], 2026, NOW)
    final, upcoming = b.events
    assert final.status == "final" and final.result_summary == "Los Angeles Lakers 131 – 113 Houston Rockets"
    assert [p.is_winner for p in final.participants] == [True, False]
    assert upcoming.status == "scheduled" and upcoming.start_utc == datetime(2026, 12, 31, 3, 0)
    assert upcoming.name == "Houston Rockets at Golden State Warriors"
    assert b.competitions[0].name == "NBA" and upcoming.season_label == "2026-27"


def test_fixturedownload_time_shows_correct_jst_day():
    upcoming = parse_feed(FD_NBA, COMPETITIONS["nba"], 2026, NOW).events[1]
    # 03:00 UTC on 31 Dec is 12:00 JST on 31 Dec; 18:00 UTC would already be the next JST day.
    assert local_date(upcoming.start_utc, "Asia/Tokyo").isoformat() == "2026-12-31"
    assert local_date(datetime(2026, 12, 31, 18, 0), "Asia/Tokyo").isoformat() == "2027-01-01"


def test_fixturedownload_placeholder_teams_become_knockout_and_final():
    b = parse_feed(FD_BBL, COMPETITIONS["bbl"], 2026, NOW)
    league, challenger, final = b.events
    assert league.stage is None and league.extra["format"] == "T20"
    assert challenger.stage.startswith("Knockout") and final.stage == "Final"
    assert final.venue is None  # "TBA" is not a venue
    assert final.participants == [] and final.name == "Big Bash League: Final"  # no fake "To be announced" team
    assert {t.name for t in b.teams} == {"Adelaide Strikers", "Melbourne Stars"}


def test_fixturedownload_winner_without_scores_is_final():
    e = parse_feed(FD_IPL_WINNER_ONLY, COMPETITIONS["bbl"], 2026, NOW).events[0]
    assert e.status == "final" and e.result_summary == "Winner: Royal Challengers Bengaluru"


def test_fixturedownload_past_game_without_result_is_flagged_not_invented():
    stale = [{**FD_NBA[1], "DateUtc": "2026-12-28 03:00:00Z"}]
    assert parse_feed(stale, COMPETITIONS["nba"], 2026, NOW).events[0].status == "tbd"


def test_fixturedownload_malformed_rows_are_skipped_with_warning():
    rows = FD_NBA + [{"MatchNumber": "x"}, {"DateUtc": "not a date", "MatchNumber": 9}]
    b = parse_feed(rows, COMPETITIONS["nba"], 2026, NOW)
    assert len(b.events) == 2 and "skipped 2 malformed" in b.warnings[0]


def test_fixturedownload_rejects_unusable_payloads():
    with pytest.raises(ProviderError):
        parse_feed({"not": "a list"}, COMPETITIONS["nba"], 2026, NOW)
    with pytest.raises(ProviderError):
        parse_feed([{"garbage": True}], COMPETITIONS["nba"], 2026, NOW)


def test_fixturedownload_season_year():
    assert season_start_year(datetime(2026, 12, 31), True) == 2026
    assert season_start_year(datetime(2027, 3, 1), True) == 2026
    assert season_start_year(datetime(2027, 3, 1), False) == 2027


def _transport(routes: dict[str, tuple[int, str]]):
    def handler(request: httpx.Request) -> httpx.Response:
        for fragment, (status, body) in routes.items():
            if fragment in str(request.url):
                return httpx.Response(status, text=body)
        return httpx.Response(503, text="unexpected URL in test")
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


def test_one_failing_competition_does_not_drop_the_others(settings):
    provider = FixtureDownloadProvider("soccer", ["epl", "la-liga"], "test")
    provider.limiter.min_interval = 0
    epl = [{**FD_NBA[1], "HomeTeam": "Arsenal", "AwayTeam": "Chelsea"}]
    client = _transport({"epl-2026": (200, json.dumps(epl)), "la-liga-2026": (404, "<html>Page not found</html>")})
    bundles = asyncio.run(provider.fetch(client, FetchContext(now_utc=NOW, settings=settings)))
    assert len(bundles[0].events) == 1
    assert any("La Liga" in w and "404" in w for b in bundles for w in b.warnings)


def test_all_competitions_failing_raises(settings):
    provider = FixtureDownloadProvider("soccer", ["epl"], "test")
    provider.limiter.min_interval = 0
    client = _transport({"epl-2026": (200, "<html>not json</html>")})
    with pytest.raises(ProviderError, match="not JSON"):
        asyncio.run(provider.fetch(client, FetchContext(now_utc=NOW, settings=settings)))


# --- MLB Stats API -----------------------------------------------------------

def _mlb_game(pk, date, *, game_type="R", state="Preview", detailed="Scheduled", tbd=False, scores=(None, None)):
    return {"gamePk": pk, "gameType": game_type, "season": "2027", "gameDate": date,
            "status": {"abstractGameState": state, "detailedState": detailed, "startTimeTBD": tbd},
            "teams": {"away": {"team": {"id": 141, "name": "Toronto Blue Jays"}, "score": scores[0], "isWinner": False},
                      "home": {"team": {"id": 147, "name": "New York Yankees"}, "score": scores[1], "isWinner": True}},
            "venue": {"name": "Yankee Stadium"}}


def test_mlb_parses_types_statuses_and_dedupes():
    body = {"dates": [
        {"games": [_mlb_game(1, "2027-02-19T18:05:00Z", game_type="S"),
                   _mlb_game(2, "2027-03-25T17:35:00Z", tbd=True),
                   _mlb_game(3, "2027-03-26T17:35:00Z", state="Final", detailed="Final", scores=(2, 5)),
                   _mlb_game(4, "2027-03-27T17:35:00Z", detailed="Postponed"),
                   {"gamePk": 99}]},  # malformed: skipped
        {"games": [_mlb_game(4, "2027-03-28T17:35:00Z", detailed="Postponed")]},  # same game listed twice
    ]}
    b = parse_schedule(body)
    by_id = {e.external_id: e for e in b.events}
    assert set(by_id) == {"1", "2", "3", "4"}
    assert by_id["1"].stage == "Spring training"
    assert by_id["2"].start_time_known is False
    assert by_id["3"].status == "final" and by_id["3"].result_summary == "Toronto Blue Jays 2 – 5 New York Yankees"
    assert by_id["4"].status == "postponed"
    assert by_id["2"].start_utc == datetime(2027, 3, 25, 17, 35)


def test_mlb_rejects_unexpected_shape():
    with pytest.raises(ProviderError):
        parse_schedule({"error": "nope"})


# --- TheSportsDB MotoGP ------------------------------------------------------

TSDB_MOTOGP = [
    {"idEvent": "1", "strEvent": "Thailand Sprint Race", "intRound": "1", "strTimestamp": "2027-03-06T00:00:00",
     "strSeason": "2027", "strVenue": "Chang International Circuit", "strCountry": "Thailand", "strStatus": "NS"},
    {"idEvent": "2", "strEvent": "Thailand GP", "intRound": "1", "strTimestamp": "2027-03-07T00:00:00",
     "strSeason": "2027", "strVenue": "Chang International Circuit", "strCountry": "Thailand", "strStatus": "NS"},
    {"idEvent": "3", "strEvent": "Sepang Test 1", "intRound": "0", "strTimestamp": "2026-02-03T02:00:00",
     "strSeason": "2026", "strStatus": "FT"},
    {"idEvent": "4", "strEvent": "Qatar GP", "intRound": "2", "strTimestamp": "2027-03-14T17:00:00",
     "strSeason": "2027", "strVenue": "Lusail International Circuit", "strStatus": "NS"},
]


def test_motogp_keeps_grands_prix_and_marks_placeholder_times_unknown():
    b = parse_season(TSDB_MOTOGP)
    assert [e.name for e in b.events] == ["Thailand Grand Prix", "Qatar Grand Prix"]  # tests and sprints dropped
    thai, qatar = b.events
    assert thai.start_time_known is False and thai.end_utc is None  # 00:00:00 is a placeholder, not a time
    assert qatar.start_time_known is True and qatar.start_utc == datetime(2027, 3, 14, 17, 0)
    assert thai.extra["round"] == 1 and "Sprint" in thai.extra["sessions"]


def test_motogp_empty_season_is_not_an_error():
    assert parse_season(None).events == []


# --- registry, refresh status, real vs sample --------------------------------

def test_exactly_one_nba_provider_is_active(settings):
    providers = build_providers(settings)
    def active_nba(s):
        return [p.id for p in providers if "nba" in p.sports and not p.is_mock and p.available(s)[0]]
    assert active_nba(settings) == ["fixturedownload-nba"]
    bdl = replace(settings, nba_provider="balldontlie", balldontlie_api_key="k")
    assert active_nba(bdl) == ["balldontlie"]
    # Chosen but no key: no real NBA provider, so the sample fallback (labelled) fills in.
    no_key = replace(settings, nba_provider="balldontlie")
    assert active_nba(no_key) == [] and "nba" not in real_sports_available(providers, no_key)
    assert BalldontlieNbaProvider().available(no_key)[0] is False


def test_all_sports_except_tennis_have_a_real_provider_by_default(settings):
    real = real_sports_available(build_providers(settings), settings)
    assert real == {"nba", "nfl", "mlb", "cricket", "f1", "motogp", "soccer"}


def _client(settings, providers) -> TestClient:
    app = create_app(settings=settings, providers=providers,
                     client_factory=lambda: httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(503))))
    with app.state.session_factory() as s:
        for p in providers:
            if not s.get(DataSource, p.id):
                s.add(DataSource(id=p.id, name=p.id, is_mock=p.is_mock))
        s.commit()
    return TestClient(app)


def test_sample_data_hidden_by_default_and_opt_in(settings):
    soon = datetime.now(timezone.utc) + timedelta(days=1)
    real = FakeProvider("fake-real", "nfl", lambda ctx: simple_bundle("nfl", 1, start=soon))
    sample = FakeProvider("fake-sample", "motogp", lambda ctx: simple_bundle("motogp", 2, start=soon), is_mock=True)
    client = _client(settings, [real, sample])
    client.post("/api/refresh")
    body = client.get("/api/dashboard?sport=motogp").json()
    assert body["today"] + body["next_7_days"] == [] and body["sample_hidden"] == 2
    body = client.get("/api/dashboard?sport=motogp&include_sample=true").json()
    events = body["today"] + body["next_7_days"]
    assert len(events) == 2 and all(e["is_mock"] for e in events)
    assert all("Sample data" in " ".join(e["importance"]["limitations"]) for e in events)
    real_events = client.get("/api/dashboard?sport=nfl").json()
    assert all(not e["is_mock"] for e in real_events["today"] + real_events["next_7_days"])


def test_sport_status_real_then_stale_after_failure(settings):
    soon = datetime.now(timezone.utc) + timedelta(days=1)
    state = {"fail": False}

    def flaky(ctx):
        if state["fail"]:
            raise RuntimeError("upstream down")
        return simple_bundle("nfl", 1, start=soon)

    client = _client(settings, [FakeProvider("fake-nfl", "nfl", flaky)])
    status = lambda: next(s for s in client.get("/api/sports").json() if s["id"] == "nfl")  # noqa: E731
    assert status()["data_mode"] == "pending"
    client.post("/api/refresh")
    assert status()["data_mode"] == "real"
    state["fail"] = True
    client.post("/api/refresh")
    st = status()
    assert st["data_mode"] == "stale" and "upstream down" in st["provider_note"]
    body = client.get("/api/dashboard?sport=nfl").json()
    assert len(body["today"] + body["next_7_days"]) == 1  # cached data still shown
    assert next(s for s in client.get("/api/sports").json() if s["id"] == "tennis")["data_mode"] == "none"


def test_provider_that_never_succeeded_is_unavailable(settings):
    def broken(ctx):
        raise RuntimeError("HTTP 500")
    client = _client(settings, [FakeProvider("fake-nfl", "nfl", broken)])
    client.post("/api/refresh")
    st = next(s for s in client.get("/api/sports").json() if s["id"] == "nfl")
    assert st["data_mode"] == "unavailable" and "HTTP 500" in st["provider_note"]


def test_partial_provider_result_is_recorded(settings):
    def with_warning(ctx):
        b = simple_bundle("soccer", 1)
        b.warnings.append("La Liga: HTTP 500")
        return b
    client = _client(settings, [FakeProvider("fake-soccer", "soccer", with_warning)])
    run = client.post("/api/refresh").json()
    assert run["status"] == "partial"
    assert run["results"][0]["status"] == "partial" and "La Liga" in run["results"][0]["message"]


def test_competition_filter(settings):
    soon = datetime.now(timezone.utc) + timedelta(days=1)

    def two_leagues(ctx):
        b = simple_bundle("soccer", 2, start=soon)
        b.competitions.append(b.competitions[0].model_copy(update={"external_id": "c2", "name": "Cup"}))
        b.events[1].competition_external_id = "c2"
        return b

    client = _client(settings, [FakeProvider("fake-soccer", "soccer", two_leagues)])
    client.post("/api/refresh")
    body = client.get("/api/dashboard?sport=soccer").json()
    comps = {c["name"]: c["id"] for c in body["competitions"]}
    assert set(comps) == {"Test League", "Cup"}
    cup = client.get(f"/api/dashboard?sport=soccer&competition={comps['Cup']}").json()
    assert [e["competition"] for e in cup["today"] + cup["next_7_days"]] == ["Cup"]


def test_switching_provider_does_not_show_duplicate_games(settings):
    """Old rows from a provider that is switched off stay in the DB but are not displayed."""
    soon = datetime.now(timezone.utc) + timedelta(days=1)
    a = FakeProvider("fake-a", "nba", lambda ctx: simple_bundle("nba", 2, start=soon))
    b = FakeProvider("fake-b", "nba", lambda ctx: simple_bundle("nba", 2, start=soon))
    client = _client(settings, [a, b])
    client.post("/api/refresh")
    assert len(client.get("/api/dashboard?sport=nba").json()["next_7_days"]
               + client.get("/api/dashboard?sport=nba").json()["today"]) == 4  # both on: both shown
    b.available = lambda s: (False, "switched off")
    body = client.get("/api/dashboard?sport=nba").json()
    assert {e["source_id"] for e in body["today"] + body["next_7_days"]} == {"fake-a"}
    with client.app.state.session_factory() as s:
        assert s.scalar(select(func.count(Event.id)).where(Event.source_id == "fake-b")) == 2  # kept, just hidden
        assert s.scalar(select(func.count(RefreshProviderResult.id))) >= 2
