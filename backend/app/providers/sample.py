"""Sample-data provider: clearly labelled, never presented as real.

Only fills a sport when NO real provider for it is available. Since v0.2 cricket
(Big Bash via FixtureDownload), MotoGP (TheSportsDB) and NBA (FixtureDownload)
all have real providers, so by default this generates nothing. It remains as the
labelled fallback if a real provider is switched off (e.g. NBA set to BALLDONTLIE
without a key). The dashboard hides sample rows unless "Show sample data" is on.

Every row is stored with source 'sample' and is_mock=True, names carry "(sample)",
and the UI shows a SAMPLE badge. Sample rows have their own external IDs, so they
can never overwrite real data. Dates are generated relative to "now" so the
dashboard has something to show; they are NOT real fixtures.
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
    TeamDTO,
)


def _at(now: datetime, days: int, hour: int, minute: int = 0) -> datetime:
    return now.replace(hour=hour, minute=minute, second=0, microsecond=0) + timedelta(days=days)


def _team(sport: str, abbr: str, name: str, aliases: list[str] | None = None) -> TeamDTO:
    return TeamDTO(external_id=f"sample-{sport}-{abbr}", name=name, abbreviation=abbr, aliases=aliases or [])


def _vs(sport: str, comp: str, ext: str, name: str, home: TeamDTO, away: TeamDTO, start: datetime,
        *, roles=("home", "away"), end: datetime | None = None, stage: str | None = None,
        round_label: str | None = None, extra: dict | None = None) -> EventDTO:
    return EventDTO(
        external_id=f"sample-{sport}-{ext}", competition_external_id=comp, season_label="sample",
        name=f"{name} (sample)", stage=stage, round_label=round_label, start_utc=start, end_utc=end,
        participants=[
            ParticipantDTO(role=roles[0], display_name=home.name, team_external_id=home.external_id),
            ParticipantDTO(role=roles[1], display_name=away.name, team_external_id=away.external_id),
        ],
        extra={"sample": True, **(extra or {})},
    )


def cricket_bundle(now: datetime) -> ProviderBundle:
    ind = _team("cricket", "IND", "India", ["Team India"])
    eng = _team("cricket", "ENG", "England")
    aus = _team("cricket", "AUS", "Australia")
    rsa = _team("cricket", "RSA", "South Africa")
    test_series = "sample-cricket-ind-eng"
    odi_series = "sample-cricket-ind-aus"
    t20 = "sample-cricket-aus-rsa"
    return ProviderBundle(
        sport="cricket",
        competitions=[
            CompetitionDTO(external_id=test_series, name="Sample Test series: India v England (ICC World Test Championship)", kind="series"),
            CompetitionDTO(external_id=odi_series, name="Sample ODI series: India v Australia", kind="series"),
            CompetitionDTO(external_id=t20, name="Sample T20I series: Australia v South Africa", kind="series"),
        ],
        teams=[ind, eng, aus, rsa],
        events=[
            _vs("cricket", test_series, "test1", "India v England, 1st Test", ind, eng, _at(now, 2, 4),
                roles=("side", "side"), end=_at(now, 6, 11), stage="Test", round_label="1st Test",
                extra={"format": "Test", "is_wtc": True, "days": 5}),
            _vs("cricket", odi_series, "odi1", "India v Australia, 1st ODI", ind, aus, _at(now, 8, 8),
                roles=("side", "side"), end=_at(now, 8, 16), stage="ODI", round_label="1st ODI",
                extra={"format": "ODI"}),
            _vs("cricket", t20, "t20i1", "Australia v South Africa, 1st T20I", aus, rsa, _at(now, 1, 8),
                roles=("side", "side"), end=_at(now, 1, 11), stage="T20I", round_label="1st T20I",
                extra={"format": "T20I"}),
        ],
    )


def motogp_bundle(now: datetime) -> ProviderBundle:
    comp = "sample-motogp-championship"
    return ProviderBundle(
        sport="motogp",
        competitions=[CompetitionDTO(external_id=comp, name="Sample MotoGP World Championship", kind="championship")],
        events=[
            EventDTO(
                external_id="sample-motogp-r1", competition_external_id=comp, season_label="sample",
                name="Season-opening Grand Prix (sample)", stage="Grand Prix", round_label="Round 1 of 22",
                start_utc=_at(now, 9, 13), end_utc=_at(now, 9, 15),
                extra={"sample": True, "round": 1, "total_rounds": 22},
            ),
            EventDTO(
                external_id="sample-motogp-r2", competition_external_id=comp, season_label="sample",
                name="Second Grand Prix (sample)", stage="Grand Prix", round_label="Round 2 of 22",
                start_utc=_at(now, 23, 13), end_utc=_at(now, 23, 15),
                extra={"sample": True, "round": 2, "total_rounds": 22},
            ),
        ],
    )


def nba_bundle(now: datetime) -> ProviderBundle:
    gsw = _team("nba", "GSW", "Golden State Warriors", ["Warriors"])
    lal = _team("nba", "LAL", "Los Angeles Lakers", ["Lakers"])
    bos = _team("nba", "BOS", "Boston Celtics", ["Celtics"])
    den = _team("nba", "DEN", "Denver Nuggets", ["Nuggets"])
    comp = "sample-nba"
    return ProviderBundle(
        sport="nba",
        competitions=[CompetitionDTO(external_id=comp, name="NBA (sample data)", short_name="NBA")],
        teams=[gsw, lal, bos, den],
        events=[
            _vs("nba", comp, "g1", "Los Angeles Lakers at Golden State Warriors", gsw, lal, _at(now, 1, 3, 30),
                end=_at(now, 1, 6), stage="Regular season"),
            _vs("nba", comp, "g2", "Golden State Warriors at Boston Celtics", bos, gsw, _at(now, 4, 0, 30),
                end=_at(now, 4, 3), stage="Regular season"),
            _vs("nba", comp, "g3", "Denver Nuggets at Los Angeles Lakers", lal, den, _at(now, 2, 3),
                end=_at(now, 2, 5, 30), stage="Regular season"),
        ],
    )


class SampleProvider:
    id = "sample"
    sports = ("cricket", "motogp", "nba")
    is_mock = True
    coverage = "Generated placeholders, not real fixtures"

    def available(self, settings: Settings) -> tuple[bool, str]:
        return True, "generated locally"

    async def fetch(self, client: httpx.AsyncClient, ctx: FetchContext) -> list[ProviderBundle]:
        bundles = []
        if "cricket" not in ctx.real_sports:
            bundles.append(cricket_bundle(ctx.now_utc))
        if "motogp" not in ctx.real_sports:
            bundles.append(motogp_bundle(ctx.now_utc))
        if "nba" not in ctx.real_sports:
            bundles.append(nba_bundle(ctx.now_utc))
        return bundles
