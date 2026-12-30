"""Formula 1 adapter: Jolpica-F1 (Ergast-compatible, keyless).

Source: https://api.jolpi.ca/ergast/f1/  Licence: CC BY-NC-SA 4.0, non-commercial.
Limits: 4 req/s burst, 500 req/hour. One refresh uses 4 calls:
  current calendar, next season calendar, race winners, driver standings.
All times from Jolpica are UTC.
"""
from __future__ import annotations

from datetime import datetime, timedelta

import httpx

from ..config import Settings
from .base import (
    AthleteDTO,
    CompetitionDTO,
    EventDTO,
    FetchContext,
    ParticipantDTO,
    ProviderBundle,
    ProviderError,
    RateLimiter,
    StandingDTO,
)

BASE = "https://api.jolpi.ca/ergast/f1"
COMPETITION_ID = "f1-world-championship"
SESSION_KEYS = {
    "FirstPractice": "Practice 1", "SecondPractice": "Practice 2", "ThirdPractice": "Practice 3",
    "SprintQualifying": "Sprint Qualifying", "Sprint": "Sprint", "Qualifying": "Qualifying",
}


def _dt(date: str, time: str | None) -> tuple[datetime, bool]:
    if time:
        return datetime.fromisoformat(f"{date}T{time.replace('Z', '+00:00')}"), True
    return datetime.fromisoformat(f"{date}T12:00:00+00:00"), False


def _driver_name(d: dict) -> str:
    return f"{d.get('givenName', '')} {d.get('familyName', '')}".strip()


def parse_f1(races: list[dict], winners: dict[str, dict], standings: list[dict]) -> ProviderBundle:
    """Pure function: Jolpica race list + winners by 'season-round' + driver standings -> bundle."""
    athletes: dict[str, AthleteDTO] = {}
    events: list[EventDTO] = []
    totals: dict[str, int] = {}
    for race in races:
        totals[race["season"]] = max(totals.get(race["season"], 0), int(race["round"]))

    for race in races:
        season, rnd = race["season"], int(race["round"])
        start, known = _dt(race["date"], race.get("time"))
        sessions = {}
        first_session = start
        for key, label in SESSION_KEYS.items():
            if key in race:
                s_dt, _ = _dt(race[key]["date"], race[key].get("time"))
                sessions[label] = s_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
                first_session = min(first_session, s_dt)
        win = winners.get(f"{season}-{rnd}")
        participants = []
        result_summary = None
        if win:
            drv = win["Driver"]
            athletes[drv["driverId"]] = AthleteDTO(
                external_id=drv["driverId"], name=_driver_name(drv), nationality=drv.get("nationality"))
            participants.append(ParticipantDTO(
                role="entrant", display_name=_driver_name(drv), athlete_external_id=drv["driverId"],
                position=1, is_winner=True, score=win.get("points")))
            result_summary = f"Won by {_driver_name(drv)} ({win.get('Constructor', {}).get('name', '')})"
        circuit = race.get("Circuit", {})
        location = circuit.get("Location", {})
        events.append(EventDTO(
            external_id=f"{season}-{rnd}",
            competition_external_id=COMPETITION_ID,
            season_label=season,
            name=race["raceName"],
            stage="Grand Prix",
            round_label=f"Round {rnd} of {totals[season]}",
            # The race weekend spans from the first session to the race; the race is the headline time.
            start_utc=start,
            end_utc=start + timedelta(hours=2),
            start_time_known=known,
            status="final" if win else "scheduled",
            venue=circuit.get("circuitName"),
            result_summary=result_summary,
            participants=participants,
            extra={
                "round": rnd,
                "total_rounds": totals[season],
                "circuit": circuit.get("circuitName"),
                "country": location.get("country"),
                "sessions": sessions,
                "weekend_start_utc": first_session.strftime("%Y-%m-%dT%H:%M:%SZ"),
            },
        ))

    standing_dtos = []
    season_label = races[0]["season"] if races else None
    for row in standings:
        drv = row["Driver"]
        athletes.setdefault(drv["driverId"], AthleteDTO(
            external_id=drv["driverId"], name=_driver_name(drv), nationality=drv.get("nationality")))
        standing_dtos.append(StandingDTO(
            competition_external_id=COMPETITION_ID, season_label=row.get("_season", season_label),
            group_label="Drivers", athlete_external_id=drv["driverId"], display_name=_driver_name(drv),
            position=int(row["position"]) if row.get("position") else None,
            wins=int(row.get("wins", 0)), points=float(row.get("points", 0)),
            extra={"constructor": (row.get("Constructors") or [{}])[-1].get("name")},
        ))

    return ProviderBundle(
        sport="f1",
        competitions=[CompetitionDTO(external_id=COMPETITION_ID, name="Formula 1 World Championship",
                                     short_name="F1", kind="championship")],
        athletes=list(athletes.values()),
        events=events,
        standings=standing_dtos,
    )


class JolpicaF1Provider:
    id = "jolpica"
    sports = ("f1",)
    is_mock = False
    coverage = "F1 calendar, winners and drivers' standings (current and next season)"

    def __init__(self) -> None:
        self.limiter = RateLimiter(0.5)

    def available(self, settings: Settings) -> tuple[bool, str]:
        return True, "keyless"

    async def _get(self, client: httpx.AsyncClient, path: str) -> dict:
        await self.limiter.wait()
        resp = await client.get(f"{BASE}{path}")
        if resp.status_code != 200:
            raise ProviderError(f"Jolpica {path} returned HTTP {resp.status_code}")
        return resp.json()["MRData"]

    async def fetch(self, client: httpx.AsyncClient, ctx: FetchContext) -> list[ProviderBundle]:
        current = await self._get(client, "/current.json?limit=100")
        races = current["RaceTable"]["Races"]
        season = int(current["RaceTable"]["season"])
        nxt = await self._get(client, f"/{season + 1}.json?limit=100")
        races += nxt["RaceTable"]["Races"]  # empty until the next calendar is published

        winners_data = await self._get(client, "/current/results/1.json?limit=100")
        winners = {
            f"{r['season']}-{r['round']}": r["Results"][0]
            for r in winners_data["RaceTable"]["Races"] if r.get("Results")
        }
        st = await self._get(client, "/current/driverStandings.json?limit=100")
        lists = st["StandingsTable"]["StandingsLists"]
        standings = []
        if lists:
            for row in lists[0]["DriverStandings"]:
                row["_season"] = lists[0]["season"]
                standings.append(row)
        return [parse_f1(races, winners, standings)]
