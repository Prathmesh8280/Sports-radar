"""Provider registry: the one place that decides which adapters run.

To swap a provider (e.g. CricketData.org for cricket), add its adapter here.
Nothing else in the system needs to change.
"""
from __future__ import annotations

from ..config import Settings
from .base import Provider
from .f1_jolpica import JolpicaF1Provider
from .nba_balldontlie import BalldontlieNbaProvider
from .nfl_nflverse import NflverseProvider
from .sample import SampleProvider


def build_providers() -> list[Provider]:
    # Real providers first; the sample provider runs last and only fills sports
    # that have no available real provider.
    return [NflverseProvider(), JolpicaF1Provider(), BalldontlieNbaProvider(), SampleProvider()]


def real_sports_available(providers: list[Provider], settings: Settings) -> frozenset[str]:
    sports: set[str] = set()
    for p in providers:
        if not p.is_mock and p.available(settings)[0]:
            sports.update(p.sports)
    return frozenset(sports)
