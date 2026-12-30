"""Ingest: write normalized provider bundles into the database.

Key ideas
  * Upsert through the `external_ref` crosswalk: (source, type, external_id) -> internal id.
    Running the same refresh twice updates rows instead of duplicating them.
  * Never delete events on refresh. If a provider later fails, what we have stays.
  * Participants belong to their event and are replaced as a set on each upsert.
  * Standings for a (competition, season, source) are replaced only when the
    provider actually returned standings for it.
"""
from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..db.models import (
    Athlete,
    Competition,
    Event,
    EventParticipant,
    ExternalRef,
    Season,
    Standing,
    Team,
)
from ..providers.base import ProviderBundle
from .timeutil import utcnow


class Ingestor:
    def __init__(self, session: Session, source_id: str, is_mock: bool) -> None:
        self.s = session
        self.source_id = source_id
        self.is_mock = is_mock
        self._ref_cache: dict[tuple[str, str], int] = {}

    # --- crosswalk -----------------------------------------------------------
    def _lookup(self, entity_type: str, external_id: str) -> int | None:
        key = (entity_type, external_id)
        if key in self._ref_cache:
            return self._ref_cache[key]
        ref = self.s.scalar(select(ExternalRef).where(
            ExternalRef.source_id == self.source_id,
            ExternalRef.entity_type == entity_type,
            ExternalRef.external_id == external_id,
        ))
        if ref:
            self._ref_cache[key] = ref.entity_id
            return ref.entity_id
        return None

    def _link(self, entity_type: str, external_id: str, entity_id: int) -> None:
        self.s.add(ExternalRef(source_id=self.source_id, entity_type=entity_type,
                               external_id=external_id, entity_id=entity_id))
        self._ref_cache[(entity_type, external_id)] = entity_id

    def _upsert(self, model, entity_type: str, external_id: str, values: dict):
        existing_id = self._lookup(entity_type, external_id)
        row = self.s.get(model, existing_id) if existing_id else None
        if row is None:
            row = model(**values)
            self.s.add(row)
            self.s.flush()  # assigns the internal id
            self._link(entity_type, external_id, row.id)
        else:
            for k, v in values.items():
                setattr(row, k, v)
        return row

    def _season(self, competition_id: int, label: str | None) -> int | None:
        if not label:
            return None
        row = self.s.scalar(select(Season).where(Season.competition_id == competition_id, Season.label == label))
        if row is None:
            row = Season(competition_id=competition_id, label=label)
            self.s.add(row)
            self.s.flush()
        return row.id

    # --- main entry ----------------------------------------------------------
    def ingest(self, bundle: ProviderBundle) -> int:
        """Upsert one bundle. Returns the number of events written."""
        now = utcnow()
        sport = bundle.sport
        comps = {c.external_id: self._upsert(Competition, "competition", c.external_id, dict(
            sport_id=sport, name=c.name, short_name=c.short_name, kind=c.kind)) for c in bundle.competitions}
        teams = {t.external_id: self._upsert(Team, "team", t.external_id, dict(
            sport_id=sport, name=t.name, short_name=t.short_name, abbreviation=t.abbreviation,
            aliases=t.aliases, conference=t.conference, division=t.division)) for t in bundle.teams}
        athletes = {}
        for a in bundle.athletes:
            team_id = teams[a.team_external_id].id if a.team_external_id in teams else None
            athletes[a.external_id] = self._upsert(Athlete, "athlete", a.external_id, dict(
                sport_id=sport, name=a.name, team_id=team_id, nationality=a.nationality))

        def team_id(ext: str | None) -> int | None:
            if not ext:
                return None
            if ext in teams:
                return teams[ext].id
            return self._lookup("team", ext)

        def athlete_id(ext: str | None) -> int | None:
            if not ext:
                return None
            if ext in athletes:
                return athletes[ext].id
            return self._lookup("athlete", ext)

        count = 0
        for e in bundle.events:
            comp = comps.get(e.competition_external_id)
            comp_id = comp.id if comp else self._lookup("competition", e.competition_external_id)
            if comp_id is None:
                raise ValueError(f"event {e.external_id} references unknown competition {e.competition_external_id}")
            row: Event = self._upsert(Event, "event", e.external_id, dict(
                sport_id=sport, competition_id=comp_id, season_id=self._season(comp_id, e.season_label),
                name=e.name, stage=e.stage, round_label=e.round_label, start_utc=e.start_utc,
                end_utc=e.end_utc, start_time_known=e.start_time_known, status=e.status, venue=e.venue,
                result_summary=e.result_summary, extra=e.extra, source_id=self.source_id,
                is_mock=self.is_mock, fetched_at=now, updated_at=now,
            ))
            # Delete the old participant set and flush BEFORE inserting the new one;
            # otherwise SQLAlchemy may insert first and trip the unique constraint.
            if row.participants:
                row.participants.clear()
                self.s.flush()
            row.participants.extend(
                EventParticipant(role=p.role, display_name=p.display_name, team_id=team_id(p.team_external_id),
                                 athlete_id=athlete_id(p.athlete_external_id), score=p.score,
                                 position=p.position, is_winner=p.is_winner)
                for p in e.participants
            )
            count += 1

        if bundle.standings and bundle.replace_standings:
            keys = {(s.competition_external_id, s.season_label) for s in bundle.standings}
            for comp_ext, season_label in keys:
                comp_id = comps[comp_ext].id if comp_ext in comps else self._lookup("competition", comp_ext)
                season_id = self._season(comp_id, season_label)
                self.s.execute(delete(Standing).where(
                    Standing.competition_id == comp_id, Standing.season_id == season_id,
                    Standing.source_id == self.source_id))
            for st in bundle.standings:
                comp_id = comps[st.competition_external_id].id if st.competition_external_id in comps \
                    else self._lookup("competition", st.competition_external_id)
                self.s.add(Standing(
                    competition_id=comp_id, season_id=self._season(comp_id, st.season_label),
                    group_label=st.group_label, team_id=team_id(st.team_external_id),
                    athlete_id=athlete_id(st.athlete_external_id), display_name=st.display_name,
                    position=st.position, played=st.played, wins=st.wins, losses=st.losses, draws=st.draws,
                    points=st.points, is_computed=st.is_computed, extra=st.extra,
                    source_id=self.source_id, fetched_at=now,
                ))
        self.s.flush()
        return count


def purge_mock_events(session: Session, sports: frozenset[str]) -> int:
    """Remove sample events for sports that now have a real provider.

    Only ever touches is_mock rows, so real data is never affected.
    """
    if not sports:
        return 0
    ids = list(session.scalars(select(Event.id).where(Event.is_mock.is_(True), Event.sport_id.in_(sports))))
    if not ids:
        return 0
    session.execute(delete(EventParticipant).where(EventParticipant.event_id.in_(ids)))
    session.execute(delete(Event).where(Event.id.in_(ids)))
    session.execute(delete(ExternalRef).where(
        ExternalRef.source_id == "sample", ExternalRef.entity_type == "event", ExternalRef.entity_id.in_(ids)))
    return len(ids)
