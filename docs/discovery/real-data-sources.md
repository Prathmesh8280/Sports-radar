# Real Data Sources: Validation Report (v0.2)

**Date:** 2026-12-31
**Goal:** replace sample data with real fixtures from free sources, preferring sources that need no key and no registration.
**Method:** for each candidate, read the documentation and terms, made real HTTP requests with an honest User-Agent (`SportsRadar/0.1 (personal, non-commercial; local prototype)`), checked the response structure, and cross-checked the data against a second source where possible. No access restriction was bypassed: a 403 was recorded as a 403, not retried with a browser User-Agent.

## Summary

| Source | Keyless | Result | Used for |
|---|---|---|---|
| FixtureDownload | ✅ | ✅ **Validated** | NBA, soccer (6 competitions), cricket (Big Bash League) |
| MLB Stats API | ✅ | ✅ **Validated** | MLB |
| TheSportsDB (free key `123`) | ✅ public key, no signup | ✅ **Validated, with limits** | MotoGP |
| NBA.com CDN / nba_api | ✅ | ❌ Blocked (403 / timeout) | — |
| SportScore | ❌ | ❌ Website 403; API needs a RapidAPI key (401) | — |
| Open Sports Cal | — | ❌ No such service found; the domain belongs to an unrelated business | — |
| SportsDataverse | ✅ | ❌ Not suitable: analytics releases, no upcoming fixtures for these sports | — |
| SportsData MCP | — | ❌ Not a data source: an MCP server wrapping other providers, for AI chat clients | — |
| BALLDONTLIE | ❌ key | Kept as an **optional** NBA provider | NBA (opt-in) |

Sports now on real data: **NBA, NFL, MLB, cricket (Big Bash League only), F1, MotoGP, soccer.** Not covered: **tennis**, **international cricket (including India)**.

## FixtureDownload: validated

- **Endpoint:** `https://fixturedownload.com/feed/json/<competition>-<season start year>`, for example `nba-2026` for the 2026-27 season.
- **Format:** a JSON list of `{MatchNumber, RoundNumber, DateUtc, Location, HomeTeam, AwayTeam, Group, HomeTeamScore, AwayTeamScore, Winner}`. `DateUtc` is UTC (`"2026-12-31 03:00:00Z"`).
- **Coverage checked:** 419 competition-seasons are listed. Those used here:

  | Feed | Rows | Notes |
  |---|---|---|
  | nba-2026 | 1,231 | Full regular season, scores up to yesterday |
  | epl-2026 | 380 | |
  | La Liga, Bundesliga, Serie A, Ligue 1 | 1,516 total | |
  | Champions League | 144 | League phase; knockout rounds not yet in the feed |
  | bbl-2026 | 44 | Finals listed as "To be announced" |

- **Accuracy:** checked against TheSportsDB.

  | Feed | Sampled | Matched | Notes |
  |---|---|---|---|
  | NBA | 9 (25 Dec, 29 Dec, 3 Jan) | 9 | Times and final scores identical |
  | EPL | 15 | 14 | The miss was a naming difference ("Spurs" vs "Tottenham Hotspur") |
  | BBL | 15 | 14 | One start time differed by 40 minutes |
  | MLB 2027 | 11 | 11 | Checked against the official MLB Stats API; identical to the minute |

- **Quirks handled:**
  - "To be announced" teams become a knockout or final event with no fake participants.
  - Some results carry only `Winner`, with no scores (IPL).
  - A missing season returns a 404 HTML page.
  - A kickoff that has passed with no score is marked "result pending", not invented.
- **Terms** (fixturedownload.com/terms): no restriction on automated use or reuse. The site disclaims accuracy. We fetch each feed once per manual refresh, 1 second apart.
- **Concern:** this is a community-run site with no API commitment, and the feeds could change without notice. Accuracy was good in the samples, but it is not official data.

## MLB Stats API: validated

- **Endpoint:** `https://statsapi.mlb.com/api/v1/schedule?sportId=1&startDate=…&endDate=…`. No key needed.
- **Data:**
  - 2027 schedule present: spring training from 19 Feb, regular season from 25 Mar.
  - Each game has `gamePk`, `gameType` (S/R/F/D/L/W), status (`abstractGameState`, `detailedState`, `startTimeTBD`), team ids, scores and venue.
- **Terms:** every response points to MLBAM's notice: *"Only individual, non-commercial, non-bulk use of the Materials is permitted."* Our use is one request per manual refresh, for personal viewing.
- **Concern:** a public or commercial version would need written authorization from MLBAM.

## TheSportsDB (MotoGP): validated with limits

- **Endpoint:** `https://www.thesportsdb.com/api/v1/json/123/eventsseason.php?id=4407&s=2027`. The free key `123` is published in the official docs, so no signup is needed.
- **Accuracy:** the 2027 dates match the provisional calendar MotoGP published on 25 Sep 2026: Thailand 7 Mar, Qatar 14 Mar, Brazil 4 Apr, Argentina 11 Apr.
- **Free-tier limits:**
  - Only the **first 15 events** of a season (sprints plus Grands Prix, about 7 rounds) are returned.
  - Future race times are placeholders (`00:00:00`), so the app shows "Time TBC".
  - Limit of 30 requests a minute.
  - Other endpoints are capped hard: eventsday returns 3 results, search returns 1.
- **Terms** (docs_terms_of_use.php):
  - The free API is for looking up data "while developing and testing your projects".
  - Local caching is allowed and scraping is not.
  - Publishing an app requires Premium.
- **Concern:** fine for this local prototype, but a shared or published version needs a Premium key (`THESPORTSDB_API_KEY`).
- **Rejected uses:**
  - Cricket: the free tier's 15-event cap returns only the oldest matches of a season, and there is no international cricket league.
  - Tennis: no 2027 ATP/WTA events were returned.

## Blocked or rejected

- **NBA.com CDN / nba_api:**
  - `cdn.nba.com/static/json/staticData/scheduleLeagueV2_1.json` and `…/todaysScoreboard_00.json` returned **403**.
  - `stats.nba.com` did not respond within 15 s.
  - NBA.com terms allow downloads only to "any single computer only for your personal, noncommercial use".
  - Not used. Getting around the 403 by imitating a browser would be bypassing an access control.
- **SportScore:** `sportscore.com` returned **403** to a plain request. The documented API is on RapidAPI and returned **401** without a key. That needs registration, so it was out of scope.
- **Open Sports Cal:** `opensportscal.com` belongs to an unrelated business (an ice-time marketplace). A web search found no sports-calendar service by that name.
- **SportsDataverse:**
  - Its `sportsdataverse-data` GitHub releases are analytics datasets (play-by-play, ratings, predictions), mostly derived from ESPN, whose terms prohibit automated access to its APIs.
  - No upcoming-fixture feeds for our sports.
  - nflverse, part of the same ecosystem, was already in use.
- **SportsData MCP:** an open-source MCP server exposing about 500 tools over roughly 28 upstream providers (including betting odds) to AI chat clients. It's not a data source: the terms and keys of each upstream provider still apply, and a backend shouldn't depend on an AI-client protocol.

## Gaps that remain

| Gap | Why | Possible path |
|---|---|---|
| International cricket (India) | No validated free source. CricketData.org needs a key and written permission (see api-validation.md). Cricsheet has past results only. | Ask CricketData.org for permission; or use a paid feed |
| Tennis | No keyless fixtures source; draws are published per tournament | TheSportsDB Premium; or tournament RSS for news only |
| F1 upcoming races | Jolpica hasn't published the 2027 calendar yet | Wait. The adapter will pick it up automatically |
| MotoGP rounds 8 and later, and race times | TheSportsDB free-tier cap | Premium key |
| MLB news | ESPN's MLB RSS feed timed out twice during validation | Re-test, or find another permitted feed |
