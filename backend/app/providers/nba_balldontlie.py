"""NBA adapter: BALLDONTLIE (free tier, needs BALLDONTLIE_API_KEY).

Why not nba_api / NBA.com endpoints? Tested 2026-12-31: cdn.nba.com returned 403
and stats.nba.com did not respond from this machine; NBA.com terms only allow
downloads "to any single computer only for your personal, noncommercial use".
BALLDONTLIE's terms explicitly allow automated personal use (balldontlie.io/terms).

Free tier: 5 requests/minute; Teams, Players, Games. Standings and injuries are paid,
so the importance engine reports those as limitations.

NOTE: written against the documented response shape (docs.balldontlie.io). Not yet
validated with a real key; see docs/discovery/api-validation.md section 2.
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
    RateLimiter,
    TeamDTO,
)

BASE = "https://api.balldontlie.io/v1"
COMPETITION_ID = "nba"
WINDOW_PAST_DAYS = 3
WINDOW_FUTURE_DAYS = 14
MAX_PAGES = 3


def _team(t: dict) -> TeamDTO:
    return TeamDTO(
        external_id=str(t["id"]), name=t.get("full_name") or t["name"], short_name=t.get("name"),
        abbreviation=t.get("abbreviation"), aliases=[t["name"]] if t.get("name") else [],
        conference=t.get("conference"), division=t.get("division"),
    )


def _status(raw: str | None) -> str:
    if not raw:
        return "scheduled"
    if raw == "Final":
        return "final"
    if raw.lower() in ("postponed", "canceled", "cancelled"):
        return "postponed" if raw.lower() == "postponed" else "cancelled"
    # Scheduled games carry an ISO datetime in `status`; anything else (e.g. "3rd Qtr") is live.
    try:
        datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return "scheduled"
    except ValueError:
        return "live"


def parse_games(games: list[dict]) -> ProviderBundle:
    teams: dict[str, TeamDTO] = {}
    events = []
    for g in games:
        home, away = _team(g["home_team"]), _team(g["visitor_team"])
        teams[home.external_id], teams[away.external_id] = home, away
        status = _status(g.get("status"))
        raw_dt = g.get("datetime")
        if raw_dt:
            start, known = datetime.fromisoformat(raw_dt.replace("Z", "+00:00")), True
        else:
            start, known = datetime.fromisoformat(f"{g['date']}T00:00:00+00:00"), False
        final = status == "final"
        hs, vs = g.get("home_team_score"), g.get("visitor_team_score")
        home_won = (hs > vs) if final and hs is not None and vs is not None else None
        season = g.get("season")
        events.append(EventDTO(
            external_id=str(g["id"]),
            competition_external_id=COMPETITION_ID,
            season_label=f"{season}-{str(season + 1)[-2:]}" if season else None,
            name=f"{away.name} at {home.name}",
            stage="Playoffs" if g.get("postseason") else "Regular season",
            start_utc=start,
            end_utc=start + timedelta(hours=2, minutes=30),
            start_time_known=known,
            status=status,
            result_summary=f"{away.abbreviation} {vs} – {hs} {home.abbreviation}" if final else None,
            participants=[
                ParticipantDTO(role="away", display_name=away.name, team_external_id=away.external_id,
                               score=str(vs) if final else None,
                               is_winner=None if home_won is None else not home_won),
                ParticipantDTO(role="home", display_name=home.name, team_external_id=home.external_id,
                               score=str(hs) if final else None, is_winner=home_won),
            ],
            extra={"postseason": bool(g.get("postseason")), "period": g.get("period")},
        ))
    return ProviderBundle(
        sport="nba",
        competitions=[CompetitionDTO(external_id=COMPETITION_ID, name="NBA", short_name="NBA")],
        teams=list(teams.values()),
        events=events,
    )


class BalldontlieNbaProvider:
    id = "balldontlie"
    sports = ("nba",)
    is_mock = False

    def __init__(self) -> None:
        self.limiter = RateLimiter(12.5)  # 5 requests/minute on the free tier, with margin

    coverage = "NBA games, last 3 days to next 14 days"

    def available(self, settings: Settings) -> tuple[bool, str]:
        if settings.nba_provider != "balldontlie":
            return False, "Optional: set SPORTS_RADAR_NBA_PROVIDER=balldontlie and BALLDONTLIE_API_KEY to use it"
        if settings.balldontlie_api_key:
            return True, "API key configured"
        return False, "SPORTS_RADAR_NBA_PROVIDER=balldontlie but BALLDONTLIE_API_KEY is not set"

    async def fetch(self, client: httpx.AsyncClient, ctx: FetchContext) -> list[ProviderBundle]:
        key = ctx.settings.balldontlie_api_key
        if not key:
            raise ProviderError("BALLDONTLIE_API_KEY not set")
        start = (ctx.now_utc - timedelta(days=WINDOW_PAST_DAYS)).date().isoformat()
        end = (ctx.now_utc + timedelta(days=WINDOW_FUTURE_DAYS)).date().isoformat()
        games: list[dict] = []
        cursor = None
        for _ in range(MAX_PAGES):
            await self.limiter.wait()
            params = {"start_date": start, "end_date": end, "per_page": 100}
            if cursor:
                params["cursor"] = cursor
            resp = await client.get(f"{BASE}/games", params=params, headers={"Authorization": key})
            if resp.status_code == 401:
                raise ProviderError("BALLDONTLIE rejected the API key (401)")
            if resp.status_code == 429:
                raise ProviderError("BALLDONTLIE rate limit reached (429); try again in a minute")
            if resp.status_code != 200:
                raise ProviderError(f"BALLDONTLIE returned HTTP {resp.status_code}")
            body = resp.json()
            games.extend(body.get("data", []))
            cursor = body.get("meta", {}).get("next_cursor")
            if not cursor:
                break
        return [parse_games(games)]
