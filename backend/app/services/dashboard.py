"""Assemble the dashboard from the local database. Never calls external services."""
from __future__ import annotations

from datetime import timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import desc, or_, select
from sqlalchemy.orm import Session, selectinload

from ..api.schemas import (
    DashboardOut,
    EventOut,
    NewsOut,
    ParticipantOut,
    ProviderResultOut,
    RefreshRunOut,
    SourceOut,
    SportOut,
)
from ..config import Settings
from ..db.models import (
    Athlete,
    DataSource,
    Event,
    NewsArticle,
    RefreshRun,
    Sport,
    Standing,
    Team,
)
from ..providers.base import Provider
from .importance import Context, assess
from .news import favourite_matches
from .preferences import Preferences
from .timeutil import as_aware_utc, iso_z, local_date, utcnow

PAST_DAYS = 4
FUTURE_DAYS = 60
RECENT_RESULT_DAYS = 3
LATER_LIMIT = 20
MUST_WATCH_LIMIT = 5
MUST_WATCH_HORIZON_DAYS = 14
NEWS_LIMIT = 20
NEWS_MAX_AGE_DAYS = 7
EXTRA_KEYS = ("week", "div_game", "round", "total_rounds", "circuit", "country", "sessions", "format", "is_wtc")


def build_context(session: Session) -> Context:
    ctx = Context()
    ctx.teams = {t.id: t for t in session.scalars(select(Team))}
    ctx.athletes = {a.id: a for a in session.scalars(select(Athlete))}
    for st in session.scalars(select(Standing)):
        ctx.standings.setdefault((st.competition_id, st.season_id), []).append(st)
    return ctx


def event_out(e: Event, prefs: Preferences, ctx: Context, sports: dict[str, Sport]) -> EventOut:
    return EventOut(
        id=e.id, sport=e.sport_id, sport_name=sports[e.sport_id].name if e.sport_id in sports else e.sport_id,
        competition=e.competition.name if e.competition else "", name=e.name, stage=e.stage,
        round_label=e.round_label, start_utc=iso_z(e.start_utc), end_utc=iso_z(e.end_utc),
        start_time_known=e.start_time_known, local_date=local_date(e.start_utc, prefs.timezone).isoformat(),
        status=e.status, venue=e.venue, result_summary=e.result_summary,
        participants=[ParticipantOut(name=p.display_name, role=p.role, score=p.score, position=p.position,
                                     is_winner=p.is_winner) for p in e.participants],
        is_mock=e.is_mock, source_id=e.source_id, fetched_at=iso_z(e.fetched_at),
        importance=assess(e, prefs, ctx),
        extra={k: v for k, v in (e.extra or {}).items() if k in EXTRA_KEYS},
    )


def sports_out(session: Session, prefs: Preferences, providers: list[Provider], settings: Settings) -> list[SportOut]:
    out = []
    for sport in session.scalars(select(Sport)):
        sp = prefs.sport_pref(sport.id)
        real = [p for p in providers if not p.is_mock and sport.id in p.sports]
        usable = [p for p in real if p.available(settings)[0]]
        if usable:
            mode, note = "real", f"Live data from {usable[0].id}"
        elif any(sport.id in p.sports for p in providers if p.is_mock):
            reason = real[0].available(settings)[1] if real else "No permitted live provider configured yet"
            mode, note = "sample", reason
        else:
            mode, note = "none", "No provider in v0.1"
        out.append(SportOut(id=sport.id, name=sport.name, kind=sport.kind, followed=bool(sp and sp.followed),
                            interest=sp.interest if sp else 3, data_mode=mode, provider_note=note))
    return out


def latest_run(session: Session) -> RefreshRunOut | None:
    run = session.scalar(select(RefreshRun).order_by(desc(RefreshRun.id)).limit(1))
    if run is None:
        return None
    names = {s.id: s.name for s in session.scalars(select(DataSource))}
    return RefreshRunOut(
        id=run.id, started_at=iso_z(run.started_at), finished_at=iso_z(run.finished_at), status=run.status,
        results=[ProviderResultOut(source_id=r.source_id, source_name=names.get(r.source_id, r.source_id),
                                   status=r.status, message=r.message, items_upserted=r.items_upserted,
                                   duration_ms=r.duration_ms) for r in run.results],
    )


def news_out(session: Session, prefs: Preferences, sports_filter: list[str]) -> list[NewsOut]:
    since = utcnow() - timedelta(days=NEWS_MAX_AGE_DAYS)
    sources = {s.id: s for s in session.scalars(select(DataSource))}
    rows = session.scalars(
        select(NewsArticle).where(NewsArticle.sport_id.in_(sports_filter), NewsArticle.published_utc >= since)
        .order_by(desc(NewsArticle.published_utc)).limit(200)
    )
    items = []
    for a in rows:
        matched = favourite_matches(a, prefs)
        src = sources.get(a.source_id)
        items.append(NewsOut(
            id=a.id, title=a.title, summary=(a.summary[:280] + "…") if a.summary and len(a.summary) > 280 else a.summary,
            url=a.url, published_utc=iso_z(a.published_utc), sport=a.sport_id, source_id=a.source_id,
            source_name=src.name if src else a.source_id, attribution=src.attribution if src else None,
            categories=a.categories or [], relevance="favourite" if matched else "followed",
            matched=matched, is_mock=a.is_mock,
        ))
    # Favourite-related first, then newest. Python's sort is stable, so recency order is kept.
    items.sort(key=lambda n: n.relevance != "favourite")
    return items[:NEWS_LIMIT]


def build_dashboard(session: Session, prefs: Preferences, providers: list[Provider], settings: Settings,
                    sport_filter: str | None, refresh_running: bool) -> DashboardOut:
    now = utcnow()
    tz = ZoneInfo(prefs.timezone)
    today = as_aware_utc(now).astimezone(tz).date()
    sports = {s.id: s for s in session.scalars(select(Sport))}
    selected = [sport_filter] if sport_filter else prefs.followed_sports()

    events = session.scalars(
        select(Event)
        .options(selectinload(Event.participants), selectinload(Event.competition))
        .where(Event.sport_id.in_(selected))
        .where(or_(Event.start_utc >= now - timedelta(days=PAST_DAYS), Event.end_utc >= now - timedelta(days=PAST_DAYS)))
        .where(Event.start_utc <= now + timedelta(days=FUTURE_DAYS))
        .order_by(Event.start_utc)
    ).all()

    ctx = build_context(session)
    buckets: dict[str, list[EventOut]] = {"today": [], "next7": [], "later": [], "recent": []}
    for e in events:
        out = event_out(e, prefs, ctx, sports)
        start_d = local_date(e.start_utc, prefs.timezone)
        end_d = local_date(e.end_utc, prefs.timezone) if e.end_utc else start_d
        if start_d <= today <= end_d:
            buckets["today"].append(out)
        elif e.status == "final" or end_d < today:
            if (today - end_d).days <= RECENT_RESULT_DAYS and e.status == "final":
                buckets["recent"].append(out)
        elif start_d <= today + timedelta(days=7):
            buckets["next7"].append(out)
        elif len(buckets["later"]) < LATER_LIMIT:
            buckets["later"].append(out)

    horizon = today + timedelta(days=MUST_WATCH_HORIZON_DAYS)
    candidates = [
        e for e in buckets["today"] + buckets["next7"] + buckets["later"]
        if e.status not in ("final", "cancelled") and e.local_date <= horizon.isoformat()
        and e.importance.level in ("must-watch", "high")
    ]
    candidates.sort(key=lambda e: -e.importance.total)
    buckets["recent"].sort(key=lambda e: e.start_utc, reverse=True)

    sources = [SourceOut(id=s.id, name=s.name, attribution=s.attribution, licence=s.licence, url=s.url,
                         is_mock=s.is_mock, last_success_at=iso_z(s.last_success_at), last_error=s.last_error)
               for s in session.scalars(select(DataSource))]

    return DashboardOut(
        generated_at=iso_z(now), timezone=prefs.timezone, today_local=today.isoformat(), sport_filter=sport_filter,
        sports=sports_out(session, prefs, providers, settings),
        today=buckets["today"], next_7_days=buckets["next7"], later=buckets["later"],
        recent_results=buckets["recent"][:12], must_watch=candidates[:MUST_WATCH_LIMIT],
        news=news_out(session, prefs, selected), sources=sources, last_refresh=latest_run(session),
        refresh_running=refresh_running,
    )
