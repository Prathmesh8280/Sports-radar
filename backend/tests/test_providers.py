"""Adapter parsing tests using small synthetic payloads in each source's documented shape."""
from __future__ import annotations

from datetime import datetime

from app.providers.f1_jolpica import parse_f1
from app.providers.nba_balldontlie import _status, parse_games
from app.providers.nfl_nflverse import parse_schedule

NFL_HEADER = "game_id,season,game_type,week,gameday,weekday,gametime,away_team,away_score,home_team,home_score,stadium,div_game,roof"
NFL_CSV = "\n".join([
    NFL_HEADER,
    "2026_01_BAL_KC,2026,REG,1,2026-09-10,Thursday,20:20,BAL,20,KC,27,Arrowhead Stadium,0,outdoors",
    "2026_17_BAL_CIN,2026,REG,17,2026-12-31,Thursday,20:15,BAL,,CIN,,Paycor Stadium,1,outdoors",
    "2026_18_KC_LV,2026,REG,18,2027-01-09,Saturday,,KC,,LV,,Allegiant Stadium,1,dome",
    "2025_01_OLD_OLD,2025,REG,1,2025-09-07,Sunday,13:00,BUF,1,MIA,0,X,1,outdoors",
])


def test_nflverse_parses_current_season_only_and_converts_eastern_to_utc():
    bundle = parse_schedule(NFL_CSV)
    assert bundle.sport == "nfl"
    assert len(bundle.events) == 3  # 2025 row ignored: latest season only
    by_id = {e.external_id: e for e in bundle.events}

    # September -> EDT (UTC-4): 20:20 ET = 00:20 UTC next day
    assert by_id["2026_01_BAL_KC"].start_utc == datetime(2026, 9, 11, 0, 20)
    # December -> EST (UTC-5): 20:15 ET = 01:15 UTC next day (= 10:15 JST)
    assert by_id["2026_17_BAL_CIN"].start_utc == datetime(2027, 1, 1, 1, 15)


def test_nflverse_status_scores_and_unknown_times():
    by_id = {e.external_id: e for e in parse_schedule(NFL_CSV).events}
    final = by_id["2026_01_BAL_KC"]
    assert final.status == "final"
    home = next(p for p in final.participants if p.role == "home")
    assert home.display_name == "Kansas City Chiefs" and home.score == "27" and home.is_winner is True
    assert by_id["2026_17_BAL_CIN"].status == "scheduled"
    assert by_id["2026_17_BAL_CIN"].extra["div_game"] is True
    assert by_id["2026_18_KC_LV"].start_time_known is False


def test_nflverse_computed_standings_are_flagged():
    standings = parse_schedule(NFL_CSV).standings
    kc = next(s for s in standings if s.team_external_id == "KC")
    assert (kc.wins, kc.losses, kc.is_computed) == (1, 0, True)
    assert kc.group_label == "AFC West"


def test_jolpica_parse_races_winners_and_standings():
    races = [
        {"season": "2026", "round": "1", "raceName": "Australian Grand Prix", "date": "2026-03-08", "time": "04:00:00Z",
         "Circuit": {"circuitName": "Albert Park", "Location": {"country": "Australia"}},
         "Qualifying": {"date": "2026-03-07", "time": "05:00:00Z"}},
        {"season": "2026", "round": "2", "raceName": "Chinese Grand Prix", "date": "2026-03-15", "time": "07:00:00Z",
         "Circuit": {"circuitName": "Shanghai", "Location": {"country": "China"}}},
    ]
    winners = {"2026-1": {"Driver": {"driverId": "max", "givenName": "Max", "familyName": "Verstappen"},
                          "Constructor": {"name": "Red Bull"}, "points": "25"}}
    standings = [{"position": "1", "points": "25", "wins": "1",
                  "Driver": {"driverId": "max", "givenName": "Max", "familyName": "Verstappen"},
                  "Constructors": [{"name": "Red Bull"}], "_season": "2026"}]
    b = parse_f1(races, winners, standings)
    r1, r2 = b.events
    assert r1.start_utc == datetime(2026, 3, 8, 4, 0) and r1.status == "final"
    assert r1.participants[0].display_name == "Max Verstappen" and r1.participants[0].is_winner
    assert r1.extra["total_rounds"] == 2 and r1.extra["sessions"]["Qualifying"] == "2026-03-07T05:00:00Z"
    assert r2.status == "scheduled" and r2.participants == []
    assert b.standings[0].points == 25.0 and b.standings[0].group_label == "Drivers"


def test_balldontlie_parse_documented_shape():
    team = lambda i, n, full, conf: {"id": i, "name": n, "full_name": full, "abbreviation": n[:3].upper(),
                                      "conference": conf, "division": "Pacific"}
    games = [
        {"id": 1, "date": "2027-01-02", "datetime": "2027-01-02T03:30:00Z", "season": 2026, "status": "2027-01-02T03:30:00Z",
         "postseason": False, "home_team_score": 0, "visitor_team_score": 0,
         "home_team": team(10, "Warriors", "Golden State Warriors", "West"),
         "visitor_team": team(14, "Lakers", "Los Angeles Lakers", "West")},
        {"id": 2, "date": "2026-12-28", "datetime": "2026-12-28T00:00:00Z", "season": 2026, "status": "Final",
         "postseason": False, "home_team_score": 110, "visitor_team_score": 101,
         "home_team": team(10, "Warriors", "Golden State Warriors", "West"),
         "visitor_team": team(2, "Celtics", "Boston Celtics", "East")},
    ]
    b = parse_games(games)
    upcoming, final = b.events
    assert upcoming.status == "scheduled" and upcoming.season_label == "2026-27"
    assert final.status == "final" and final.result_summary == "CEL 101 – 110 WAR"
    assert {t.name for t in b.teams} == {"Golden State Warriors", "Los Angeles Lakers", "Boston Celtics"}


def test_balldontlie_status_mapping():
    assert _status("Final") == "final"
    assert _status("3rd Qtr") == "live"
    assert _status("2027-01-02T03:30:00Z") == "scheduled"
    assert _status("Postponed") == "postponed"
