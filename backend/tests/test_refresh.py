"""Refresh behaviour: idempotency, failure isolation, overlap protection, mock isolation."""
from __future__ import annotations

import asyncio

import pytest
from sqlalchemy import func, select

from app.db.models import DataSource, Event, RefreshProviderResult
from app.db.seed import seed
from app.db.session import init_db, make_engine, make_session_factory
from app.services.refresh import RefreshInProgress, RefreshService

from .conftest import FakeProvider, offline_client, simple_bundle


def make_service(settings, providers):
    engine = make_engine(settings.database_url)
    init_db(engine)
    factory = make_session_factory(engine)
    with factory() as s:
        seed(s, settings)
        for p in providers:  # fake providers need a data_source row
            if not s.get(DataSource, p.id):
                s.add(DataSource(id=p.id, name=p.id, is_mock=p.is_mock))
        s.commit()
    return RefreshService(factory, settings, providers, client_factory=offline_client), factory


def count_events(factory, **where) -> int:
    with factory() as s:
        q = select(func.count(Event.id))
        for k, v in where.items():
            q = q.where(getattr(Event, k) == v)
        return s.scalar(q)


def test_refresh_twice_does_not_duplicate(settings):
    svc, factory = make_service(settings, [FakeProvider("fake-nfl", "nfl", lambda ctx: simple_bundle("nfl", 3))])
    asyncio.run(svc.run())
    asyncio.run(svc.run())
    assert count_events(factory) == 3


def test_failing_provider_keeps_previous_data_and_others_still_run(settings):
    state = {"fail": False}

    def flaky(ctx):
        if state["fail"]:
            raise RuntimeError("upstream down")
        return simple_bundle("nfl", 2)

    flaky_provider = FakeProvider("fake-nfl", "nfl", flaky)
    healthy = FakeProvider("fake-f1", "f1", lambda ctx: simple_bundle("f1", 1))
    svc, factory = make_service(settings, [flaky_provider, healthy])

    asyncio.run(svc.run())
    assert count_events(factory, sport_id="nfl") == 2

    state["fail"] = True
    asyncio.run(svc.run())
    assert count_events(factory, sport_id="nfl") == 2  # cached data survived the failure
    assert healthy.calls == 2  # the other provider still ran
    with factory() as s:
        last = s.scalars(select(RefreshProviderResult).order_by(RefreshProviderResult.id.desc())).all()
        statuses = {r.source_id: r.status for r in reversed(last)}
        assert statuses["fake-nfl"] == "error" and statuses["fake-f1"] == "ok"
        assert "upstream down" in s.get(DataSource, "fake-nfl").last_error


def test_overlapping_refresh_is_rejected(settings):
    async def scenario():
        gate = asyncio.Event()

        class SlowProvider(FakeProvider):
            async def fetch(self, client, ctx):
                await gate.wait()
                return [simple_bundle("nfl", 1)]

        svc, _ = make_service(settings, [SlowProvider("fake-nfl", "nfl", None)])
        first = asyncio.create_task(svc.run())
        await asyncio.sleep(0.05)
        with pytest.raises(RefreshInProgress):
            await svc.run()
        gate.set()
        await first

    asyncio.run(scenario())


def test_mock_rows_never_overwrite_real_rows(settings):
    real = FakeProvider("fake-real", "nfl", lambda ctx: simple_bundle("nfl", 2))
    mock = FakeProvider("fake-mock", "nfl", lambda ctx: simple_bundle("nfl", 2), is_mock=True)
    svc, factory = make_service(settings, [real, mock])
    asyncio.run(svc.run())
    # Same external IDs, different sources: crosswalk is per source, so they stay separate rows.
    assert count_events(factory, is_mock=False) == 2
    with factory() as s:
        assert s.scalar(select(func.count(Event.id)).where(Event.source_id == "fake-real", Event.is_mock.is_(True))) == 0
