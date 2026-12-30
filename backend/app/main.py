"""FastAPI application factory.

Run locally:  uvicorn app.main:app --reload   (from the backend/ folder)
Interactive API docs: http://localhost:8000/docs
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api.routes import router
from .config import Settings, load_settings
from .db.seed import seed
from .db.session import init_db, make_engine, make_session_factory
from .providers.base import Provider
from .providers.registry import build_providers
from .services.refresh import RefreshService


def create_app(settings: Settings | None = None, providers: list[Provider] | None = None,
               client_factory=None) -> FastAPI:
    settings = settings or load_settings()
    engine = make_engine(settings.database_url)
    init_db(engine)
    session_factory = make_session_factory(engine)
    with session_factory() as s:
        seed(s, settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield
        engine.dispose()

    app = FastAPI(title="Sports Radar API", version="0.1.0", lifespan=lifespan)
    app.add_middleware(CORSMiddleware, allow_origins=list(settings.cors_origins),
                       allow_methods=["GET", "PUT", "POST"], allow_headers=["*"])
    app.state.session_factory = session_factory
    kwargs = {"client_factory": client_factory} if client_factory else {}
    providers = providers if providers is not None else build_providers(settings)
    app.state.refresh_service = RefreshService(session_factory, settings, providers, **kwargs)
    app.include_router(router)
    return app


app = create_app()
