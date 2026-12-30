# Sports Radar v0.1 — MVP Requirements

**Date:** 2026-12-31 · **Status:** Agreed scope for the first locally hosted prototype
**Inputs:** [data-sources.md](../discovery/data-sources.md), [api-validation.md](../discovery/api-validation.md)

## 1. Product statement

Sports Radar answers three questions for one person, across the sports they follow:

1. **What is coming up?** Today, the next seven days, and later.
2. **What should I care about, and why?** A ranked, explained shortlist, not a wall of fixtures.
3. **What has changed?** Relevant news linked to the teams, athletes and competitions you follow.

It is **not** a live-score app. Scores appear only as context (results and standings), never as a ticker.

## 2. Users and scope

| In v0.1 | Deferred |
|---|---|
| One local user, no login | Accounts, authentication, multi-user |
| Manual refresh only | Scheduled jobs, background polling, push notifications |
| Runs on `localhost` | Any deployment |
| Free, permitted data sources | Paid subscriptions, scraping, paid AI |

The design must not block multi-user later (see [system-design.md](../architecture/system-design.md) §9).

## 3. Review of research: what we can actually use today

| Sport | v0.1 data | Why | Evidence |
|---|---|---|---|
| **NFL** | **Real**: nflverse schedule CSV (keyless, CC-BY 4.0 data) | Permitted, keyless, contains this week's games and results | Tested 2026-12-31: 272 games for 2026, Week 17 upcoming |
| **F1** | **Real**: Jolpica (keyless, CC BY-NC-SA, non-commercial) | Permitted, keyless. **2027 calendar not yet published**, so it shows 2026 results and standings and no upcoming races | Tested: `2027.json` total 0 |
| **NBA** | **Real when `BALLDONTLIE_API_KEY` is set**, otherwise **labelled sample data** | `nba_api` / NBA endpoints are not viable: `cdn.nba.com` returns 403, `stats.nba.com` does not respond from this machine, and NBA.com terms limit downloads to "any single computer only for your personal, noncommercial use". BALLDONTLIE terms allow automated personal use | Tested 2026-12-31 |
| **Cricket** | **Labelled sample data** | CricketData.org needs a key and written permission (api-validation §4) | — |
| **MotoGP** | **Labelled sample data** | motogp.com terms unread; backend unofficial | — |
| MLB, Soccer, Tennis | Supported by the model; **no provider in v0.1** | Not in the initial preferences; MLB is off-season | — |
| **News** | **Real RSS** (BBC Sport, ESPN, Motorsport.com) with headline + feed summary + link | RSS is published for syndication; ESPN RSS terms permit display with credit and link-back | Tested in discovery |

> **Rule:** sample data is always flagged `is_mock = true`, shown with a visible **SAMPLE** badge, and never replaces or merges with real data.

## 4. Functional requirements

### 4.1 Home dashboard
- **FR-1** Show **Today**, **Next 7 days** and **Later** sections, bucketed by the user's time zone (default `Asia/Tokyo`).
- **FR-2** Show a **Must-watch** strip: the highest-importance upcoming events, each with its explanation.
- **FR-3** Show a **News** panel with relevant articles, newest first, each linked to its source.
- **FR-4** Show a **Refresh** button, the **last refreshed** time, and a per-provider status (ok / error / skipped, with message).
- **FR-5** Load instantly from the local database. No network calls on page load.

### 4.2 Sports navigation
- **FR-6** Filter by one sport or show all followed sports together.

### 4.3 Event cards
- **FR-7** Show sport, competition, participants, start date/time **in JST** (or the configured time zone), status, importance level, a one-line reason, and the data source plus freshness. Sample data carries a **SAMPLE** badge.
- **FR-8** Handle events without a confirmed start time ("time TBC"), multi-day events (Tests, race weekends), and postponed or cancelled events.

### 4.4 Preferences
- **FR-9** Edit followed sports (with an interest weight), favourite teams, favourite athletes, preferred competitions and time zone.
- **FR-10** Seed defaults: Golden State Warriors (NBA), India (cricket), NFL, F1, MotoGP. Stored as data, not code.

### 4.5 Importance engine
- **FR-11** Deterministic, rule-based score per event with **two separate components**: *personal relevance* and *sporting significance*.
- **FR-12** Sport-specific significance rules. An ordinary MLB regular-season game must not score like an NFL playoff game.
- **FR-13** Every score returns human-readable **reasons**, plus **limitations** where context is missing (e.g. "standings unavailable, playoff implications unknown").

### 4.6 News
- **FR-14** Ingest permitted RSS feeds on refresh. Store headline, feed-supplied summary, link, source and timestamp only.
- **FR-15** Link articles to teams, athletes and competitions by keyword matching. Tag categories (injury, trade/transfer, coaching, championship, announcement) by keywords.

### 4.7 Refresh
- **FR-16** Refresh runs each provider independently. One provider failing must not affect the others or delete cached data.
- **FR-17** Overlapping refreshes are rejected (HTTP 409) while one is running.
- **FR-18** Respect provider rate limits; fetch the smallest useful window.
- **FR-19** Record every refresh run and per-provider outcome.

## 5. Non-functional requirements
- **NFR-1** Start with two commands (backend, frontend) after a one-time install.
- **NFR-2** No credentials in the repository. Keys only via environment variables or a git-ignored `.env`.
- **NFR-3** All timestamps stored in UTC; conversion happens only at the edges.
- **NFR-4** Every displayed item can be traced to its data source; attribution shown where licences require it (nflverse, Jolpica, BALLDONTLIE disclaimer, RSS publishers).
- **NFR-5** Automated tests for normalization, importance rules, refresh isolation and the API.

## 6. Acceptance criteria (v0.1)

| # | Criterion | How it is verified |
|---|---|---|
| AC-1 | Frontend and backend launch locally | README steps; `uvicorn` + `npm run dev` |
| AC-2 | Dashboard shows upcoming events | Home page after first refresh shows NFL games |
| AC-3 | At least one real integration works | NFL (nflverse) and F1 (Jolpica) refresh with `ok` status |
| AC-4 | Multiple sports through one architecture | NFL, F1, NBA, cricket and MotoGP all appear through the same provider interface and API |
| AC-5 | Favourite teams and sports configurable | Preferences page saves and re-ranks the dashboard |
| AC-6 | Events shown in JST | Card times match the UTC source + 9 h; unit test on bucketing |
| AC-7 | Importance ranks and explains | Must-watch list ordered by score, with reasons; unit tests on cross-sport ordering |
| AC-8 | Refresh keeps cache on failure | Test: a failing provider leaves its previous events intact |
| AC-9 | Mock vs real clearly distinguished | `is_mock` in API; SAMPLE badge in UI; test that mock never overwrites real rows |
| AC-10 | Basic automated tests pass | `pytest` (backend), `npm run build` + type check (frontend) |
| AC-11 | README explains install, launch, use | README review |

## 7. Explicitly out of scope for v0.1
Live scores, push notifications, standings pages, player statistics, cross-provider event de-duplication, LLM summaries, mobile layout polish beyond a responsive grid, accounts.

## 8. Open decisions (non-blocking)
1. Get a free BALLDONTLIE key to switch NBA from sample to real.
2. Whether MotoGP and cricket stay as samples until a permitted provider is confirmed (assumed yes).
3. Which RSS feeds to keep long term (BBC terms still unverified for anything beyond personal use).
