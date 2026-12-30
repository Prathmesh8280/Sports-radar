"""Manual refresh orchestration.

Guarantees
  * One refresh at a time (process-wide asyncio.Lock); a second request gets 409.
  * Providers and feeds run independently: each has its own try/except, timeout
    and DB transaction. A failure is recorded and the others carry on.
  * A failed provider's existing data is untouched (ingest only upserts).
  * Every run and per-source outcome is stored for the UI.
"""
from __future__ import annotations

import asyncio
import time
from collections.abc import Callable

import httpx
from sqlalchemy.orm import Session, sessionmaker

from ..config import Settings
from ..db.models import DataSource, RefreshProviderResult, RefreshRun
from ..providers.base import FetchContext, Provider
from ..providers.registry import real_sports_available
from . import news
from .ingest import Ingestor, purge_mock_events
from .timeutil import utcnow

USER_AGENT = "SportsRadar/0.1 (personal, non-commercial; local prototype)"


class RefreshInProgress(RuntimeError):
    pass


def default_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=30.0, headers={"User-Agent": USER_AGENT})


class RefreshService:
    def __init__(
        self,
        session_factory: sessionmaker[Session],
        settings: Settings,
        providers: list[Provider],
        client_factory: Callable[[], httpx.AsyncClient] = default_client,
    ) -> None:
        self.session_factory = session_factory
        self.settings = settings
        self.providers = providers
        self.client_factory = client_factory
        self._lock = asyncio.Lock()

    @property
    def running(self) -> bool:
        return self._lock.locked()

    def _record(self, run_id: int, source_id: str, status: str, message: str | None,
                items: int, started: float) -> None:
        with self.session_factory() as s:
            s.add(RefreshProviderResult(run_id=run_id, source_id=source_id, status=status, message=message,
                                        items_upserted=items, duration_ms=int((time.monotonic() - started) * 1000)))
            src = s.get(DataSource, source_id)
            if src is not None:
                if status == "ok":
                    src.last_success_at = utcnow()
                    src.last_error = None
                elif status == "partial":  # data arrived, but with a problem worth showing
                    src.last_success_at = utcnow()
                    src.last_error = message
                elif status == "error":
                    src.last_error = message
            s.commit()

    async def _run_provider(self, run_id: int, provider: Provider, client: httpx.AsyncClient,
                            ctx: FetchContext) -> str:
        started = time.monotonic()
        usable, reason = provider.available(self.settings)
        if not usable:
            self._record(run_id, provider.id, "skipped", reason, 0, started)
            return "skipped"
        try:
            bundles = await asyncio.wait_for(provider.fetch(client, ctx), self.settings.provider_timeout_seconds)
            with self.session_factory() as s:  # one transaction per provider
                ingestor = Ingestor(s, provider.id, provider.is_mock)
                count = sum(ingestor.ingest(b) for b in bundles)
                s.commit()
            warnings = [w for b in bundles for w in b.warnings]
            if warnings:
                # Some data arrived, some did not: keep what arrived, tell the user what didn't.
                self._record(run_id, provider.id, "partial", "; ".join(warnings)[:500], count, started)
                return "partial"
            note = "sample data, clearly labelled" if provider.is_mock else None
            self._record(run_id, provider.id, "ok", note, count, started)
            return "ok"
        except Exception as exc:  # noqa: BLE001 - isolation is the point: record and continue
            msg = "Timed out" if isinstance(exc, TimeoutError) else f"{type(exc).__name__}: {exc}"
            self._record(run_id, provider.id, "error", msg[:500], 0, started)
            return "error"

    async def _run_feed(self, run_id: int, feed, client: httpx.AsyncClient) -> str:
        started = time.monotonic()
        try:
            xml_text = await asyncio.wait_for(news.fetch_feed(client, feed), self.settings.http_timeout_seconds)
            with self.session_factory() as s:
                new = news.ingest_feed(s, feed, xml_text)
                s.commit()
            self._record(run_id, feed.source_id, "ok", f"{new} new article(s)", new, started)
            return "ok"
        except Exception as exc:  # noqa: BLE001
            msg = "Timed out" if isinstance(exc, TimeoutError) else f"{type(exc).__name__}: {exc}"
            self._record(run_id, feed.source_id, "error", msg[:500], 0, started)
            return "error"

    async def run(self) -> int:
        """Run a full refresh. Returns the refresh_run id. Raises RefreshInProgress."""
        if self._lock.locked():
            raise RefreshInProgress()
        async with self._lock:
            with self.session_factory() as s:
                run = RefreshRun(started_at=utcnow(), status="running")
                s.add(run)
                s.commit()
                run_id = run.id

            real = real_sports_available(self.providers, self.settings)
            ctx = FetchContext(now_utc=utcnow(), settings=self.settings, real_sports=real)
            outcomes: list[str] = []
            async with self.client_factory() as client:
                for provider in self.providers:
                    outcomes.append(await self._run_provider(run_id, provider, client, ctx))
                if self.settings.enable_news:
                    for feed in self.settings.feeds:
                        outcomes.append(await self._run_feed(run_id, feed, client))

            with self.session_factory() as s:
                purge_mock_events(s, real)  # sample rows never linger once a real provider exists
                run = s.get(RefreshRun, run_id)
                attempted = [o for o in outcomes if o != "skipped"]
                if attempted and all(o == "ok" for o in attempted):
                    run.status = "ok"
                elif any(o in ("ok", "partial") for o in attempted):
                    run.status = "partial"
                else:
                    run.status = "failed"
                run.finished_at = utcnow()
                s.commit()
            return run_id
