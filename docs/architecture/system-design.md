# Sports Radar v0.1 — System Design

**Date:** 2026-12-31 · Companion docs: [mvp-requirements.md](../product/mvp-requirements.md), [data-model.md](data-model.md)

> **v0.2 update (2026-12-31).** The architecture is unchanged; only the provider list grew. Real keyless providers now cover NBA (FixtureDownload), soccer (FixtureDownload), cricket (Big Bash League via FixtureDownload), MLB (MLB Stats API) and MotoGP (TheSportsDB free key). BALLDONTLIE became an opt-in NBA alternative (`SPORTS_RADAR_NBA_PROVIDER`).
>
> Other changes:
> - At most one real provider per sport is active.
> - The dashboard shows events only from active providers, and hides sample data unless asked.
> - Bundles can carry `warnings`, which mark a provider "partial".
> - Each sport reports a data status: real, stale, unavailable, pending, sample or none.
>
> Validation: [real-data-sources.md](../discovery/real-data-sources.md). Sections below describe v0.1 and are kept for the design rationale.

## 1. Big picture

```
┌──────────────────────────┐        HTTP (JSON)        ┌──────────────────────────────────────────┐
│  Next.js (TypeScript,    │  /api/* proxied by Next   │  FastAPI (Python)                        │
│  Tailwind) dashboard     │ ────────────────────────▶ │                                          │
│  localhost:3000          │                           │  api/        routes, request/response    │
└──────────────────────────┘                           │  services/   refresh · importance ·      │
                                                       │              news · preferences · dashboard│
                                                       │  providers/  one adapter per source      │
                                                       │  db/         SQLAlchemy models + SQLite  │
                                                       │  localhost:8000                          │
                                                       └───────┬───────────────────┬──────────────┘
                                                               │ on Refresh only   │
                                                ┌──────────────▼──┐   ┌────────────▼────────────┐
                                                │ nflverse, Jolpica│   │ RSS feeds (BBC, ESPN,  │
                                                │ BALLDONTLIE, mock│   │ Motorsport.com)        │
                                                └──────────────────┘   └─────────────────────────┘
```

**Request flow on page load:** browser → Next.js page → `GET /api/dashboard` → FastAPI reads SQLite → scores events with the importance engine → JSON. **No external calls.**

**Request flow on Refresh:** `POST /api/refresh` → refresh service takes a lock → runs each provider adapter in turn → each returns a *normalized bundle* → ingest service upserts into SQLite → records the outcome → returns per-provider status.

## 2. Stack decisions (and the challenge you asked for)

| Choice | Decision | Alternatives considered | Trade-off |
|---|---|---|---|
| Frontend | **Next.js + TypeScript + Tailwind** (kept) | FastAPI + Jinja templates + HTMX (one process, no Node) | HTMX would be **simpler**: one language, one process. Kept Next.js because you want to learn it, the dashboard will grow interactive (filters, preferences), and a typed client is a solid base for a future public product. Cost: two processes and a Node toolchain |
| Backend | **FastAPI** (kept) | Flask; Django | FastAPI pairs natively with Pydantic, generates OpenAPI docs at `/docs`, and handles async I/O for provider calls. Django is too heavy for this; Flask needs more glue |
| Database | **SQLite** via **SQLAlchemy 2.0 ORM** | Raw `sqlite3`; SQLModel; Postgres | SQLite is a file, zero setup, enough for one user. SQLAlchemy adds a dependency but makes a later move to Postgres a configuration change and keeps SQL injection out by construction. SQLModel mixes ORM and API models, which hides the boundary you should learn |
| Migrations | **None in v0.1** (`create_all` + "delete the DB file" during prototyping) | Alembic | Alembic is the right tool once the schema settles or real data must be preserved. Adding it now is overhead. **Revisit before v0.2** |
| Validation | **Pydantic v2** for API schemas, preferences and provider DTOs | dataclasses | Pydantic validates untrusted provider data and user input at the edges |
| HTTP client | **httpx** (async) | requests | Async fits FastAPI; timeouts and test transports are built in |
| Config | Environment variables (optional git-ignored `.env`) + preferences stored in the DB | YAML file | Keys belong in env; preferences are user data and editable in the UI, so they live in the DB |
| Refresh | **Synchronous request** that runs providers and returns when done (~5–20 s) | Background task + polling | Simpler, no job infrastructure, and you asked for no background jobs. The UI shows a spinner. Revisit if a provider gets slow |
| Tests | **pytest** (backend), **TypeScript + `next build`** (frontend) | Jest/Vitest, Playwright | Most logic (normalization, importance, refresh) lives in Python, so that is where tests pay off. UI tests deferred |

**One thing I would simplify further if learning Next.js were not a goal:** serve the dashboard from FastAPI with HTMX. The rest of the architecture would not change, because the frontend only talks to the JSON API.

## 3. Module responsibilities

```
backend/app/
  main.py              FastAPI app, CORS, router registration, DB init + seeding on startup
  config.py            Settings from environment (API keys, DB path, feed list)
  db/
    models.py          SQLAlchemy tables (see data-model.md)
    session.py         engine + session factory
    seed.py            sports, data sources, default preferences
  providers/
    base.py            Provider interface + normalized DTOs (the contract)
    nfl_nflverse.py    NFL schedule/results CSV → DTOs
    f1_jolpica.py      F1 races, results, standings → DTOs
    nba_balldontlie.py NBA games (optional; needs BALLDONTLIE_API_KEY)
    fixturedownload.py v0.2: NBA, soccer, Big Bash League (one parser, one provider per sport)
    mlb_statsapi.py    v0.2: MLB schedule and results
    motogp_thesportsdb.py v0.2: MotoGP calendar (free-tier limits documented)
    sample.py          Clearly labelled sample data, only for sports with no real provider
    registry.py        Which providers are active, given config
  services/
    ingest.py          Upsert DTOs into the DB using external-ID crosswalks
    refresh.py         Orchestrates providers, lock, isolation, run history
    importance.py      Deterministic, sport-specific scoring with reasons
    news.py            RSS fetch/parse + entity linking + category tagging
    preferences.py     Load/save validated preferences
    dashboard.py       Assembles Today / 7 days / Later / Must-watch / News
    timeutil.py        UTC ↔ user time zone helpers
  api/
    routes.py          HTTP endpoints
    schemas.py         Pydantic response/request models
frontend/src/
  app/page.tsx              Home dashboard
  app/preferences/page.tsx  Preferences editor
  components/               EventCard, SportFilter, NewsList, RefreshBar, ...
  lib/api.ts                Typed API client
  lib/time.ts               Time-zone formatting (Intl.DateTimeFormat)
```

**Dependency rule:** `api → services → (providers, db)`. Providers never touch the database, and the frontend never knows which provider produced an event. That is what makes providers interchangeable.

## 4. The provider contract

```python
class Provider(Protocol):
    id: str                 # "nflverse", "jolpica", "balldontlie", "sample"
    sports: list[str]       # sport slugs this adapter serves
    is_mock: bool
    def available(self) -> tuple[bool, str]: ...      # e.g. False, "BALLDONTLIE_API_KEY not set"
    async def fetch(self, client: httpx.AsyncClient, ctx: FetchContext) -> ProviderBundle: ...
```

A `ProviderBundle` holds **normalized DTOs**: `CompetitionDTO`, `TeamDTO`, `AthleteDTO`, `EventDTO` (with `ParticipantDTO`s), `StandingDTO`. Each carries the provider's **external ID**, never an internal one.

**Common core, sport-specific extension.** Every `EventDTO` has the fields every sport shares: start time, status, competition, stage, participants. Sport-specific facts go in a typed `extra` dict that the importance engine reads per sport:

| Sport | `extra` examples |
|---|---|
| NFL | `week`, `div_game`, `game_type` (REG/WC/DIV/CON/SB) |
| F1 / MotoGP | `round`, `circuit`, `country`, `total_rounds`, `sessions` |
| Cricket | `format` (Test/ODI/T20I/T20), `series`, `day_count`, `is_wtc` |
| NBA | `postseason`, `period`, `nba_cup` |

This avoids forcing a race with 20 entrants, a five-day Test and a 48-minute game into one rigid shape, while still letting the dashboard treat them all as "events". Participants are a list with a `role` (`home`, `away`, `entrant`, `side`), so motorsport simply has many `entrant` rows.

**Why a Protocol and not a base class?** Adapters share no behaviour, only a shape. A Protocol keeps them independent and easy to fake in tests.

## 5. Normalization and identity

- Every stored entity gets an **internal integer ID**. Provider IDs live in an `external_ref` crosswalk table: `(source, entity_type, external_id) → internal id`, unique per source.
- **Upsert rule:** look up the crosswalk. If found, update the row. If not, create the row and the crosswalk. Re-running a refresh never creates duplicates.
- **Teams across providers:** v0.1 does not merge the same team from two providers (only one provider per sport). The crosswalk makes merging possible later without schema changes.
- **Mock isolation:** sample rows use source `sample`, `is_mock = true`, and their own external IDs, so they can never overwrite real rows. When a real NBA provider is available, NBA sample events are not generated.

## 6. Time handling

- Store **naive UTC datetimes** in SQLite (SQLite has no time-zone type). The API always returns ISO-8601 with `Z`.
- Providers convert at the boundary. nflverse publishes `gameday` + `gametime` in **US Eastern**, so the adapter converts with `zoneinfo("America/New_York")`, which handles DST. Jolpica gives UTC.
- Events without a confirmed time set `start_time_known = false`. The UI shows "Time TBC" and buckets by date.
- Day buckets (Today / Next 7 days) are computed **in the user's time zone** on the backend, so tests cover them. The frontend formats times with `Intl.DateTimeFormat` and the preference time zone.
- Multi-day events (Tests, race weekends) have `end_utc`. They count as "today" if today falls between start and end.

## 7. Importance engine

**Two components, scored 0–100 independently:**

1. **Personal relevance**: favourite team or athlete involved (+60), preferred competition (+20), followed sport (+20 × interest weight, 1–5 scaled). Unfollowed sports are hidden by default.
2. **Sporting significance**: sport-specific rules, e.g.
   - NFL: regular season 35 → late season +10, divisional game +10, both teams with winning records (computed) +10; Wild Card 70, Divisional 80, Conference 90, Super Bowl 100.
   - MLB: regular season 15 (162-game season); postseason 70–100.
   - NBA: regular 25; play-in 60; playoffs 70–95.
   - F1/MotoGP: Grand Prix 55; season finale +15; championship still mathematically open in the last three rounds +20 (from standings).
   - Cricket: Test 40, ODI 30, T20I 30, T20 league 25; knockouts 70–90; finals 100.

**Combined score** = `0.55 × personal + 0.45 × significance`. Levels: **Must-watch ≥ 70**, **High ≥ 50**, **Medium ≥ 30**, else **Low**. Must-watch also requires personal relevance > 0, so a big event in a sport you don't follow never jumps the queue.

**Explanations:** every rule that fires appends a reason ("Golden State Warriors are a favourite team", "Divisional rivalry"). Missing context appends a **limitation** ("No standings from this source, playoff implications unknown"). The engine never invents significance.

**Rules are data.** Each sport's numbers live in one table in `importance.py` with a `RULES_VERSION`. Changing a weight is a one-line edit, and tests pin the behaviour.

**Computed on read, not stored.** Scoring ~hundreds of events takes milliseconds and stays consistent with the latest preferences. Persisting assessments (for history or audit) is deferred (see data-model.md).

## 8. News pipeline

1. Feed list in config (BBC Sport F1, ESPN NFL/NBA, Motorsport.com MotoGP, BBC cricket).
2. Fetch each feed (independent failures), parse with the standard library XML parser.
3. Upsert by `(source, guid)`, so duplicates are impossible.
4. **Entity linking:** match the title and summary against known team names, aliases, athletes and competitions. Store links with the match reason.
5. **Category tagging:** keyword rules (injury, trade/transfer/signing, coach/fired/hired, title/champion, announcement).
6. **Relevance** = links to favourites (high), followed sport (medium), else hidden.
7. Store and display **headline, feed summary, link, source, timestamp** only. Never fetch article pages.

## 9. Refresh behaviour

- `POST /api/refresh` → if a refresh is running, return **409**.
- Providers run one after another with their own timeout and rate limit. Each result is recorded in `refresh_run` / `refresh_provider_result`.
- A provider failure is caught and recorded. **Its previously stored data is untouched**, because ingest only upserts and never deletes.
- `data_source.last_success_at` drives the freshness label on cards ("Updated 2 h ago").
- **Why one process-level `asyncio.Lock`:** enough for a single-process local app. Multi-user or multi-worker would need a DB-row lock or a job queue (§10).

## 10. Path to multi-user (not built, not blocked)

| Concern | v0.1 | Later |
|---|---|---|
| Users | One implicit `user_profile` row (id 1) | Auth + many rows; preferences already keyed by user |
| Importance | Computed per request from that user's preferences | Same code path, other user IDs |
| Shared data | Events, teams, news shared by all users | Unchanged: fetch once, serve many |
| Refresh | Process lock, manual | DB lock or job queue; per-provider schedules |
| DB | SQLite | Postgres via SQLAlchemy URL change + Alembic |
| Licensing | Personal-use sources | Licensed feeds (discovery report §7) |

## 11. Assumptions and risks

| # | Assumption / risk | Impact | Mitigation |
|---|---|---|---|
| 1 | nflverse `gametime` is US Eastern | Wrong JST times | Unit test with a known game; spot-check against NFL.com manually |
| 2 | BALLDONTLIE response shape matches the docs (not yet validated with a key) | NBA adapter may need fixes | Adapter isolated; tests use the documented shape; sample fallback labelled |
| 3 | F1 2027 calendar appears in Jolpica before the season | No upcoming F1 events until then | Dashboard shows "No upcoming events published by source" |
| 4 | RSS feeds stay available | Empty news panel | Per-feed status; sample articles only if *all* feeds fail, labelled |
| 5 | Keyword entity linking misfires ("Giants" = NFL or MLB) | Wrong news links | Match within the article's sport only; aliases per team; accept noise in v0.1 |
| 6 | SQLite schema changes during prototyping | Local DB must be recreated | Documented "delete `data/sports_radar.db`"; Alembic before v0.2 |
| 7 | Licences are personal/non-commercial | Blocks public release | Unchanged from discovery; attribution shown in UI |

## 12. Implementation plan

| Step | Deliverable | Test |
|---|---|---|
| 1 | Backend skeleton, config, DB models, seed | App starts; tables created |
| 2 | Provider contract + nflverse adapter | Parsing test on a synthetic CSV, ET→UTC test |
| 3 | Ingest/upsert + refresh orchestration | Idempotency test; failure-isolation test; 409 test |
| 4 | Jolpica F1 adapter, sample provider, BALLDONTLIE adapter | Parsing tests with synthetic payloads |
| 5 | Importance engine | Cross-sport ordering and explanation tests |
| 6 | News ingestion and linking | RSS parse + linking tests |
| 7 | Dashboard + preferences API | API tests with a temp DB |
| 8 | Next.js dashboard + preferences page | Type check + production build; manual run |
| 9 | README, end-to-end manual check | Real refresh against live sources |
