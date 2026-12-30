"""Provider registry: the one place that decides which adapters run.

To swap a provider, change the list here. Nothing else in the system needs to change.

Rule: at most ONE real provider per sport is active at a time (NBA has two
candidates, chosen with SPORTS_RADAR_NBA_PROVIDER). Different providers use
different IDs for the same game, so running two at once would show duplicates.
"""
from __future__ import annotations

from ..config import Settings
from .base import Provider
from .f1_jolpica import JolpicaF1Provider
from .fixturedownload import COMPETITIONS, FixtureDownloadProvider
from .mlb_statsapi import MlbStatsApiProvider
from .motogp_thesportsdb import TheSportsDbMotoGPProvider
from .nba_balldontlie import BalldontlieNbaProvider
from .nfl_nflverse import NflverseProvider
from .sample import SampleProvider

# Sports with no validated free source. Shown in the UI so a gap is explained, not hidden.
UNCOVERED = {
    "tennis": "No validated free source: TheSportsDB's free tier returned no ATP/WTA events and "
              "no other keyless tennis feed was found",
}
# Gaps inside a sport that does have a real provider.
COVERAGE_GAPS = {
    "cricket": "International cricket (including India) is not covered: no validated free source. "
               "Only the Big Bash League is real.",
}


def build_providers(settings: Settings | None = None) -> list[Provider]:
    soccer = list(settings.soccer_leagues) if settings else ["epl", "la-liga", "bundesliga", "serie-a",
                                                             "ligue-1", "champions-league"]
    # Real providers first; the sample provider runs last and only fills sports
    # that have no available real provider.
    return [
        NflverseProvider(),
        JolpicaF1Provider(),
        FixtureDownloadProvider("nba", ["nba"], "Full NBA regular season (schedule and final scores)"),
        BalldontlieNbaProvider(),
        FixtureDownloadProvider("soccer", soccer, "Fixtures and results: " + ", ".join(
            COMPETITIONS[s].name if s in COMPETITIONS else s for s in soccer)),
        FixtureDownloadProvider("cricket", ["bbl"], "Big Bash League (Australia, T20) only"),
        MlbStatsApiProvider(),
        TheSportsDbMotoGPProvider(),
        SampleProvider(),
    ]


def real_sports_available(providers: list[Provider], settings: Settings) -> frozenset[str]:
    sports: set[str] = set()
    for p in providers:
        if not p.is_mock and p.available(settings)[0]:
            sports.update(p.sports)
    return frozenset(sports)
