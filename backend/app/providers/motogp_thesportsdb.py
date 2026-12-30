"""MotoGP adapter: TheSportsDB v1 API with its public free key ("123").

No registration: the key is published in the official docs (thesportsdb.com/docs_api_guide).
Set THESPORTSDB_API_KEY to use a Premium key instead.

Validated 2026-12-31: eventsseason.php?id=4407&s=2027 returned the 2027 calendar
(Thailand 7 Mar, Qatar 14 Mar, Brazil 4 Apr, Argentina 11 Apr...), matching the
provisional calendar MotoGP published on 25 Sep 2026.

Free-tier limits that shape this adapter:
  * eventsseason returns only the FIRST 15 events of a season (sprints + Grands
    Prix), i.e. roughly the first 7 rounds. Later rounds are not visible.
  * Future events have a placeholder time of 00:00:00, so we treat that as
    "date known, time TBC" rather than inventing a start time.
  * 30 requests/minute; we make at most two calls per refresh, 2.5 s apart.
Terms (thesportsdb.com/docs_terms_of_use.php): the free API is for looking up data
"while developing and testing your projects"; local caching is allowed; no scraping.
A published app needs a Premium subscription.
"""
from __future__ import annotations

from datetime import datetime, timedelta

import httpx

from ..config import Settings
from .base import (
    CompetitionDTO,
    EventDTO,
    FetchContext,
    ProviderBundle,
    ProviderError,
    RateLimiter,
)

BASE = "https://www.thesportsdb.com/api/v1/json"
LEAGUE_ID = "4407"  # MotoGP
COMPETITION_ID = "motogp"
RACE_LENGTH = timedelta(minutes=45)
FINAL_STATUSES = {"ft", "match finished", "finished", "aot"}


def _parse_start(e: dict) -> tuple[datetime, bool]:
    ts = e.get("strTimestamp")
    if ts:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    else:
        dt = datetime.fromisoformat(f"{e['dateEvent']}T{e.get('strTime') or '00:00:00'}")
    known = not (dt.hour == 0 and dt.minute == 0 and dt.second == 0)
    return dt, known


def parse_season(events: list[dict] | None) -> ProviderBundle:
    """Keep Grands Prix as events; attach each round's sprint as a session."""
    sprints: dict[str, dict] = {}
    races: list[dict] = []
    for e in events or []:
        name = (e.get("strEvent") or "").strip()
        if name.endswith("Sprint Race"):
            sprints[str(e.get("intRound"))] = e
        elif name.endswith(" GP") or name.endswith("Grand Prix"):
            races.append(e)
        # tests, practice and qualifying are ignored

    out: list[EventDTO] = []
    for e in races:
        try:
            start, known = _parse_start(e)
        except (KeyError, ValueError):
            continue
        rnd = e.get("intRound")
        rnd_int = int(rnd) if str(rnd or "").isdigit() else None
        sessions = {}
        sprint = sprints.get(str(rnd))
        if sprint:
            try:
                s_start, s_known = _parse_start(sprint)
                sessions["Sprint"] = s_start.isoformat() + ("" if s_known else " (time TBC)")
            except (KeyError, ValueError):
                pass
        status = "final" if (e.get("strStatus") or "").lower() in FINAL_STATUSES else "scheduled"
        out.append(EventDTO(
            external_id=f"tsdb-{e['idEvent']}",
            competition_external_id=COMPETITION_ID,
            season_label=str(e.get("strSeason") or start.year),
            name=f"{e['strEvent'].replace(' GP', ' Grand Prix')}",
            stage="Grand Prix",
            round_label=f"Round {rnd_int}" if rnd_int else None,
            start_utc=start,
            end_utc=start + RACE_LENGTH if known else None,
            start_time_known=known,
            status=status,
            venue=e.get("strVenue") or None,
            result_summary=e.get("strResult") or None if status == "final" else None,
            extra={"round": rnd_int, "country": e.get("strCountry"), "circuit": e.get("strVenue"),
                   "sessions": sessions},
        ))
    return ProviderBundle(
        sport="motogp",
        competitions=[CompetitionDTO(external_id=COMPETITION_ID, name="MotoGP World Championship",
                                     short_name="MotoGP", kind="championship")],
        events=out,
    )


class TheSportsDbMotoGPProvider:
    id = "thesportsdb-motogp"
    sports = ("motogp",)
    is_mock = False
    coverage = "MotoGP Grands Prix: first ~7 rounds of each season on the free tier; race times TBC"

    def __init__(self) -> None:
        self.limiter = RateLimiter(2.5)

    def available(self, settings: Settings) -> tuple[bool, str]:
        return True, "public free key" if settings.thesportsdb_api_key == "123" else "API key configured"

    async def fetch(self, client: httpx.AsyncClient, ctx: FetchContext) -> list[ProviderBundle]:
        key = ctx.settings.thesportsdb_api_key
        events: list[dict] = []
        # The current season plus the next one, so the dashboard has fixtures over the winter break.
        for season in (ctx.now_utc.year, ctx.now_utc.year + 1):
            await self.limiter.wait()
            resp = await client.get(f"{BASE}/{key}/eventsseason.php", params={"id": LEAGUE_ID, "s": season})
            if resp.status_code == 429:
                raise ProviderError("TheSportsDB rate limit reached (429); try again in a minute")
            if resp.status_code != 200:
                raise ProviderError(f"TheSportsDB returned HTTP {resp.status_code}")
            try:
                body = resp.json()
            except ValueError as exc:
                raise ProviderError("TheSportsDB response was not JSON") from exc
            events.extend((body or {}).get("events") or [])
        return [parse_season(events)]
