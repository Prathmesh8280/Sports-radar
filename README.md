# Sports Radar

A personal sports intelligence dashboard that answers three questions:

1. **What's coming up?** Today, the next 7 days, later.
2. **What should I care about, and why?** Every event gets an explained importance score.
3. **What changed?** Headlines linked to your favourite teams and athletes.

It runs locally, refreshes only when you press **Refresh**, and uses only free, permitted data sources.

> **v0.1 prototype.** Single user, no login, local only. See [docs/product/mvp-requirements.md](docs/product/mvp-requirements.md).

## What data is real?

| Sport | v0.1 data | Notes |
|---|---|---|
| NFL | ✅ Real, from [nflverse](https://github.com/nflverse/nflverse-data) schedules (keyless) | Schedule, results, computed standings |
| Formula 1 | ✅ Real, from [Jolpica-F1](https://github.com/jolpica/jolpica-f1) (keyless, non-commercial) | The 2027 calendar isn't published yet, so no upcoming races until it is |
| NBA | ✅ Real **if you set `BALLDONTLIE_API_KEY`**, otherwise 🟪 sample | Free key at balldontlie.io |
| Cricket | 🟪 Sample | Waiting on CricketData.org key and permission ([why](docs/discovery/api-validation.md)) |
| MotoGP | 🟪 Sample | No permitted provider confirmed yet |
| News | ✅ Real RSS headlines (ESPN, BBC Sport, Motorsport.com) | Headline, summary and link only |

Sample data is **always** marked: a dashed card border, a **SAMPLE** badge, "(sample)" in the competition name, and `is_mock: true` in the API. It never mixes with or overwrites real data.

## Prerequisites

- Python 3.11+ (developed on 3.14)
- Node.js 20+ (developed on 22)

## Install (once)

```powershell
# Backend
cd backend
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
cd ..

# Frontend
cd frontend
npm install
cd ..
```

On macOS/Linux use `.venv/bin/python` instead of `.venv\Scripts\python`.

## Launch (two terminals)

```powershell
# Terminal 1: API on http://localhost:8000 (interactive docs at /docs)
cd backend
.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000

# Terminal 2: dashboard on http://localhost:3000
cd frontend
npm run dev
```

Open **http://localhost:3000** and press **↻ Refresh**. The first refresh takes about 10–30 seconds.

### Optional: real NBA data
Create `backend/.env` from `backend/.env.example` and set `BALLDONTLIE_API_KEY`, or set it in the terminal before starting the backend:

```powershell
$env:BALLDONTLIE_API_KEY = "<your key>"
```

Never commit keys. `.env` files are git-ignored.

## Using it

- **Home**: Must-watch, Today, Next 7 days, Later, Recent results, and a news panel. Times are shown in your time zone (JST by default).
- **Sport chips**: filter to one sport. The dot shows the data mode: green = real, pink = sample.
- **Event cards**: the "Why" line is the main reason. Expand the score line to see every reason, every limitation (missing context the engine refuses to guess), the source and its freshness.
- **Refresh**: fetches every provider independently. If one fails, its previous data stays and the error shows under "Last refresh".
- **⚙ Preferences**: followed sports and interest (1–5), favourite teams and athletes (with aliases), preferred competitions, time zone. Saving re-ranks immediately; no refresh needed.

## How it works (short version)

```
Next.js dashboard ──HTTP──▶ FastAPI ──▶ services (refresh · importance · news · dashboard)
                                    └─▶ providers (one adapter per source) ──▶ SQLite
```

- **Providers** turn one external source into normalized data and never touch the database. Swap a provider and nothing else changes. See `backend/app/providers/`.
- **Ingest** upserts through an external-ID crosswalk, so refreshing twice never duplicates anything.
- **Importance** = 0.55 × personal relevance + 0.45 × sporting significance, with sport-specific rules and written reasons. See `backend/app/services/importance.py`.

Full design: [system-design.md](docs/architecture/system-design.md) · [data-model.md](docs/architecture/data-model.md)

## Tests

```powershell
cd backend
.venv\Scripts\python -m pytest -q      # 27 tests: adapters, importance, refresh isolation, API

cd ..\frontend
npx tsc --noEmit; npm run lint; npm run build
```

## Resetting local data

The database is `backend/data/sports_radar.db`, which is git-ignored. Delete it to start fresh. It is recreated and re-seeded with the default preferences on the next backend start. v0.1 has no migrations, so delete it after schema changes too.

## Data attribution

NFL schedule data: nflverse (CC-BY 4.0). F1 data: Jolpica-F1 (CC BY-NC-SA 4.0, non-commercial). NBA data (when enabled): BALLDONTLIE, not official league data. News headlines link to their publishers (ESPN, BBC Sport, Motorsport.com). Personal, non-commercial use only. See [docs/discovery](docs/discovery/).

## Project docs

- Discovery: [data-sources.md](docs/discovery/data-sources.md), [api-validation.md](docs/discovery/api-validation.md)
- Product: [mvp-requirements.md](docs/product/mvp-requirements.md)
- Architecture: [system-design.md](docs/architecture/system-design.md), [data-model.md](docs/architecture/data-model.md)
- Feasibility scripts: [spikes/](spikes/)
