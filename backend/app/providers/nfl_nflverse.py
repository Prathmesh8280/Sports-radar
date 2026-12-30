"""NFL adapter: nflverse schedules CSV (keyless).

Source: https://github.com/nflverse/nflverse-data (schedules release, games.csv).
Licence: nflverse data CC-BY 4.0; underlying NFL data rights belong to their owners.
One download (~2 MB) per refresh; no rate limit beyond politeness.

Times in the CSV (`gameday` + `gametime`) are US Eastern. We convert to UTC here,
at the boundary, using zoneinfo so daylight saving is handled correctly.
"""
from __future__ import annotations

import csv
import io
from collections import defaultdict
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import httpx

from ..config import Settings
from .base import (
    CompetitionDTO,
    EventDTO,
    FetchContext,
    ParticipantDTO,
    ProviderBundle,
    ProviderError,
    StandingDTO,
    TeamDTO,
)

SCHEDULE_URL = "https://github.com/nflverse/nflverse-data/releases/download/schedules/games.csv"
EASTERN = ZoneInfo("America/New_York")
COMPETITION_ID = "nfl"
GAME_DURATION = timedelta(hours=3, minutes=30)  # estimate, used only for "is it on now?"

# Static reference data: abbreviation -> (full name, conference, division).
TEAMS: dict[str, tuple[str, str, str]] = {
    "BUF": ("Buffalo Bills", "AFC", "AFC East"), "MIA": ("Miami Dolphins", "AFC", "AFC East"),
    "NE": ("New England Patriots", "AFC", "AFC East"), "NYJ": ("New York Jets", "AFC", "AFC East"),
    "BAL": ("Baltimore Ravens", "AFC", "AFC North"), "CIN": ("Cincinnati Bengals", "AFC", "AFC North"),
    "CLE": ("Cleveland Browns", "AFC", "AFC North"), "PIT": ("Pittsburgh Steelers", "AFC", "AFC North"),
    "HOU": ("Houston Texans", "AFC", "AFC South"), "IND": ("Indianapolis Colts", "AFC", "AFC South"),
    "JAX": ("Jacksonville Jaguars", "AFC", "AFC South"), "TEN": ("Tennessee Titans", "AFC", "AFC South"),
    "DEN": ("Denver Broncos", "AFC", "AFC West"), "KC": ("Kansas City Chiefs", "AFC", "AFC West"),
    "LV": ("Las Vegas Raiders", "AFC", "AFC West"), "LAC": ("Los Angeles Chargers", "AFC", "AFC West"),
    "DAL": ("Dallas Cowboys", "NFC", "NFC East"), "NYG": ("New York Giants", "NFC", "NFC East"),
    "PHI": ("Philadelphia Eagles", "NFC", "NFC East"), "WAS": ("Washington Commanders", "NFC", "NFC East"),
    "CHI": ("Chicago Bears", "NFC", "NFC North"), "DET": ("Detroit Lions", "NFC", "NFC North"),
    "GB": ("Green Bay Packers", "NFC", "NFC North"), "MIN": ("Minnesota Vikings", "NFC", "NFC North"),
    "ATL": ("Atlanta Falcons", "NFC", "NFC South"), "CAR": ("Carolina Panthers", "NFC", "NFC South"),
    "NO": ("New Orleans Saints", "NFC", "NFC South"), "TB": ("Tampa Bay Buccaneers", "NFC", "NFC South"),
    "ARI": ("Arizona Cardinals", "NFC", "NFC West"), "LA": ("Los Angeles Rams", "NFC", "NFC West"),
    "SF": ("San Francisco 49ers", "NFC", "NFC West"), "SEA": ("Seattle Seahawks", "NFC", "NFC West"),
}

STAGES = {
    "REG": "Regular season",
    "WC": "Wild Card",
    "DIV": "Divisional round",
    "CON": "Conference championship",
    "SB": "Super Bowl",
}


def _team_dto(abbr: str) -> TeamDTO:
    name, conf, div = TEAMS.get(abbr, (abbr, None, None))
    nickname = name.split()[-1] if name != abbr else None
    return TeamDTO(
        external_id=abbr, name=name, short_name=nickname, abbreviation=abbr,
        aliases=[nickname] if nickname else [], conference=conf, division=div,
    )


def _kickoff_utc(gameday: str, gametime: str) -> tuple[datetime, bool]:
    day = datetime.strptime(gameday, "%Y-%m-%d")
    if gametime:
        hh, mm = (int(x) for x in gametime.split(":")[:2])
        local = day.replace(hour=hh, minute=mm, tzinfo=EASTERN)
        return local.astimezone(ZoneInfo("UTC")), True
    # No kickoff time yet: anchor at 13:00 ET so the date buckets correctly, flag as unknown.
    return day.replace(hour=13, tzinfo=EASTERN).astimezone(ZoneInfo("UTC")), False


def parse_schedule(csv_text: str, season: int | None = None) -> ProviderBundle:
    """Pure function: nflverse games.csv text -> normalized bundle for one season."""
    rows = list(csv.DictReader(io.StringIO(csv_text)))
    if not rows or "game_id" not in rows[0]:
        raise ProviderError("nflverse CSV missing expected columns")
    season = season or max(int(r["season"]) for r in rows)
    rows = [r for r in rows if int(r["season"]) == season]
    label = str(season)

    teams = {abbr: _team_dto(abbr) for r in rows for abbr in (r["home_team"], r["away_team"])}
    events: list[EventDTO] = []
    record: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])  # W, L, T (regular season)

    for r in rows:
        start, known = _kickoff_utc(r["gameday"], r.get("gametime", ""))
        home, away = r["home_team"], r["away_team"]
        has_score = r.get("home_score", "") != "" and r.get("away_score", "") != ""
        hs = int(float(r["home_score"])) if has_score else None
        as_ = int(float(r["away_score"])) if has_score else None
        home_won = None if not has_score or hs == as_ else hs > as_
        game_type = r["game_type"]
        stage = STAGES.get(game_type, game_type)

        if has_score and game_type == "REG":
            if hs == as_:
                record[home][2] += 1
                record[away][2] += 1
            else:
                winner, loser = (home, away) if home_won else (away, home)
                record[winner][0] += 1
                record[loser][1] += 1

        events.append(EventDTO(
            external_id=r["game_id"],
            competition_external_id=COMPETITION_ID,
            season_label=label,
            name=f"{teams[away].name} at {teams[home].name}",
            stage=stage,
            round_label=f"Week {r['week']}" if game_type == "REG" else stage,
            start_utc=start,
            end_utc=start + GAME_DURATION,
            start_time_known=known,
            status="final" if has_score else "scheduled",
            venue=r.get("stadium") or None,
            result_summary=f"{away} {as_} – {hs} {home}" if has_score else None,
            participants=[
                ParticipantDTO(role="away", display_name=teams[away].name, team_external_id=away,
                               score=str(as_) if has_score else None,
                               is_winner=None if home_won is None else not home_won),
                ParticipantDTO(role="home", display_name=teams[home].name, team_external_id=home,
                               score=str(hs) if has_score else None, is_winner=home_won),
            ],
            extra={
                "week": int(r["week"]),
                "game_type": game_type,
                "div_game": r.get("div_game") == "1",
                "roof": r.get("roof") or None,
            },
        ))

    standings: list[StandingDTO] = []
    by_division: dict[str, list[tuple[str, list[int]]]] = defaultdict(list)
    for abbr, wlt in record.items():
        by_division[teams[abbr].division or "Unknown"].append((abbr, wlt))
    for division, entries in by_division.items():
        def pct(wlt: list[int]) -> float:
            games = sum(wlt)
            return (wlt[0] + 0.5 * wlt[2]) / games if games else 0.0
        entries.sort(key=lambda e: (-pct(e[1]), -e[1][0]))
        for pos, (abbr, (w, l, t)) in enumerate(entries, 1):
            standings.append(StandingDTO(
                competition_external_id=COMPETITION_ID, season_label=label, group_label=division,
                team_external_id=abbr, display_name=teams[abbr].name, position=pos,
                played=w + l + t, wins=w, losses=l, draws=t, points=round(pct([w, l, t]), 3),
                is_computed=True, extra={"note": "Computed from results; NFL tiebreakers not applied"},
            ))

    return ProviderBundle(
        sport="nfl",
        competitions=[CompetitionDTO(external_id=COMPETITION_ID, name="NFL", short_name="NFL", kind="league")],
        teams=list(teams.values()),
        events=events,
        standings=standings,
    )


class NflverseProvider:
    id = "nflverse"
    sports = ("nfl",)
    is_mock = False
    coverage = "Full NFL schedule and results for the latest season; division standings computed"

    def available(self, settings: Settings) -> tuple[bool, str]:
        return True, "keyless"

    async def fetch(self, client: httpx.AsyncClient, ctx: FetchContext) -> list[ProviderBundle]:
        resp = await client.get(SCHEDULE_URL, follow_redirects=True)
        if resp.status_code != 200:
            raise ProviderError(f"nflverse returned HTTP {resp.status_code}")
        return [parse_schedule(resp.text)]
