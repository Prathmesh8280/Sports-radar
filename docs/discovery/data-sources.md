# Sports Radar — Phase 1 Discovery: Data Sources

**Research date:** 2026-12-31
**Status:** Discovery only. No application code written, no subscriptions purchased, no credentials used or committed.

## 0. How to read this document

Every claim carries one of these evidence labels:

| Label | Meaning |
|---|---|
| **[TESTED]** | I called the endpoint myself on 2026-12-31 from the dev machine (anonymous, no key) and got the stated HTTP status. This proves reachability and shape only. It does **not** prove in-season reliability. |
| **[DOCS]** | Read on an official page (docs, pricing, repo, terms) during this research. |
| **[SECONDARY]** | Seen in a search snippet, blog, directory or scraper listing. Treat as a lead, not a fact. |
| **[UNVERIFIED]** | Could not confirm. Must be resolved before relying on it. |

**Important caveat on testing:** the research date falls in the off-season for most targets (NFL playoffs only just ahead, MLB/F1/tennis between seasons, NBA mid-season). A 200 response today says little about behaviour on a busy match day. Re-test during live events before committing.

Several official pages failed to load during research (403/404/timeouts) and some subagent reads were through summarizing tools. Items affected are marked **[UNVERIFIED]**. All licensing conclusions here are engineering judgement, **not legal advice**.

---

## 1. Executive summary

1. **A zero-cost personal MVP is feasible for 6 of 7 sports** using free, key-less endpoints. Cricket is the one sport without a free, stable, key-less schedule source.
2. **Almost every free source is "personal/non-commercial only" or "unofficial and unlicensed".** This is fine for the stated personal MVP. It is the single biggest blocker for the "maybe public product" goal. Examples: MLB's copyright notice permits only "individual, non-commercial, non-bulk use" **[DOCS]**; Jolpica (F1) is CC BY-NC-SA and non-commercial **[DOCS]**; ESPN's endpoints and MotoGP's Pulselive API are undocumented backends of consumer sites **[SECONDARY/TESTED]**.
3. **Recommendation: build the data layer behind a provider interface** (one adapter per source, one normalized internal model). The MVP will use free personal-use sources. A public launch will almost certainly require swapping adapters for licensed feeds (Sportradar/SportsDataIO-class, enterprise-quoted), which is a business decision, not an engineering one.
4. **ESPN's hidden API is the best single "breadth" source** (NBA, NFL, MLB, ATP, WTA, F1 all returned 200, plus news) but is undocumented and one guide reports instability **[SECONDARY]**. Use it as primary for NBA/NFL and fallback elsewhere, never as the only source.
5. **Suggested build order:** F1 → MLB → NBA → NFL → tennis → MotoGP → cricket (rationale in §9).
6. **Estimated personal cost: $0/month baseline; about $6/month if cricket needs the paid CricAPI tier; roughly $50–120/month if you insist on paid, stable coverage for tennis and cricket** (§6).

### Requirements I would challenge

| Requirement | Challenge | Suggested change |
|---|---|---|
| "Match importance and recommendations" | Not a data-source problem. It is derived logic. No vendor sells this reliably. | Start with transparent rule-based scoring per sport (standings proximity, playoff stakes, rivalry flags, followed teams). Defer ML/LLM until real data exists. |
| "No scheduled refreshes" + "news/injuries/trades" | Manual refresh is fine for schedules. News is the weak point: it is only as fresh as your last click. | Accept it for MVP. Use cache TTLs so refresh is cheap, and show "last updated" per source. |
| "Playoff and qualification context" | Only NBA/NFL/MLB standings give this cheaply, and clinch/seed status is partly computed. F1/MotoGP/tennis/cricket have no equivalent feed. | Define it per sport: seeds/clinch for US leagues, "title still mathematically possible" for F1/MotoGP, ranking/draw position for tennis, none at first for cricket. |
| "Cover all 7 sports from day one" | Cricket and MotoGP have no good free official feed. | Phase by feasibility (§9). Do not block the MVP on them. |
| "Player-level personalization" | Athlete news matching is fuzzy. Per-athlete schedule needs name/ID mapping across providers. | Own a canonical entity table with provider-ID crosswalks from day one (design phase item). |

---

## 2. Comparison matrix

Legend: ✅ available · ⚠️ partial/unreliable · ❌ not available · ? unverified. Cost is the lowest tier that delivers the capability.

| Sport | Source | Auth | Free limits | Fixtures | Results | Standings | Team/player | News | Evidence | Licence posture |
|---|---|---|---|---|---|---|---|---|---|---|
| **NBA** | ESPN hidden API (`site.api.espn.com`) | none | undocumented | ✅ (scoreboard + `dates`) | ✅ | ✅ (`/apis/v2/.../standings`) | ✅ teams | ✅ `/news` | TESTED 200 (scoreboard, standings, news) | Unofficial, no stated terms |
| NBA | balldontlie | API key | 5 req/min | ✅ Games | ✅ Games | ❌ free (GOAT $39.99/mo) | ✅ Teams/Players | ❌ | DOCS | Terms not read |
| NBA | nba_api / `cdn.nba.com` | none | throttled | ✅ | ✅ | ✅ | ✅ | ❌ | `cdn.nba.com` **403 TESTED**; cloud IPs blocked per README DOCS | NBA.com ToU |
| **NFL** | ESPN hidden API | none | undocumented | ✅ | ✅ | ✅ (`/apis/v2/.../standings`; the `/site/v2` path 404s) | ✅ | ✅ | TESTED 200 | Unofficial |
| NFL | nflverse / nflreadpy | none | file downloads | ✅ schedules | ✅ | ⚠️ derive | ✅ rosters | ❌ | DOCS (MIT code, CC-BY data; upstream rights unclear) | Mostly permissive, upstream unclear |
| NFL | balldontlie NFL | API key | 5 req/min free | ? | ? | ? | ? | ❌ | UNVERIFIED endpoint list | Terms not read |
| **MLB** | MLB Stats API (`statsapi.mlb.com`) | none | none published | ✅ | ✅ | ✅ | ✅ | ⚠️ transactions ✅ | TESTED 200 (schedule, standings, transactions) | **Individual, non-commercial, non-bulk only** DOCS |
| MLB | ESPN hidden API | none | undocumented | ✅ | ✅ | ✅ | ✅ | ✅ | TESTED 200 (scoreboard) | Unofficial |
| **Cricket** | CricketData.org (CricAPI) | API key | 100 hits/day | ✅ | ✅ | ⚠️ | ⚠️ | ❌ | SECONDARY (pricing page itself failed to load) | ? |
| Cricket | Sportmonks | API key | 14-day trial only | ✅ | ✅ | ✅ | ✅ | ❌ | DOCS pricing: Major €29/mo (IPL, BBL, T20 WC…), World €75/mo (adds Tests/ODIs/ICC WC) | Terms not read |
| Cricket | ESPN hidden API | none | – | ❌ | ❌ | ❌ | ❌ | – | `/sports/cricket/scoreboard` **404 TESTED** | – |
| Cricket | Cricsheet | none | downloads | ❌ | ✅ ball-by-ball | ❌ | ✅ | ❌ | DOCS (history only; licence text UNVERIFIED) | "All rights reserved" footer; licence ? |
| **F1** | Jolpica-F1 (Ergast-compatible) | none | 4/s burst, 500/hr | ✅ | ✅ | ✅ driver+constructor | ✅ | ❌ | TESTED 200 (23 races in 2026, standings, last results) + DOCS | **CC BY-NC-SA, non-commercial** DOCS |
| F1 | OpenF1 | none (free) | 3/s, 30/min | ✅ sessions | ✅ `session_result` | ⚠️ beta | ✅ | ❌ | TESTED 200 (sessions, session_result); DOCS | "Personal use" on homepage; no formal terms found |
| F1 | ESPN hidden API | none | undocumented | ✅ | ✅ | ? | ? | ✅ | TESTED 200 (scoreboard) | Unofficial |
| **MotoGP** | Pulselive (motogp.com backend) | none | undocumented | ✅ events | ✅ | ⚠️ path changed | ✅ | ❌ | TESTED: `api.motogp.pulselive.com` seasons/events/categories 200; **standings path returned 410** | Unlicensed, undocumented |
| MotoGP | TheSportsDB | key `123` free | 30/min | ⚠️ | ⚠️ | ❌ | ⚠️ | ❌ | league id 4407 returned 2027 events (TESTED); I did not confirm 4407 is MotoGP | Free = non-commercial |
| **Tennis** | ESPN hidden API (ATP, WTA) | none | undocumented | ✅ scoreboard | ✅ | ? rankings | ✅ | ✅ | TESTED 200 (atp, wta) | Unofficial; ITF/Challenger mostly missing SECONDARY |
| Tennis | API-Tennis | API key | **no free tier**, 14-day trial | ✅ | ✅ | ✅ "standings" | ✅ | ❌ (AI news on Ultra) | DOCS pricing; rankings/order-of-play UNVERIFIED | Not read |
| Tennis | Sportradar | key | 30-day trial, ~1,000 req | ✅ | ✅ | ✅ | ✅ | ❌ | SECONDARY (docs snippet) | Enterprise contract |
| **Multi** | TheSportsDB | key `123` | 30/min | ⚠️ | ⚠️ | ❌ | ⚠️ | ❌ | TESTED 200; premium ≈$9/mo SECONDARY | Free = non-commercial |
| **Multi** | SportsDataIO | key | trial excludes most leagues | ✅ | ✅ | ✅ | ✅ | ✅ | DOCS: licensed per client, quote-based | Commercial, contract |

---

## 3. Per-sport findings

### 3.1 NBA
- **Primary (MVP): ESPN hidden API.** `scoreboard`, `news` and `/apis/v2/sports/basketball/nba/standings` all returned 200 **[TESTED]**. Note the standings path differs from the `/site/v2` family.
- **Fallback: balldontlie free tier**: Teams/Players/Games only at 5 req/min; Player Injuries needs ALL-STAR ($9.99/mo), standings need GOAT ($39.99/mo). Each league is a separate subscription **[DOCS]**.
- **Avoid as primary: `nba_api` / `stats.nba.com` / `cdn.nba.com`.** `cdn.nba.com/.../scheduleLeagueV2.json` returned **403 Access Denied** from this machine **[TESTED]**. The nba_api README warns many cloud IP ranges (AWS/GCP/Azure) are blocked **[DOCS]**. A personal desktop might work while a deployed server would not. This is a risk for the multi-user path.
- **Injuries:** only via balldontlie paid tier or the official NBA injury-report PDF (not tested). ESPN `news` is the pragmatic free proxy.

### 3.2 NFL
- **Primary: ESPN hidden API** (scoreboard 200, standings via `/apis/v2` 200; `/site/v2/.../standings` is 404) **[TESTED]**.
- **Fallback for schedules/history: nflverse (`nflreadpy`)**: MIT-licensed code, most data CC-BY 4.0; underlying NFL data "governed by their terms of use" so rights remain unclear **[DOCS]**. Good for historical/analytics and a cache-friendly bulk download. Not a live-scores feed.
- **balldontlie NFL**: exists, free key; endpoint coverage and tier gating **[UNVERIFIED]**.
- **Gap:** playoff scenarios (seed, clinch) are computed, not provided.

### 3.3 MLB
- **Primary: MLB Stats API** (`statsapi.mlb.com`). Schedule, standings, and transactions (~690 KB for a month) returned 200 with no key **[TESTED]**. It is the richest free source in this study: schedule, standings, rosters, transactions (trades/injury list moves).
- **Licence:** every response carries `Copyright 2026 MLB Advanced Media, L.P. Use of any content on this page acknowledges agreement to the terms posted here http://gdx.mlb.com/components/copyright.txt` **[TESTED]**. The one line I could quote from that notice is "Only individual, non-commercial, non-bulk use of the Materials is permitted" **[DOCS via summarizing tool; re-read the original]**. Fine for personal use. A public product would need MLBAM permission.
- Python wrapper: `MLB-StatsAPI` (toddrob99) is unaffiliated **[SECONDARY]**. The API is simple enough to call with `httpx` directly.
- Fallback: ESPN (`baseball/mlb/scoreboard` 200 **[TESTED]**).

### 3.4 Cricket (hardest sport)
- No free, key-less, stable schedule feed found. ESPN has no cricket scoreboard at the tested path (404) **[TESTED]**. ESPNcricinfo and Cricbuzz have no official public API; scraping is a ToS risk **[SECONDARY]**.
- **CricketData.org (CricAPI):** free 100 hits/day; $5.99/mo = 2,000/day; $12.99 = 10,000/day **[SECONDARY]**. 100 hits/day is probably enough for manual refresh of current/upcoming matches. Data depth and accuracy for fixtures **[UNVERIFIED]**; test with a free key before committing.
- **Sportmonks:** the credible paid option. Major €29/mo covers IPL, BBL, PSL, T20 Blast, T20 World Cups. **Tests/ODIs need World €75/mo**. 2,000 calls/hour/endpoint; ball-by-ball included; 14-day trial **[DOCS]**.
- **Cricsheet:** excellent ball-by-ball history, no fixtures; licence text unverified **[DOCS partial]**.
- **Gap:** Cricket's calendar (bilateral series, Tests) is the least standardized. Plan for a dedicated tournament-level "followed competitions" model.

### 3.5 Formula 1
- **Jolpica-F1** (Ergast successor): `current.json` returned 23 races for 2026 with UTC times, plus driver standings and `last/results` **[TESTED]**. Limits 4 req/s and 500 req/hr; tokens "being implemented"; hosted by volunteers (~$45/mo) **[DOCS]**.
- **Licence:** **free for non-commercial use only; data CC BY-NC-SA 4.0; commercial use needs a licence from the maintainers** **[DOCS, summarized read]**. Public/monetized use needs a different source or a licence.
- **OpenF1:** `sessions` and `session_result` returned 200 **[TESTED]**. Free: 3 req/s, 30 req/min, data from 2023, free outside the live window; Sponsor tier €9.90/mo adds live data **[DOCS]**. Terms for redistribution not stated **[UNVERIFIED]**.
- FastF1 is overkill (telemetry; F1TV subscription needed for most features) **[DOCS]**.
- F1 itself has no public data-licensing page that I found. Assume timing data is proprietary.

### 3.6 MotoGP
- **No official API.** The motogp.com site uses a Pulselive REST API. **`api.motogp.pulselive.com/motogp/v1` works** (`/results/seasons`, `/results/events?seasonUuid=…`, `/results/categories?seasonUuid=…` all returned data, including the 2027 calendar) **[TESTED]**. The alternate host `api.pulselive.motogp.com` from the user's research notes failed to connect **[TESTED]**.
- Fragility evidence: the first anonymous call without an `Accept: application/json` header returned non-JSON, and the `/results/standings` path I tried returned **410 Gone**, so paths change **[TESTED]**. The correct standings path still needs discovery.
- No terms found. Treat as unlicensed. Python libs: `pymotogp` (unchecked), `MotoGP-API` (broken per README, uses another site) **[SECONDARY/DOCS]**.
- Alternatives: TheSportsDB (league 4407 returned a 2027 "Thailand Sprint Race"; league identity unconfirmed), Sportradar MotoGP (contract-priced).

### 3.7 Tennis
- **ESPN hidden API** `tennis/atp` and `tennis/wta` scoreboards returned 200 **[TESTED]**. Covers tour-level events; ITF and most Challengers are absent **[SECONDARY]**. Rankings endpoint **[UNVERIFIED]**.
- **API-Tennis:** the affordable paid option: $40/mo (8k req/day), $60, $80, $120; 14-day trial; no permanent free tier **[DOCS]**. Draws, fixtures, livescore, standings, H2H listed. Rankings vs "standings" and order-of-play coverage **[UNVERIFIED]**.
- **Sportradar:** 30-day trial, ~1,000 requests, production by sales contract **[SECONDARY]**.
- **Jeff Sackmann datasets** (CC BY-NC-SA, historical rankings/results) are a good non-commercial history backstop **[UNVERIFIED this session; from memory]**.
- **Personalization note:** tennis is athlete-centric, not team-centric, and draws change daily. This is the sport where "which matches are worth watching" needs the draw/seeding data, which is the least certain from free sources.

---

## 4. News sources

Feeds were tested twice on 2026-12-31: once by me and once by a separate research pass, both from this Windows host. "Items" counts come from the second pass. Terms are **[UNVERIFIED]** unless marked otherwise.

### 4.1 RSS feeds that returned real items **[TESTED]**

| Sport | Working feeds |
|---|---|
| Multi-sport | BBC `feeds.bbci.co.uk/sport/rss.xml` (67 items); CBS `cbssports.com/rss/headlines/` (36); Yahoo `sports.yahoo.com/rss/` (50) |
| NBA | ESPN `espn.com/espn/rss/nba/news`; Guardian `theguardian.com/sport/nba/rss`; CBS `/rss/headlines/nba/`; Yahoo `/nba/rss/`; ESPN JSON `site.api.espn.com/.../basketball/nba/news` |
| NFL | ESPN `/espn/rss/nfl/news`; Guardian `/sport/nfl/rss`; CBS `/rss/headlines/nfl/`; Yahoo `/nfl/rss/` |
| MLB | MLB.com `mlb.com/feeds/news/rss.xml` (25); Guardian `/sport/mlb/rss` |
| Cricket | ESPNcricinfo `espncricinfo.com/rss/content/story/feeds/0.xml` (100; redirects to cricinfo.com, so follow redirects); BBC `/sport/cricket/rss.xml`; Guardian `/sport/cricket/rss` |
| F1 | BBC `/sport/formula1/rss.xml`; Guardian `/sport/formulaone/rss`; Motorsport.com `/rss/f1/news/` (50); Autosport `/rss/feed/f1` and `/rss/feed/all`; Sky Sports `skysports.com/rss/12433` |
| MotoGP | Motorsport.com `/rss/motogp/news/` (50); Guardian `/sport/motogp/rss`; BBC `/sport/motorsport/rss.xml`; ESPN `/espn/rss/rpm/news` |
| Tennis | ESPN `/espn/rss/tennis/news` (22); BBC `/sport/tennis/rss.xml`; Guardian `/sport/tennis/rss` (20) |

**Intermittent:** ESPN's NBA/NFL/MLB RSS returned 200 in my test but timed out (20 s) in the second pass from the same host. Treat ESPN RSS as flaky and always pair it with a second feed.

### 4.2 Feeds that failed **[TESTED]**
- **No official league feed found:** `nba.com/rss/nba_rss.xml` (404), `nfl.com/feeds/rss/news` (404).
- **Timed out or unreachable:** formula1.com `latest/all.xml`, motogp.com `/en/rss/news`, wtatennis.com.
- **Bot-blocked:** atptour.com feed (403).
- **404:** tennis.com RSS, Cricbuzz RSS.
- **Reddit RSS** returned 404 on one run and 429 on another. It rate-limits anonymous clients, so it is unreliable.
- Official sources for F1, MotoGP and the tennis tours are therefore unavailable. Coverage comes from publishers (BBC, Guardian, Motorsport.com, ESPN).

### 4.3 News APIs **[SECONDARY]**. Vendor pages were not read.
| API | Free tier (reported) | Fit |
|---|---|---|
| NewsAPI.org | Development and testing only, not for production; 24 h delay; 100 req/day; paid plans from ~$449/mo | Poor |
| GNews | 100 req/day, 10 articles per request, 12 h delay, ~250-char content; free tier reportedly non-commercial | Poor |
| NewsData.io | 200 credits/day, 12 h delay, 48 h history; sources disagree on commercial use | Weak |
| Guardian Open Platform | Free non-commercial developer key; paid commercial key; current limits unverified. Anonymous call returned 401 **[TESTED]** | **Good**: structured, tagged sport content with a commercial upgrade path |

**Conclusion:** RSS plus the Guardian API beats the paid aggregators for this use case. The aggregators' free tiers add delays and forbid production use.

### 4.4 Reuse terms
- **ESPN RSS terms [DOCS]** (`espn.com/espn/news/story?page=rssinfo`): you may display only the feed content, must link to espn.com using the feed URLs, must credit ESPN, may not modify headlines, summaries or URLs, and may not put advertising in or around ESPN RSS content. An ad-supported public app would breach these terms.
- **BBC:** feeds are generally personal, non-commercial use **[UNVERIFIED; terms page could not be fetched]**.
- **Recommended stance (engineering judgement, not legal advice):** store and show the headline, the summary exactly as supplied, source credit, timestamp and link-out. Never scrape or store full article text. Before any public launch, re-check each publisher's terms or move to licensed sources (Guardian commercial key).

### 4.5 Trades, injuries and transfers
| Source | Status |
|---|---|
| MLB Stats API `/transactions` | **[TESTED]** 200, structured (trades, IL moves). Best free source in the study. Non-commercial terms |
| NBA official injury report (`official.nba.com/nba-injury-report-…`) | Page returned 200 **[TESTED]**. It links to PDFs, published several times a day in season. PDF parsing is fragile; not attempted |
| balldontlie NBA injuries | Paid (ALL-STAR $9.99/mo) **[DOCS]** |
| NFL injuries | No official feed found; ESPN/nflverse are candidates **[UNVERIFIED]** |
| Pro Sports Transactions | Website only (200), no API; scraping terms unverified |
| Cricket, F1, MotoGP, tennis | News headlines only. These sports have "announcements" (driver moves, withdrawals) rather than structured transactions |

---

## 5. Recommended data-source strategy

**Principle:** normalize everything into internal models; every provider is an adapter that can be replaced. Store provider-ID crosswalks. Store all times in UTC; convert to the user's time zone (JST default) at the presentation layer. All tested sources return UTC/ISO timestamps (Jolpica `04:00:00Z`, OpenF1 `+00:00`).

| Sport | Primary | Fallback | Paid upgrade path |
|---|---|---|---|
| F1 | Jolpica (schedule, results, standings) | OpenF1; ESPN | Licensed feed (Sportradar) for public |
| MLB | MLB Stats API | ESPN | Licence from MLBAM / Sportradar / SportsDataIO |
| NBA | ESPN | balldontlie free | balldontlie GOAT $39.99/mo; SportsDataIO for public |
| NFL | ESPN | nflverse (schedules/history) | SportsDataIO / Sportradar for public |
| Tennis | ESPN (ATP, WTA) | API-Tennis trial to evaluate | API-Tennis $40/mo |
| MotoGP | Pulselive (unofficial) | TheSportsDB; ESPN? (untested) | Sportradar (quote) |
| Cricket | CricketData.org free key (to be evaluated) | Sportmonks trial | Sportmonks €29 (leagues) / €75 (with internationals) |
| News (all) | RSS per sport + ESPN `/news` | Guardian API (free key) | Licensed news API |

**Caching model for manual refresh** (MVP needs only a simple table design, decided later): cache per (provider, endpoint, params) with a TTL by data type, for example schedules 6–24 h, standings 1–6 h, live/today scoreboard 1–5 min, news 15–30 min. Serve stale on provider error and show age. Respect rate limits using a per-provider budget (below).

**Per-refresh call budget (rough):** one full "refresh all" ≈ 25–40 calls spread across providers. All free tiers handle that, except CricAPI (100/day) which needs strict caching, and Jolpica (500/hr) which is ample.

---

## 6. Estimated monthly cost (personal use)

| Scenario | Components | Monthly |
|---|---|---|
| **A. Recommended MVP** | ESPN, MLB Stats API, Jolpica, OpenF1, Pulselive, RSS, CricAPI free | **$0** |
| **B. Better cricket** | A + CricAPI $5.99 (2,000 hits/day) | **≈ $6** |
| **C. Stable paid niche sports** | A + Sportmonks Major €29 + API-Tennis $40 | **≈ $75** |
| **D. Full paid coverage** | C with Sportmonks World €75 + balldontlie NBA GOAT $39.99 | **≈ $150–160** |
| **E. Public product** | Licensed feeds (SportsDataIO/Sportradar) | **Enterprise-quoted; third-party figure of ~$16.5K/yr median buyer [SECONDARY]** |

All prices are from vendor pages or snippets dated this session. VAT excluded. Subscriptions may have changed since; re-check before buying. Nothing was purchased.

---

## 7. Technical and licensing risks

| # | Risk | Severity | Mitigation |
|---|---|---|---|
| 1 | **Non-commercial terms block a public launch** (MLB, Jolpica, TheSportsDB free, Sackmann). | High for public | Provider-adapter design; decide commercial intent early; budget for licences. |
| 2 | **Undocumented APIs break silently** (ESPN, Pulselive). Already seen: Pulselive standings path 410, ESPN standings path differs per family; a guide reports ESPN date-range failures from Sept 2026 and some 403s **[SECONDARY]**. | High | Contract tests per adapter, fallback source, "last good data" cache. |
| 3 | **Cloud IP blocking** (stats.nba.com; `cdn.nba.com` 403 here; likely others). | Medium | Prefer ESPN for NBA; test from the intended hosting environment before choosing. |
| 4 | **Rate limits** with multi-user scale (Jolpica 500/hr shared, OpenF1 30/min, CricAPI 100/day). | Medium | Shared server-side cache so N users share one fetch; provider budgets. |
| 5 | **Volunteer-run services** (Jolpica, OpenF1) have no SLA; Jolpica's limits may decrease **[DOCS]**. | Medium | Jolpica DB dumps exist **[DOCS]**; consider self-host later. |
| 6 | **Entity matching across providers/news** (names, IDs). | Medium | Canonical entity table + crosswalk. |
| 7 | **Trademark/branding** (team and league logos). | Medium for public | Use names only in MVP; no logos until licensed. |
| 8 | **Off-season testing bias** (see §0). | Low-Med | Re-test all adapters in-season. |
| 9 | **Terms not read** for balldontlie, Sportmonks, API-Tennis, CricAPI, OpenF1, ESPN. | Unknown | Read before design is final. |

---

## 8. Identified data gaps

- **Cricket:** no free key-less fixtures source; internationals need paid tier.
- **MotoGP:** no official or licensed free source; standings endpoint needs rediscovery.
- **Tennis:** rankings and order-of-play from free sources unverified; ITF/Challenger absent from ESPN.
- **Structured injuries:** NBA/NFL free coverage is news-only (MLB has transactions).
- **Playoff/qualification context:** must be computed for all sports.
- **Broadcast/streaming availability:** not researched (useful for "worth watching", especially from Japan). ESPN scoreboard may include broadcast fields, unchecked.
- **Match importance:** no source provides it; derived.
- **Player-level data** (stats, form): only NBA/MLB are strong for free; others partial. Not researched in depth.
- **Research gaps from this phase:** news-API vendor pages and the Guardian/BBC terms, balldontlie NFL/MLB endpoints, Cricsheet licence, API-Sports coverage (site returned 403), MySportsFeeds pricing (page 404), ICC/BCCI sources.

---

## 9. Feasibility ranking: what to build first

| Rank | Sport | Why |
|---|---|---|
| 1 | **F1** | Clean, stable, Ergast-style API with schedule/results/standings; two independent sources (Jolpica + OpenF1); small data volume (≈24 races); strong RSS news. Only issue is NC licence. |
| 2 | **MLB** | Richest free API, includes transactions (trades/injuries). Same NC-licence caveat. |
| 3 | **NBA** | ESPN covers schedule/results/standings/news; injuries weaker. |
| 4 | **NFL** | ESPN plus nflverse; very short schedule (weekly), so low API pressure. |
| 5 | **Tennis** | Free ESPN tour-level coverage; rankings/draws uncertain. |
| 6 | **MotoGP** | Works today but unlicensed and already showing path churn. |
| 7 | **Cricket** | Needs a paid or limited key; fragmented calendar. |

**Suggested MVP slice:** F1 + MLB + NBA + NFL on ESPN/Jolpica/MLB Stats API with RSS news. Add tennis and MotoGP once the adapter and cache pattern is proven. Treat cricket as the first "paid or key-limited" integration.

---

## 10. Questions and decisions needed before system design

1. **Public product intent:** is public launch a real goal in the next 12 months? If yes, accept that data licensing (not engineering) is the critical path, and budget accordingly. If it's speculative, build personal-first with adapters and decide later.
2. **Hosting:** run locally or on a cloud host? Affects NBA/other IP blocking and the cache location.
3. **Cricket scope:** which formats/competitions matter (IPL, internationals, Tests, other T20 leagues)? That decides free CricAPI vs Sportmonks €29 vs €75.
4. **Tennis scope:** tour-level ATP/WTA and Grand Slams only, or Challengers/ITF as well?
5. **Budget ceiling:** is ~$6/mo OK, or ~$75/mo for stable niche sports?
6. **Followed entities:** is the personalization list tens or hundreds of entities? Affects entity-resolution effort.
7. **News depth:** headlines + links only (recommended), or summaries? Summaries raise copyright and cost questions.
8. **"Importance" definition per sport:** I need your rules of thumb (e.g. NBA: seeding race, rivalries, star players; F1: title fights, new circuits; tennis: seed vs seed).
9. **Time handling:** show local venue time as well as JST? Dates that cross midnight in JST need care.
10. **Data retention:** how much history to cache (current season only vs several seasons)?
11. **Agreement to read terms:** authorise reading the ToS of each chosen provider as a gating task before design sign-off.
12. **Season timing:** several sources need in-season verification. Is it acceptable to schedule an "in-season smoke test" before finalizing?

---

## 11. Sources

**Tested directly (2026-12-31):** `api.jolpi.ca/ergast/f1/…`, `api.openf1.org/v1/…`, `statsapi.mlb.com/api/v1/…`, `site.api.espn.com/apis/site/v2/sports/…` and `/apis/v2/sports/…`, `cdn.nba.com/static/json/staticData/scheduleLeagueV2.json` (403), `api.motogp.pulselive.com/motogp/v1/…`, `thesportsdb.com/api/v1/json/123/…`, plus the RSS URLs in §4.

**Official/primary documentation read:**
- Jolpica rate limits: https://github.com/jolpica/jolpica-f1/blob/main/docs/rate_limits.md
- Jolpica terms: https://raw.githubusercontent.com/jolpica/jolpica-f1/main/TERMS.md
- Jolpica repo: https://github.com/jolpica/jolpica-f1
- OpenF1: https://openf1.org and https://openf1.org/docs
- FastF1: https://docs.fastf1.dev/
- MLB copyright notice: http://gdx.mlb.com/components/copyright.txt
- balldontlie: https://www.balldontlie.io and https://docs.balldontlie.io
- nba_api: https://github.com/swar/nba_api ; https://pypi.org/project/nba-api/
- nflreadpy: https://nflreadpy.nflverse.com/
- SportsDataIO: https://sportsdata.io/pricing ; https://sportsdata.io/help/data-rights-and-licensing-questions
- Sportmonks cricket: https://www.sportmonks.com/cricket-api/plans-pricing/
- Cricsheet: https://cricsheet.org/downloads/
- API-Tennis: https://api-tennis.com
- TheSportsDB docs: https://www.thesportsdb.com/documentation
- Sportradar tennis: https://developer.sportradar.com/tennis/docs/ig-account-setup
- Sportradar MotoGP: https://developer.sportradar.com/racing/reference/motogp-overview
- ESPN RSS terms: https://www.espn.com/espn/news/story?page=rssinfo
- NBA injury report page: https://official.nba.com/nba-injury-report-2025-26-season/
- Guardian Open Platform access (not fetched; referenced): https://open-platform.theguardian.com/access/
- News API pricing (secondary): https://newsapi.org/pricing ; https://www.activepieces.com/blog/news-api-free-limits-and-paid-plan-prices-2026

**Secondary (treat as leads):**
- CricketData.org pricing: https://cricketdata.org/pricing/ (page failed to load; figures via search snippet)
- ESPN hidden API guides: https://zuplo.com/blog/2024/10/01/espn-hidden-api-guide ; https://gist.github.com/akeaswaran/b48b02f1c94f873c6655e7129910fc3b
- MLB wrapper: https://github.com/toddrob99/MLB-StatsAPI
- Third-party comparisons (Highlightly, Sportmonks blog, sportsapis.dev, apis.io), used only for orientation.
