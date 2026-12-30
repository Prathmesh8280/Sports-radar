"""FixtureDownload adapters: NBA, soccer and cricket (Big Bash League) fixtures.

Source: https://fixturedownload.com - free JSON feeds, no key, no registration.
Feed URL: https://fixturedownload.com/feed/json/<competition>-<season start year>

Validated 2026-12-31 (docs/discovery/real-data-sources.md):
  * NBA 2026-27: 1,231 regular-season games; times and final scores matched
    TheSportsDB on every sampled game (9/9).
  * EPL and BBL: 14/15 sampled fixtures matched TheSportsDB to the minute.
  * Times are UTC ("2026-12-31 03:00:00Z").
Terms (fixturedownload.com/terms): no restriction on automated use; the site
disclaims accuracy. We send a descriptive User-Agent and fetch each feed once
per manual refresh, spaced one second apart.

One generic parser handles every competition because the feed format is shared:
  MatchNumber, RoundNumber, DateUtc, Location, HomeTeam, AwayTeam, Group,
  HomeTeamScore, AwayTeamScore, Winner
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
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

BASE = "https://fixturedownload.com/feed/json"
TBA = "To be announced"
# Results the feed should have published by now; older score-less games are flagged.
RESULT_GRACE = timedelta(hours=12)


@dataclass(frozen=True)
class FDCompetition:
    slug: str           # e.g. "epl" (season year is appended at fetch time)
    sport: str
    name: str
    short_name: str
    duration: timedelta  # typical length, used for end time and "live" detection
    split_season: bool = True  # season spans two calendar years (Aug-May, Oct-Apr, Dec-Feb)
    extra: tuple[tuple[str, object], ...] = ()


COMPETITIONS: dict[str, FDCompetition] = {c.slug: c for c in (
    FDCompetition("nba", "nba", "NBA", "NBA", timedelta(hours=2, minutes=30)),
    FDCompetition("epl", "soccer", "Premier League", "EPL", timedelta(hours=2)),
    FDCompetition("la-liga", "soccer", "La Liga", "La Liga", timedelta(hours=2)),
    FDCompetition("bundesliga", "soccer", "Bundesliga", "Bundesliga", timedelta(hours=2)),
    FDCompetition("serie-a", "soccer", "Serie A", "Serie A", timedelta(hours=2)),
    FDCompetition("ligue-1", "soccer", "Ligue 1", "Ligue 1", timedelta(hours=2)),
    FDCompetition("champions-league", "soccer", "UEFA Champions League", "UCL", timedelta(hours=2)),
    FDCompetition("europa-league", "soccer", "UEFA Europa League", "UEL", timedelta(hours=2)),
    FDCompetition("bbl", "cricket", "Big Bash League", "BBL", timedelta(hours=3, minutes=30),
                  extra=(("format", "T20"),)),
)}


def season_start_year(now: datetime, split_season: bool) -> int:
    """FixtureDownload names split seasons by their start year (2026-27 -> 2026)."""
    if not split_season:
        return now.year
    return now.year if now.month >= 7 else now.year - 1


def season_label(year: int, split_season: bool) -> str:
    return f"{year}-{str(year + 1)[-2:]}" if split_season else str(year)


def _slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def parse_feed(rows: list[dict], comp: FDCompetition, year: int, now_utc: datetime) -> ProviderBundle:
    """Normalize one FixtureDownload feed. `now_utc` is naive UTC."""
    if not isinstance(rows, list):
        raise ProviderError(f"FixtureDownload {comp.slug}: expected a JSON list, got {type(rows).__name__}")
    label = season_label(year, comp.split_season)
    comp_ext = f"{comp.slug}"
    teams: dict[str, TeamDTO] = {}
    events: list[EventDTO] = []
    last_match = max((r["MatchNumber"] for r in rows
                      if isinstance(r, dict) and isinstance(r.get("MatchNumber"), int)), default=0)
    skipped = 0

    def team(name: str) -> TeamDTO:
        ext = f"{comp.sport}:{_slugify(name)}"
        if ext not in teams:
            teams[ext] = TeamDTO(external_id=ext, name=name)
        return teams[ext]

    for r in rows:
        try:
            match_no = int(r["MatchNumber"])
            start = datetime.strptime(r["DateUtc"], "%Y-%m-%d %H:%M:%SZ")
            home_name = (r.get("HomeTeam") or TBA).strip()
            away_name = (r.get("AwayTeam") or TBA).strip()
        except (KeyError, TypeError, ValueError):
            skipped += 1  # malformed row: skip it, keep the rest of the feed
            continue

        hs, as_ = r.get("HomeTeamScore"), r.get("AwayTeamScore")
        winner = (r.get("Winner") or "").strip()
        teams_known = home_name != TBA and away_name != TBA
        end = start + comp.duration

        if hs is not None and as_ is not None:
            status = "final"
            result = f"{home_name} {hs} – {as_} {away_name}"
        elif winner:
            status, result = "final", f"Winner: {winner}"
        elif now_utc >= end + RESULT_GRACE:
            status, result = "tbd", None  # should have finished; result not yet published
        elif start <= now_utc < end:
            status, result = "live", None  # inferred from the clock, not from a live feed
        else:
            status, result = "scheduled", None

        stage = None
        if not teams_known:
            stage = "Final" if match_no == last_match else "Knockout (teams to be announced)"

        rnd = r.get("RoundNumber")
        parts = []
        for role, name, score in (("home", home_name, hs), ("away", away_name, as_)):
            if name == TBA:
                continue  # no placeholder participant: the UI falls back to the event name
            t = team(name)
            won = None
            if status == "final":
                won = (winner == name) if winner else None
            parts.append(ParticipantDTO(role=role, display_name=name, team_external_id=t.external_id,
                                        score=str(score) if score is not None else None, is_winner=won))

        events.append(EventDTO(
            external_id=f"{comp.slug}-{year}:{match_no}",
            competition_external_id=comp_ext,
            season_label=label,
            name=(f"{comp.name}: {stage}" if not teams_known
                  else f"{away_name} at {home_name}" if comp.sport == "nba" else f"{home_name} v {away_name}"),
            stage=stage,
            round_label=f"Round {rnd}" if rnd and comp.sport != "nba" else None,
            start_utc=start,
            end_utc=end,
            status=status,
            venue=(r.get("Location") or None) if r.get("Location") != "TBA" else None,
            result_summary=result,
            participants=parts,
            extra={"round": rnd, "match_number": match_no, **dict(comp.extra)},
        ))

    if rows and not events:
        raise ProviderError(f"FixtureDownload {comp.slug}: no usable rows ({skipped} malformed)")
    return ProviderBundle(
        sport=comp.sport,
        competitions=[CompetitionDTO(external_id=comp_ext, name=comp.name, short_name=comp.short_name)],
        teams=list(teams.values()),
        events=events,
        warnings=[f"{comp.name}: skipped {skipped} malformed row(s)"] if skipped else [],
    )


class FixtureDownloadProvider:
    """One provider instance per sport, so each sport refreshes and fails independently."""

    is_mock = False

    def __init__(self, sport: str, slugs: list[str], coverage: str) -> None:
        unknown = [s for s in slugs if s not in COMPETITIONS or COMPETITIONS[s].sport != sport]
        if unknown:
            raise ValueError(f"Unknown FixtureDownload competitions for {sport}: {unknown}")
        self.id = f"fixturedownload-{sport}"
        self.sports = (sport,)
        self.slugs = slugs
        self.coverage = coverage
        self.limiter = RateLimiter(1.0)

    def available(self, settings: Settings) -> tuple[bool, str]:
        if self.sports[0] == "nba" and settings.nba_provider != "fixturedownload":
            return False, f"NBA source set to '{settings.nba_provider}' (SPORTS_RADAR_NBA_PROVIDER)"
        if not self.slugs:
            return False, "No competitions configured"
        return True, "keyless"

    async def fetch(self, client: httpx.AsyncClient, ctx: FetchContext) -> list[ProviderBundle]:
        bundles: list[ProviderBundle] = []
        failures: list[str] = []
        for slug in self.slugs:
            comp = COMPETITIONS[slug]
            year = season_start_year(ctx.now_utc, comp.split_season)
            url = f"{BASE}/{slug}-{year}"
            await self.limiter.wait()
            try:
                resp = await client.get(url, follow_redirects=True)
                if resp.status_code == 404:
                    raise ProviderError(f"no feed for {slug}-{year} yet (404)")
                if resp.status_code != 200:
                    raise ProviderError(f"HTTP {resp.status_code}")
                try:
                    rows = json.loads(resp.text)
                except json.JSONDecodeError as exc:
                    raise ProviderError("response was not JSON") from exc
                bundles.append(parse_feed(rows, comp, year, ctx.now_utc))
            except (ProviderError, httpx.HTTPError) as exc:
                # One competition failing must not drop the others.
                failures.append(f"{comp.name}: {exc}")
        if failures and not bundles:
            raise ProviderError("; ".join(failures))
        if failures:
            bundles.append(ProviderBundle(sport=self.sports[0], warnings=failures))
        return bundles
