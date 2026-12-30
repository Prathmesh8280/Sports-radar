"""MLB adapter: the official MLB Stats API (statsapi.mlb.com). No key, no registration.

Validated 2026-12-31: /api/v1/schedule returned the 2027 schedule (spring training
from 19 Feb, Opening Day 25 Mar); times matched FixtureDownload's MLB feed exactly.

Terms: every response carries MLBAM's notice - "Only individual, non-commercial,
non-bulk use of the Materials is permitted". A personal dashboard making one
schedule request per manual refresh fits that; a public or commercial product
would need written authorization from MLBAM.
"""
from __future__ import annotations

from datetime import datetime, timedelta

import httpx

from ..config import Settings
from .base import (
    CompetitionDTO,
    EventDTO,
    FetchContext,
    ParticipantDTO,
    ProviderBundle,
    ProviderError,
    TeamDTO,
)

URL = "https://statsapi.mlb.com/api/v1/schedule"
COMPETITION_ID = "mlb"
WINDOW_PAST_DAYS = 3
WINDOW_FUTURE_DAYS = 60
GAME_LENGTH = timedelta(hours=3)

# gameType codes from the Stats API.
STAGES = {
    "S": "Spring training", "E": "Exhibition", "R": "Regular season", "A": "All-Star Game",
    "F": "Postseason: Wild Card", "D": "Postseason: Division Series",
    "L": "Postseason: League Championship Series", "W": "World Series",
}


def _status(game: dict) -> str:
    st = game.get("status") or {}
    detailed = (st.get("detailedState") or "").lower()
    if "postponed" in detailed or "suspended" in detailed:
        return "postponed"
    if "cancel" in detailed:
        return "cancelled"
    abstract = st.get("abstractGameState")
    if abstract == "Final":
        return "final"
    if abstract == "Live":
        return "live"
    return "scheduled"


def parse_schedule(body: dict) -> ProviderBundle:
    if not isinstance(body, dict) or "dates" not in body:
        raise ProviderError("MLB Stats API: response has no 'dates' field")
    teams: dict[str, TeamDTO] = {}
    events: list[EventDTO] = []
    seen: set[str] = set()
    for day in body.get("dates") or []:
        for g in day.get("games") or []:
            try:
                pk = str(g["gamePk"])
                start = datetime.fromisoformat(g["gameDate"].replace("Z", "+00:00"))
                away_t, home_t = g["teams"]["away"], g["teams"]["home"]
                away = TeamDTO(external_id=str(away_t["team"]["id"]), name=away_t["team"]["name"])
                home = TeamDTO(external_id=str(home_t["team"]["id"]), name=home_t["team"]["name"])
            except (KeyError, TypeError, ValueError):
                continue  # skip a malformed game rather than failing the whole schedule
            if pk in seen:  # a postponed game can be listed on both its old and new date
                continue
            seen.add(pk)
            teams[away.external_id], teams[home.external_id] = away, home
            status = _status(g)
            final = status == "final"
            a_score, h_score = away_t.get("score"), home_t.get("score")
            game_type = g.get("gameType", "R")
            tbd = bool((g.get("status") or {}).get("startTimeTBD"))
            events.append(EventDTO(
                external_id=pk,
                competition_external_id=COMPETITION_ID,
                season_label=str(g.get("season") or start.year),
                name=f"{away.name} at {home.name}",
                stage=STAGES.get(game_type, game_type),
                start_utc=start,
                end_utc=start + GAME_LENGTH,
                start_time_known=not tbd,
                status=status,
                venue=(g.get("venue") or {}).get("name"),
                result_summary=f"{away.name} {a_score} – {h_score} {home.name}" if final and a_score is not None else None,
                participants=[
                    ParticipantDTO(role="away", display_name=away.name, team_external_id=away.external_id,
                                   score=str(a_score) if final and a_score is not None else None,
                                   is_winner=away_t.get("isWinner") if final else None),
                    ParticipantDTO(role="home", display_name=home.name, team_external_id=home.external_id,
                                   score=str(h_score) if final and h_score is not None else None,
                                   is_winner=home_t.get("isWinner") if final else None),
                ],
                extra={"game_type": game_type, "double_header": g.get("doubleHeader")},
            ))
    return ProviderBundle(
        sport="mlb",
        competitions=[CompetitionDTO(external_id=COMPETITION_ID, name="MLB", short_name="MLB")],
        teams=list(teams.values()),
        events=events,
    )


class MlbStatsApiProvider:
    id = "mlb-statsapi"
    sports = ("mlb",)
    is_mock = False
    coverage = "All MLB games: spring training, regular season and postseason"

    def available(self, settings: Settings) -> tuple[bool, str]:
        return True, "keyless"

    async def fetch(self, client: httpx.AsyncClient, ctx: FetchContext) -> list[ProviderBundle]:
        params = {
            "sportId": 1,
            "startDate": (ctx.now_utc - timedelta(days=WINDOW_PAST_DAYS)).date().isoformat(),
            "endDate": (ctx.now_utc + timedelta(days=WINDOW_FUTURE_DAYS)).date().isoformat(),
        }
        resp = await client.get(URL, params=params)
        if resp.status_code != 200:
            raise ProviderError(f"MLB Stats API returned HTTP {resp.status_code}")
        try:
            body = resp.json()
        except ValueError as exc:
            raise ProviderError("MLB Stats API response was not JSON") from exc
        return [parse_schedule(body)]
