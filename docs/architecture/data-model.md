# Sports Radar v0.1 — Data Model

**Date:** 2026-12-31 · Implemented in `backend/app/db/models.py` (SQLAlchemy 2.0, SQLite)

## 1. Principles

1. **Internal IDs everywhere, provider IDs in a crosswalk.** No table uses a provider's ID as its key. This makes providers swappable and allows several providers per entity later.
2. **UTC only.** All datetimes are stored as naive UTC. Display time zone is a user preference.
3. **A common core with a JSON `extra` column** for sport-specific facts, instead of one table per sport.
4. **Every row knows its source and age** (`source_id`, `fetched_at`), and whether it is sample data (`is_mock`).
5. **Upsert, never delete on refresh.** A failing provider cannot erase what we already have.
6. **Smallest schema that works.** Deliberate simplifications are listed in §5.

## 2. Entity overview

```
sport 1─* competition 1─* season
sport 1─* team            sport 1─* athlete (team optional)
competition/season 1─* event 1─* event_participant *─1 team | athlete
competition/season 1─* standing *─1 team | athlete
data_source 1─* (event, standing, news_article, external_ref, refresh_provider_result)
external_ref: (source, entity_type, external_id) → internal id
news_article 1─* news_link → team | athlete | competition | event
user_profile 1─1 preferences (JSON document, validated by Pydantic)
refresh_run 1─* refresh_provider_result
```

## 3. Tables

### Reference
| Table | Key columns | Notes |
|---|---|---|
| `sport` | `id` (slug PK: `nba`, `nfl`, `mlb`, `cricket`, `f1`, `motogp`, `soccer`, `tennis`), `name`, `kind` (`team`, `motorsport`, `individual`) | Seeded. Slug PK is fine: these are our own stable identifiers, not provider IDs |
| `data_source` | `id` (slug), `name`, `url`, `licence`, `attribution`, `is_mock`, `last_success_at`, `last_error` | One row per provider or feed. Drives attribution and freshness |
| `external_ref` | `source_id`, `entity_type`, `external_id`, `entity_id` · **unique (source_id, entity_type, external_id)** | The crosswalk. Duplicate prevention lives here |

### Sports structure
| Table | Key columns | Notes |
|---|---|---|
| `competition` | `id`, `sport_id`, `name`, `short_name`, `kind` (`league`, `tournament`, `series`, `championship`) | NFL, Formula 1 World Championship, IPL, a Test series |
| `season` | `id`, `competition_id`, `label` (`2026`, `2026-27`), `start_date`, `end_date` · unique (competition_id, label) | |
| `team` | `id`, `sport_id`, `name`, `short_name`, `abbreviation`, `aliases` (JSON), `conference`, `division` | Aliases help news linking ("Dubs", "GSW") |
| `athlete` | `id`, `sport_id`, `name`, `team_id` (nullable), `nationality` | Drivers, riders, tennis players, cricketers |

### Events and results
| Table | Key columns | Notes |
|---|---|---|
| `event` | `id`, `sport_id`, `competition_id`, `season_id`, `name`, `stage`, `round_label`, `start_utc`, `end_utc` (nullable), `start_time_known`, `status`, `venue`, `result_summary`, `extra` (JSON), `source_id`, `is_mock`, `fetched_at`, `updated_at` | `status` ∈ `scheduled`, `live`, `final`, `postponed`, `cancelled`, `tbd` |
| `event_participant` | `id`, `event_id`, `role` (`home`, `away`, `entrant`, `side`), `team_id` (nullable), `athlete_id` (nullable), `display_name`, `score` (text), `position` (int), `is_winner` · unique (event_id, role, display_name) | Many `entrant` rows for a race. `score` is text so "287/6" (cricket) and "24" (NFL) both fit |
| `standing` | `id`, `competition_id`, `season_id`, `group_label`, `team_id`/`athlete_id`, `display_name`, `position`, `played`, `wins`, `losses`, `draws`, `points`, `is_computed`, `extra` (JSON), `source_id`, `fetched_at` | `is_computed` marks standings we derived ourselves (e.g. NFL from results) |

### News
| Table | Key columns | Notes |
|---|---|---|
| `news_article` | `id`, `source_id`, `guid` · unique (source_id, guid), `title`, `summary`, `url`, `published_utc`, `sport_id` (nullable), `categories` (JSON), `is_mock`, `fetched_at` | Headline + feed summary + link only |
| `news_link` | `article_id`, `entity_type` (`team`, `athlete`, `competition`, `event`), `entity_key`, `reason` · unique (article_id, entity_type, entity_key) | Why the article is relevant. `entity_key` is text (the internal id as a string) so links can later point at things that are not rows yet. Favourite matching is done at read time against current preferences |

### User and operations
| Table | Key columns | Notes |
|---|---|---|
| `user_profile` | `id`, `display_name`, `preferences` (JSON), `updated_at` | One row in v0.1. Preferences schema below |
| `refresh_run` | `id`, `started_at`, `finished_at`, `status` (`running`, `ok`, `partial`, `failed`) | |
| `refresh_provider_result` | `id`, `run_id`, `source_id`, `status` (`ok`, `error`, `skipped`), `message`, `events_upserted`, `duration_ms` | Shown in the UI |

### Preferences document (Pydantic `Preferences`)
```json
{
  "timezone": "Asia/Tokyo",
  "sports": [{"sport": "nfl", "followed": true, "interest": 4}, ...],
  "favorite_teams": [{"sport": "nba", "name": "Golden State Warriors", "aliases": ["Warriors", "GSW"]}],
  "favorite_athletes": [{"sport": "f1", "name": "Max Verstappen"}],
  "preferred_competitions": [{"sport": "cricket", "name": "ICC World Test Championship"}]
}
```
Favourites are stored **by name and aliases, not internal ID**. A favourite can exist before any provider has loaded that team (India cricket is followed even though only sample data exists), and survives a provider swap. Matching is case-insensitive against team names, abbreviations and aliases within the same sport.

## 4. How the requirements map to the model

| Concern | Handled by |
|---|---|
| Internal vs external IDs | Integer PKs + `external_ref` crosswalk |
| UTC storage, JST display | Naive UTC columns; `preferences.timezone`; conversion in `timeutil.py` and the frontend |
| Multi-day events | `event.end_utc` (Test match, race weekend) |
| Motorsport, many participants | `event_participant` rows with `role = entrant` and `position` |
| Postponed / cancelled | `event.status`; providers map their codes |
| Unknown start time | `event.start_time_known = false` |
| Data freshness | `fetched_at` on rows, `data_source.last_success_at` |
| Duplicate prevention | Unique crosswalk; unique (source, guid) for news; unique participant key |
| Source attribution | `source_id` on every row; `data_source.attribution` shown in UI |
| Mock vs real | `is_mock` on event and news; source `sample` |

## 5. Deliberate simplifications (and when to revisit)

| Simplification | Why | Revisit when |
|---|---|---|
| **No separate `result` table.** Results are `event.status = final` + participant `score`/`position`/`is_winner` + `result_summary` | One place to read an event; enough for "who won" | Detailed scorecards or per-session motorsport results are needed |
| **Importance assessments are not stored.** They are computed per request and returned as a value object (`personal`, `significance`, `total`, `level`, `reasons`, `limitations`, `rules_version`) | Always consistent with current preferences; no invalidation logic | We need history ("why was this must-watch last week?") or expensive models |
| **Preferences as one JSON document** | Simple editing, schema enforced by Pydantic | Many users need to query "who follows X" |
| **No cross-provider merging** of the same event or team | One provider per sport in v0.1 | A second provider is added for the same sport |
| **No Alembic migrations** | Schema still changing | Before v0.2 or once real history matters |
| **Motorsport sessions** (practice, qualifying, sprint) kept in `event.extra.sessions`, not as separate events | Users mainly care about the race | A user wants qualifying alerts |
