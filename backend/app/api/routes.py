"""HTTP endpoints. Thin: validate input, call a service, return a schema."""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from ..services.dashboard import build_dashboard, latest_run, sports_out
from ..services.preferences import Preferences, load_preferences, save_preferences
from ..services.refresh import RefreshInProgress, RefreshService
from .schemas import DashboardOut, RefreshRunOut, SportOut

router = APIRouter(prefix="/api")
VALID_SPORTS = {"nba", "nfl", "mlb", "cricket", "f1", "motogp", "soccer", "tennis"}


def get_session(request: Request):
    session = request.app.state.session_factory()
    try:
        yield session
    finally:
        session.close()


SessionDep = Annotated[Session, Depends(get_session)]


def refresh_service(request: Request) -> RefreshService:
    return request.app.state.refresh_service


@router.get("/health")
def health() -> dict:
    return {"status": "ok"}


@router.get("/dashboard", response_model=DashboardOut)
def dashboard(
    request: Request,
    session: SessionDep,
    sport: Annotated[str | None, Query()] = None,
    competition: Annotated[int | None, Query(description="Internal competition id")] = None,
    include_sample: Annotated[bool, Query(description="Include labelled sample events")] = False,
) -> DashboardOut:
    if sport is not None and sport not in VALID_SPORTS:
        raise HTTPException(400, f"Unknown sport '{sport}'")
    svc = refresh_service(request)
    return build_dashboard(session, load_preferences(session), svc.providers, svc.settings, sport, svc.running,
                           competition_filter=competition, include_sample=include_sample)


@router.get("/sports", response_model=list[SportOut])
def sports(request: Request, session: SessionDep) -> list[SportOut]:
    svc = refresh_service(request)
    return sports_out(session, load_preferences(session), svc.providers, svc.settings)


@router.get("/preferences", response_model=Preferences)
def get_preferences(session: SessionDep) -> Preferences:
    return load_preferences(session)


@router.put("/preferences", response_model=Preferences)
def put_preferences(prefs: Preferences, session: SessionDep) -> Preferences:
    return save_preferences(session, prefs)


@router.post("/refresh", response_model=RefreshRunOut)
async def refresh(request: Request, session: SessionDep) -> RefreshRunOut:
    try:
        await refresh_service(request).run()
    except RefreshInProgress:
        raise HTTPException(409, "A refresh is already running") from None
    session.expire_all()
    return latest_run(session)


@router.get("/refresh/latest", response_model=RefreshRunOut | None)
def refresh_latest(session: SessionDep) -> RefreshRunOut | None:
    return latest_run(session)
