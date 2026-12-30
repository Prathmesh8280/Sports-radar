# Sports Radar

A personal sports intelligence dashboard that answers three questions:

1. **What's coming up?** Today, the next 7 days, later.
2. **What should I care about, and why?** Every event gets an explained importance score.
3. **What changed?** Headlines linked to your favourite teams and athletes.

It runs locally, refreshes only when you press **Refresh**, and uses only free, permitted data sources.

> **v0.2 prototype.** Single user, no login, local only. See [docs/product/mvp-requirements.md](docs/product/mvp-requirements.md).

## What data is real?

Every default source is **free and needs no API key and no registration**. Research and validation: [docs/discovery/real-data-sources.md](docs/discovery/real-data-sources.md).

| Sport | Data | Source | Limits |
|---|---|---|---|
| NBA | ✅ Real | [FixtureDownload](https://fixturedownload.com) | Full regular season with final scores. No standings; play-in and playoffs appear once published |
| NFL | ✅ Real | [nflverse](https://github.com/nflverse/nflverse-data) | Schedule, results, computed division standings |
| MLB | ✅ Real | [MLB Stats API](https://statsapi.mlb.com) (official) | Spring training, regular season, postseason. Individual non-commercial use only (MLBAM) |
| Soccer | ✅ Real | FixtureDownload | Premier League, La Liga, Bundesliga, Serie A, Ligue 1, Champions League. Configurable |
| Cricket | ✅ Real (partial) | FixtureDownload | **Big Bash League only.** International cricket, including India, has no validated free source |
| Formula 1 | ✅ Real | [Jolpica-F1](https://github.com/jolpica/jolpica-f1) | The 2027 calendar isn't published yet, so there are no upcoming races until it is |
| MotoGP | ✅ Real | [TheSportsDB](https://www.thesportsdb.com) (public free key) | First ~7 rounds of a season; race times show "Time TBC" |
| Tennis | ❌ None | — | No validated free source |
| News | ✅ Real RSS | ESPN, BBC Sport, Motorsport.com | Headline, summary and link only |

**Data status** on the dashboard shows, per sport, whether data is *Real*, *Stale* (the last refresh failed or is more than 24 h old, so saved data is shown), *Unavailable* (the source has never returned data), *Not refreshed yet*, *Sample only* or *No source*. Failed sources are listed in red after each refresh.

**Sample data** (labelled placeholders) is now only used if a real provider is switched off. It is **hidden by default**: tick *Show sample data* to see it. When shown, it is always marked with a dashed border, a **SAMPLE** badge, and `is_mock: true` in the API.

## Run it on Windows

### Prerequisites (install once)

- **Python 3.11 or newer**: <https://www.python.org/downloads/windows/>. During setup, tick *Add python.exe to PATH*. Check with `python --version`.
- **Node.js 20 or newer (LTS)**: <https://nodejs.org>. Check with `node --version`.
- **Git**, to clone the repository.

### First-time setup

Open **PowerShell** and run:

```powershell
git clone https://github.com/Prathmesh8280/Sports-radar.git
cd Sports-radar

# Backend: create a virtual environment and install packages
cd backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
cd ..

# Frontend: install packages
cd frontend
npm install
cd ..
```

No `.env` file is needed. All default sources are keyless.

### Start it (two PowerShell windows)

**Window 1: backend** (API on http://localhost:8000; interactive docs at http://localhost:8000/docs)

```powershell
cd Sports-radar\backend
.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
```

Wait for `Uvicorn running on http://127.0.0.1:8000`.

**Window 2: frontend** (dashboard on http://localhost:3000)

```powershell
cd Sports-radar\frontend
npm run dev
```

Open **http://localhost:3000** and press **↻ Refresh**. The first refresh fetches every source and takes about 20–40 seconds. After that, opening the page reads only the local database.

To stop either server, press `Ctrl+C` in its window.

> **Tips**
> - Using **Command Prompt** instead of PowerShell? The same commands work.
> - If PowerShell blocks `npm` with an execution-policy error, run `npm.cmd run dev` instead.
> - Add `--reload` to the uvicorn command while editing backend code.
> - Port in use? Change `--port 8000`, and set `NEXT_PUBLIC_API_BASE=http://localhost:<port>` for the frontend.

### Optional settings

Copy `backend\.env.example` to `backend\.env` and uncomment what you need:

| Variable | Default | Purpose |
|---|---|---|
| `SPORTS_RADAR_NBA_PROVIDER` | `fixturedownload` | Set to `balldontlie` to use BALLDONTLIE instead (only one NBA source runs at a time, so games never appear twice) |
| `BALLDONTLIE_API_KEY` | empty | Free key from balldontlie.io, needed when the NBA provider is `balldontlie` |
| `SPORTS_RADAR_SOCCER_LEAGUES` | `epl,la-liga,bundesliga,serie-a,ligue-1,champions-league` | Also available: `europa-league` |
| `THESPORTSDB_API_KEY` | `123` (public free key) | A Premium key removes the MotoGP 15-event limit |

Never commit keys. `.env` files are git-ignored.

## Using it

- **Home**: Must-watch, Today, Next 7 days, Later, Recent results, a news panel, and Data status. Times are in your time zone (JST by default).
- **Sport chips**: followed sports first; the others (for example Soccer and MLB) are dimmer but still clickable. The dot shows data status: green = real, amber = stale, red = unavailable, blue = not refreshed yet, pink = sample only, grey = no source.
- **Competition chips**: appear when a sport has several competitions (for example the soccer leagues).
- **Later**: up to 60 days ahead, plus the next known event of any sport between seasons (for example the first MotoGP race in March).
- **Event cards**: the "Why" line is the main reason. Expand the score line to see every reason, every limitation (missing context the engine refuses to guess), the source and its freshness. "In progress" is inferred from the start time for sources without live status, and "Result pending" means the game should have finished but the source hasn't published a score yet.
- **Refresh**: fetches every provider independently. If one fails, its saved data stays, the sport is marked *Stale*, and the error is shown in red.
- **⚙ Preferences**: followed sports and interest (1–5), favourite teams and athletes (with aliases), preferred competitions, time zone. Saving re-ranks immediately; no refresh needed.

## How it works (short version)

```
Next.js dashboard ──HTTP──▶ FastAPI ──▶ services (refresh · importance · news · dashboard)
                                    └─▶ providers (one adapter per source) ──▶ SQLite
```

- **Providers** turn one external source into normalized data and never touch the database. Swap a provider and nothing else changes. See `backend/app/providers/` (`registry.py` lists which ones run).
- **Ingest** upserts through an external-ID crosswalk, so refreshing twice never duplicates anything.
- **Importance** = 0.55 × personal relevance + 0.45 × sporting significance, with sport-specific rules and written reasons. See `backend/app/services/importance.py`.

Full design: [system-design.md](docs/architecture/system-design.md) · [data-model.md](docs/architecture/data-model.md)

## Tests

```powershell
cd backend
.venv\Scripts\python.exe -m pytest -q   # 49 tests: adapters, parsing, time zones, importance, refresh isolation, API

cd ..\frontend
npx tsc --noEmit; npm run lint; npm run build
```

## Resetting local data

The database is `backend/data/sports_radar.db`, which is git-ignored. Delete it to start fresh. It is recreated and re-seeded with the default preferences on the next backend start. There are no migrations yet, so delete it after schema changes too.

## Data attribution and licences

- NBA, soccer and Big Bash fixtures: FixtureDownload.com. Free; accuracy not warranted.
- NFL schedule data: nflverse (CC-BY 4.0).
- MLB data © MLB Advanced Media, L.P. Individual, non-commercial, non-bulk use only.
- F1 data: Jolpica-F1 (CC BY-NC-SA 4.0, non-commercial).
- MotoGP calendar: TheSportsDB.com. Free tier is for development and testing; a published app needs Premium.
- NBA via BALLDONTLIE (optional): not official league data.
- News headlines link to their publishers (ESPN, BBC Sport, Motorsport.com).

**Personal, non-commercial use only.** Making this public or commercial would need permission or paid plans from several of these sources. See [docs/discovery/real-data-sources.md](docs/discovery/real-data-sources.md).

## Project docs

- Discovery: [data-sources.md](docs/discovery/data-sources.md), [api-validation.md](docs/discovery/api-validation.md), [real-data-sources.md](docs/discovery/real-data-sources.md)
- Product: [mvp-requirements.md](docs/product/mvp-requirements.md)
- Architecture: [system-design.md](docs/architecture/system-design.md), [data-model.md](docs/architecture/data-model.md)
- Feasibility scripts: [spikes/](spikes/)
