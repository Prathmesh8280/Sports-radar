# Sports Radar — Phase 1 Discovery: Data Sources

**Research date:** 2026-12-31 (revision 2, same day)
**Status:** Discovery only. No application code written, no subscriptions purchased, no accounts created, no credentials used or committed.

**Revision 2 changes**
- Added **soccer** as the eighth sport (§3.8).
- Re-investigated **cricket**. A zero-cost personal combination now looks feasible (§3.4).
- **Material correction:** ESPN's terms of use (Disney terms) prohibit automated access. Revision 1 recommended ESPN's undocumented API as the primary source for NBA, NFL and tennis. ESPN is now downgraded to "works technically, do not build on it", and every recommendation is revised (§1, §5).
- Comparison matrix, recommendations, costs, risks, gaps and questions updated for eight sports.

---

## 0. How to read this document

| Label | Meaning |
|---|---|
| **[TESTED]** | Called anonymously from the dev machine on 2026-12-31 with the stated result. Proves reachability and response shape only. Does **not** prove in-season reliability or that use is permitted. |
| **[DOCS]** | Read on an official page (docs, pricing, repo, terms) during this research. |
| **[SECONDARY]** | Search snippet, blog, directory, mirror or scraper listing. A lead, not a fact. |
| **[UNVERIFIED]** | Could not confirm. Must be resolved before relying on it. |
| **[ASSUMPTION]** | My engineering judgement or inference, not something a source states. |

**Terms-of-use policy used in this revision:** a source is recommended only if its own terms (or licence) permit automated access for personal use. "The endpoint answers" is **not** permission. This splits sources into three classes:

| Class | Meaning | Examples |
|---|---|---|
| **A. Supported API / open licence** | Documented for developers, or data under an explicit licence that allows reuse | Jolpica, OpenF1, football-data.org, CricketData.org, balldontlie, OpenLigaDB, openfootball, Cricsheet, Wikipedia API, RSS feeds |
| **B. Undocumented, terms permit limited personal use** | No developer docs, but the provider's notice allows individual non-commercial use | MLB Stats API (copyright notice), Fantasy Premier League (PL site terms: "private and personal use") |
| **C. Website backend, terms prohibit or unknown** | Endpoint works but terms ban scripts/bots, or terms are unread | ESPN, ESPNcricinfo, UEFA, ICC site, IPL/BCCI site, Premier League Pulselive, MotoGP Pulselive (terms unread) |

Class C sources are documented for completeness but **not recommended**.

**Testing caveat:** 2026-12-31 is off-season or mid-season for most targets. Re-test every adapter during live events before committing.

Several official pages blocked automated fetches (403, Cloudflare, JavaScript-only), and some subagent reads went through summarizing tools. Affected items are marked. Licensing conclusions are engineering judgement, **not legal advice**.

---

## 1. Executive summary

1. **A zero-cost, terms-respecting personal MVP is feasible for 6 of 8 sports:** F1, MLB, soccer, NBA, NFL and cricket. **Tennis** has no compliant free source for live fixtures; the cheapest supported option is API-Tennis at $40/mo. **MotoGP** works only through the motogp.com backend, whose terms are unread (class C) until they are read.
2. **ESPN is out as a primary source.** The Disney terms that cover ESPN allow only "personal, noncommercial" use and §2(B)(x) prohibits accessing or extracting content "using a robot, spider, script, or other automated means" **[DOCS; read independently by two research passes]**. ESPN's **RSS** feeds are different: ESPN publishes RSS terms that permit display with attribution and link-back **[DOCS]**, so ESPN RSS stays in the news layer.
3. **Cricket is back in the MVP.** No single free API covers everything, but combining CricketData.org's free tier (100 hits/day; terms allow personal non-commercial use **[DOCS]**), Cricsheet (ODC-BY, commercial use allowed **[DOCS]**) and Wikipedia (CC BY-SA, via the MediaWiki API **[TESTED]**) covers fixtures, results, WTC table, IPL table and team rankings. ICC, BCCI/IPL and ESPNcricinfo offer **no supported feed** and their sites block or forbid automated use.
4. **Soccer is one of the easiest sports.** football-data.org's free tier covers the Premier League, Champions League, LaLiga, Serie A, Bundesliga, Ligue 1, World Cup and Euros (12 competitions, 10 req/min, delayed scores) **[DOCS + TESTED catalogue]**. openfootball (CC0) and OpenLigaDB (ODbL) fill gaps, and FPL gives structured Premier League injuries.
5. **Almost every free source is personal/non-commercial only.** The public-product path still requires licensed feeds. That is unchanged from revision 1 and remains the biggest strategic risk.
6. **Architecture recommendation (unchanged):** one adapter per provider behind a normalized internal model, with provider-ID crosswalks, UTC storage and a shared cache.
7. **Revised build order:** F1 → MLB → soccer → NBA → NFL → cricket → tennis → MotoGP (§9).
8. **Revised cost:** **$0/mo** for the 6-sport compliant MVP; **≈ $40/mo** to add tennis; **≈ $70–80/mo** for a comfortable personal setup; **≈ $230+/mo** for full paid coverage (§6).

### Requirements I would challenge (updated)

| Requirement | Challenge | Suggested change |
|---|---|---|
| "Match importance and recommendations" | Derived logic; no vendor provides it. | Transparent rule-based scoring per sport first. |
| "Playoff and qualification context" | Computed for every sport. No source gives qualification scenarios, including soccer knockout or relegation maths. | Define per sport and compute from fixtures + standings. |
| "No manual entry" | Holds for most data, but cricket rankings, the WTC table and tennis draws come from Wikipedia. That is community-edited: automated, but not authoritative. | Accept for personal use. Label the source and age in the UI. |
| "Cover all sports from day one" | Tennis needs money and MotoGP needs a terms check. | Phase them after the compliant six. |
| "Transfers and injuries" for all sports | Structured free data exists only for MLB (transactions) and Premier League (FPL availability). | Everything else = news-headline matching. Paid upgrades listed in §6. |

---

## 2. Comparison matrix (8 sports)

Legend: ✅ yes · ⚠️ partial · ❌ no · ? unverified. Class = terms class from §0.

### 2.1 Recommended sources (class A/B)

| Sport | Source | Class | Auth | Free limit | Fixtures | Results | Standings | Inj./transfers | Evidence |
|---|---|---|---|---|---|---|---|---|---|
| **NBA** | balldontlie | A | key | 5 req/min | ✅ Games | ✅ | ❌ free (GOAT $39.99); **compute from games [ASSUMPTION]** | ❌ free (injuries ALL-STAR $9.99) | DOCS |
| **NFL** | nflverse / nflreadpy | A | none | file download | ✅ schedules | ✅ scores | compute | ❌ | DOCS (MIT code; data mostly CC-BY 4.0; upstream NFL rights unclear) |
| NFL | balldontlie NFL | A | key | 5 req/min | ? | ? | ? | ? | UNVERIFIED |
| **MLB** | MLB Stats API | B | none | none published | ✅ | ✅ | ✅ | ✅ transactions | TESTED; notice permits "individual, non-commercial, non-bulk use" DOCS |
| **Cricket** | CricketData.org | A | key | 100 hits/day | ✅ | ✅ | ? `series_points` | ❌ | DOCS pricing + terms; endpoints SECONDARY (need key) |
| Cricket | Cricsheet | A | none | downloads | ❌ | ✅ ball-by-ball, completed only | compute (incl. NRR) | ❌ | DOCS (ODC-BY 1.0) |
| Cricket | Wikipedia (MediaWiki API) | A | none (User-Agent) | polite use | ⚠️ season pages | ⚠️ | ✅ WTC, IPL table, team rankings | ❌ | TESTED (pages exist, edited 2026-12-24/30); CC BY-SA |
| **F1** | Jolpica-F1 | A | none | 4/s, 500/hr | ✅ | ✅ | ✅ | ❌ | TESTED + DOCS (CC BY-NC-SA, non-commercial) |
| F1 | OpenF1 | A | none | 3/s, 30/min | ✅ | ✅ | ⚠️ beta | ❌ | TESTED + DOCS ("personal use"; from 2023) |
| **MotoGP** | — | — | — | — | — | — | — | — | No class A/B source found |
| **Tennis** | API-Tennis (paid) | A | key | **no free tier**; 14-day trial | ✅ | ✅ | ✅ "standings" | ❌ | DOCS pricing; rankings UNVERIFIED |
| Tennis | Wikipedia | A | none | polite use | ⚠️ draws | ⚠️ | ⚠️ ranking pages | ❌ | ASSUMPTION (Grand Slam draw pages are well maintained; not tested this session) |
| **Soccer** | football-data.org | A | key (`X-Auth-Token`) | 10 req/min; 12 comps; delayed scores | ✅ | ✅ | ✅ incl. CL league phase | ❌ | DOCS + TESTED (catalogue 200; matches 403 without key) |
| Soccer | openfootball | A | none | GitHub raw | ✅ WC 2026 (104 matches), Euros, top-5 leagues | ⚠️ hand-maintained | ❌ | ❌ | TESTED (worldcup.json 200) + DOCS (CC0) |
| Soccer | OpenLigaDB | A | none | not stated | ✅ Bundesliga (+ some others) | ✅ | ✅ | ❌ | TESTED (bl1 matches + table 200); DOCS (ODbL) |
| Soccer | Fantasy Premier League API | B | none | not stated | ✅ PL | ✅ | ❌ | ✅ **PL injuries** (`status`, `chance_of_playing_*`, `news`) | TESTED (e.g. "Thigh injury - Expected back 2 Jan"); PL site terms: private personal use DOCS; FPL terms UNVERIFIED |
| Soccer | API-Football (free) | A | key | 100 req/day | ✅ | ✅ | ✅ | ✅ injuries/transfers (SECONDARY) | **Free plan may exclude the current season [SECONDARY]**; official pages Cloudflare-blocked |
| Soccer | Sportmonks free | A | key | 180/hr or 3,000/entity/hr (conflicting) | ✅ | ✅ | ✅ | ❌ | DOCS. Only Danish + Scottish leagues + 2 rotating leagues: not useful |
| **All** | RSS feeds | A | none | n/a | ❌ | ❌ | ❌ | ⚠️ headlines | TESTED (§4) |

### 2.2 Technically working but not recommended (class C)

| Source | What works [TESTED] | Why not |
|---|---|---|
| ESPN site API (`site.api.espn.com`) | NBA, NFL, MLB, ATP, WTA, F1, soccer (PL, CL, LaLiga, World Cup) scoreboards; standings via `/apis/v2/...`; news JSON; **cricket via numeric league IDs** (8048 IPL, 8039 World Cup, 8044 BBL, 19430 WTC) | Disney terms prohibit automated access **[DOCS]**. Also fragile: date ranges now return **400** **[TESTED]**; the WTC standings are stale (2023–25 cycle) **[TESTED]**; soccer injuries/transactions empty **[TESTED]** |
| ESPNcricinfo (`hs-consumer-api`) | 403 | Blocked; Disney terms |
| ICC (`icc-cricket.com`) | 403 to scripts, even robots.txt | No API found; terms allow personal viewing/download extracts only **[DOCS]** |
| IPL / BCCI sites | HTML 200; old S3 JSON feeds 404 | `robots.txt` disallows `/api/`; terms: personal use, no reproduction **[DOCS]** |
| UEFA (`match.uefa.com`, `standings.uefa.com`) | Matches and standings 200 | Terms §6.2 explicitly ban "robots, spiders, or scripts" **[DOCS]** |
| Premier League Pulselive | 200 (115 competitions) per research pass; failed from my host | PL terms: no reproduction or databases **[DOCS]** |
| MotoGP Pulselive (`api.motogp.pulselive.com`) | Seasons, events, categories 200; standings path 410 | motogp.com terms **not read**. The same vendor pattern (UEFA, PL) carries prohibitive terms **[ASSUMPTION]** |
| `cdn.nba.com` / `stats.nba.com` | 403 / cloud IPs blocked | NBA.com terms; unreliable |
| TheSportsDB free key | Works; truncated results (5 PL table rows, 15 IPL events) | Free tier is non-commercial and too limited. Premium $9/mo is an option (§6) |

---

## 3. Per-sport findings

### 3.1 NBA (revised)
- **Primary: balldontlie free tier**: Teams, Players and Games at 5 req/min **[DOCS]**. Standings are GOAT-only ($39.99/mo), but they can be **computed from the Games endpoint** (wins/losses by conference) **[ASSUMPTION; tiebreakers and clinch status need extra logic]**. A season is ~1,230 games, so a full rebuild needs roughly 13 calls at 100 per page **[ASSUMPTION on page size]**. That is fine with caching.
- Injuries: ALL-STAR $9.99/mo **[DOCS]**, or the official NBA injury-report PDFs (page reachable **[TESTED]**, parsing not attempted, fragile).
- balldontlie terms of service: **not read [UNVERIFIED]**. Must read before design sign-off.
- ESPN and nba_api: not recommended (class C / blocked).

### 3.2 NFL (revised)
- **Primary: nflverse (`nflreadpy`)**: schedules with scores, rosters, history. MIT code, data mostly CC-BY 4.0; underlying NFL data rights "belong to their respective owners" **[DOCS]**. Update cadence during the season (how soon after games end) is **[UNVERIFIED]**.
- **Fallback: balldontlie NFL** (free key; endpoint list **[UNVERIFIED]**).
- Standings and playoff seeding computed. NFL's 17-game weekly schedule means very low call volume.
- Injuries: no compliant free structured source; news only.

### 3.3 MLB (unchanged)
- **Primary: MLB Stats API.** Schedule, standings, transactions **[TESTED]**. The copyright notice permits "individual, non-commercial, non-bulk use" **[DOCS]**. "Non-bulk" means cache, don't mirror **[ASSUMPTION]**.
- Fallback: none compliant and free besides news. (ESPN dropped.) The MLB API has been stable for years **[SECONDARY]**.

### 3.4 Cricket (re-investigated)

**Question:** can a combination of sources give enough coverage at zero cost for personal use? **Answer: yes, with caveats.**

**Official bodies: no supported API**
- **ICC:** no public JSON API found. The site returns 403 to non-browser clients, even for `robots.txt` **[TESTED]**. Website terms allow printing one copy and downloading extracts "for your personal use", with no commercial use without a licence **[DOCS]**. The terms don't mention bots, but the site blocks them in practice.
- **ICC calendar feeds:** ICC announced an ECAL "Add to Calendar" partnership in 2017 **[DOCS, news article]**. Whether it is still live is **[UNVERIFIED]**. Free third-party iCal feeds exist (CalendarLabs WTC and World Cup 2027; SmartCalendars) **[SECONDARY; not ICC-run; accuracy and terms unchecked]**.
- **BCCI / IPL:** old IPL S3 JSON feeds and `scores.iplt20.com` now return 404 **[TESTED]**. The current site is a Next.js app; `robots.txt` disallows `/api/`; terms say content is "intended solely for personal use" with no reproduction without BCCI's written authorisation **[DOCS]**. → Off-limits.
- **ESPN / ESPNcricinfo:** ESPN's cricket endpoints work with numeric league IDs **[TESTED]**. Revision 1's 404 came from omitting the ID. But Disney terms prohibit automated access, and the data is uneven (single "current" event per league; the WTC table is from the previous cycle) **[TESTED]**. → Not used.

**Free supported / licensed sources**
| Source | Gives | Terms | Evidence |
|---|---|---|---|
| **CricketData.org** | Current/upcoming matches, series, match info, players (Tests, ODIs, T20Is, IPL claimed) | Personal non-commercial use allowed; no redistribution; "as is"; account can be terminated. The terms contradict themselves on commercial use (paid credits vs "expressly prohibited") | Pricing DOCS: free 100 hits/day ("1 hit = 1 use"), $5.99 = 2,000/day, $12.99 = 10,000/day. Data "a few minutes behind". Fantasy endpoints (incl. `match_scorecard`) reportedly cost **10 hits each** on the free plan **[SECONDARY]**. Endpoint list and coverage need a free key **[UNVERIFIED]** |
| **Cricsheet** | Ball-by-ball for completed Tests, ODIs, T20Is, 90+ leagues incl. IPL, ICC events. ~269 matches added per 30 days | **ODC-BY 1.0** (commercial use allowed with attribution) | DOCS. No fixtures/standings/rankings. 388 Afghanistan-related matches withheld |
| **Wikipedia** (MediaWiki API) | "2025–2027 World Test Championship" table, "ICC Men's Test Team Rankings", IPL season page with points table, international season pages with fixtures | CC BY-SA; attribution; User-Agent required | TESTED (pages exist and were edited 2026-12-30 and 2026-12-24). Tables need wikitext parsing; community-edited, so expect lag |

**Coverage assessment for the zero-cost combination**
| Need | Source | Confidence |
|---|---|---|
| Upcoming international fixtures (Tests/ODIs/T20Is) | CricketData `matches`/`series`; Wikipedia season pages as cross-check | Medium (needs key test) |
| IPL fixtures | CricketData; Wikipedia IPL page | Medium |
| ICC tournament fixtures/brackets | CricketData series; Wikipedia tournament page | Medium |
| Live/recent results | CricketData `currentMatches` (few minutes delay) | Medium-High |
| Completed scorecards/history | Cricsheet | High |
| WTC table | Wikipedia | Medium (lag possible; no supported alternative) |
| IPL points table | Wikipedia, or compute from results (NRR from Cricsheet) | Medium |
| ICC team rankings | Wikipedia | Medium |
| ICC player rankings | Wikipedia (weaker) | Low |

**Call budget:** `currentMatches` every 30 min while the app is open is roughly 48 hits/day worst case. A manual-refresh app will use far fewer. Avoid fantasy endpoints on the free tier.

**Verdict:** cricket is **feasible for the personal MVP at $0**, ranked after the simpler sports. The decisive unknown is CricketData.org's real endpoint coverage, which needs a free account (your decision; Q11 in §10). The $5.99/mo tier removes budget anxiety. Sportmonks (Major €29, World €75; no free plan; 14-day trial **[DOCS]**) is the paid upgrade if CricketData quality disappoints. EntitySport starts at $150/mo **[DOCS]**.

### 3.5 Formula 1 (unchanged)
- **Primary: Jolpica-F1** (schedule, results, standings) **[TESTED + DOCS]**; CC BY-NC-SA, non-commercial; 4 req/s, 500 req/hr.
- **Fallback: OpenF1** **[TESTED + DOCS]**; free from 2023 onward outside live windows; €9.90/mo for live.
- ESPN F1 dropped (class C).

### 3.6 MotoGP (re-classified)
- The only working data source is the motogp.com backend (`api.motogp.pulselive.com/motogp/v1`) **[TESTED]**. **motogp.com's terms were not read.** Other sites on the same vendor platform (UEFA, Premier League) explicitly prohibit scripts or databases **[DOCS]**, so assume similar until proven otherwise **[ASSUMPTION]**.
- Other options: Sportradar MotoGP (contract-priced); TheSportsDB premium ($9/mo; MotoGP coverage depth **[UNVERIFIED]**); Wikipedia season pages (calendar, standings; CC BY-SA) **[ASSUMPTION, not tested]**.
- **Action:** read motogp.com terms. If they prohibit automation, use Wikipedia for calendar and standings plus RSS for news, and accept no live results.

### 3.7 Tennis (revised: weakest sport)
- With ESPN dropped, **no compliant free source** gives live fixtures, order of play or results. ATP/WTA sites block bots or have no feeds **[TESTED]**.
- **Paid: API-Tennis** from $40/mo (8,000 req/day); 14-day trial; fixtures, livescore, standings, H2H, draws **[DOCS]**. Rankings and order of play **[UNVERIFIED]**.
- **Free partial:** Wikipedia tournament pages (Grand Slam and Masters draws) and ranking pages **[ASSUMPTION; not tested this session]**. Jeff Sackmann datasets are CC BY-NC-SA historical data **[UNVERIFIED this session]**.
- TheSportsDB tennis coverage **[UNVERIFIED]**.
- **Verdict:** tennis is a "pay or settle for Wikipedia-level data" decision (Q4 in §10).

### 3.8 Soccer (new)

**Competitions in scope:** Premier League, Champions League, LaLiga, Serie A, Bundesliga, Ligue 1, major international tournaments.

**football-data.org: recommended primary**
- Free plan: €0, **12 competitions**, 10 calls/min, **delayed scores**, fixtures/schedules/tables **[DOCS]**. The free (`TIER_ONE`) competitions, confirmed from the live catalogue: **PL, Championship, LaLiga, Serie A, Bundesliga, Ligue 1, Eredivisie, Primeira Liga, Champions League, World Cup, Euros, Brasileirão** **[TESTED + DOCS]**.
- **Not free:** Europa League, Nations League, World Cup/Euro qualifiers, Copa América **[DOCS]**.
- Auth: `X-Auth-Token`. Without a key: 100 req/24h, list resources only. Match lists return 403 without a key **[TESTED]**.
- Paid: €12/mo (live scores, 20/min); €29 (deep data or 10-season history); **€49 Standard (30 competitions)**; €99; €199 **[DOCS]**. The policies page and the pricing page disagree on Standard's rate limit (30 vs 60/min) **[DOCS conflict]**.
- No injuries, transfers or news. Terms page returned 404, so commercial/redistribution terms are **[UNVERIFIED]**. The exact score delay on free is **[UNVERIFIED]**.
- Python: plain JSON, works with `httpx`/`requests`.

**Supporting sources**
| Source | Role | Licence / terms | Evidence |
|---|---|---|---|
| **openfootball** | World Cup 2026 full schedule (104 matches), Euros, top-5 league fixtures incl. 2026/27 | **CC0 public domain** | TESTED + DOCS. Hand-maintained, so not for live results |
| **OpenLigaDB** | Bundesliga fixtures/results/table backup (also lists ucl, uel, pl) | ODbL (attribution + share-alike) | TESTED. Non-German completeness **[UNVERIFIED]**; rate limits not stated |
| **Fantasy Premier League** | **PL player availability and injuries**, fixtures, difficulty ratings | PL site terms: private personal use, no reproduction, no databases **[DOCS]**; FPL-specific terms JS-rendered **[UNVERIFIED]** | TESTED |
| **API-Football** | All competitions, injuries, transfers, lineups | Terms unread | Free 100 req/day; Pro ~$19/mo **[SECONDARY]**. **Risk: free plan may exclude the current season [SECONDARY]**. Test with a free key before relying on it |
| **Football-Data.co.uk** | Results + odds CSVs, 22+ divisions, twice weekly | "Private individuals only"; no commercial use **[DOCS]** | Results/history only |
| StatsBomb open data | Historical event data | Attribution + logo | Not useful for fixtures |
| `soccerdata` (Python) | Scrapers for FBref, Sofascore, WhoScored, etc. | Inherits each site's terms | **Avoid**: scraping |

**Capability coverage at $0**
| Need | Covered by | Gap |
|---|---|---|
| Fixtures / results / standings for top-5 leagues + CL | football-data.org | Scores delayed on free |
| World Cup / Euros | football-data.org + openfootball | Qualifiers and Nations League are not free |
| Knockout stages | football-data.org match `stage` fields **[ASSUMPTION, field names not checked]** | Bracket rendering is app logic |
| Qualification scenarios (CL league-phase cut-offs, relegation, European places) | **Computed** | No source provides them |
| Injuries | FPL (PL only) | Other leagues: news only, or API-Football |
| Transfers | News RSS | No free structured source. Transfermarkt has no API and claims copyright/blocks bots **[SECONDARY]** |
| News | RSS (BBC, Guardian, ESPN, Sky) | — |

**Verdict:** soccer is **highly feasible at $0** and is third in the build order. The €12/mo live-score tier is optional for a manual-refresh app.

---

## 4. News sources

RSS stays the MVP news mechanism: free, keyless, built for automated consumption. Store and show **headline + feed-supplied summary + source credit + timestamp + link-out only**. Never store full article text.

### 4.1 Working feeds [TESTED 2026-12-31]
| Sport | Feeds |
|---|---|
| Multi | BBC `feeds.bbci.co.uk/sport/rss.xml`; CBS `cbssports.com/rss/headlines/`; Yahoo `sports.yahoo.com/rss/` |
| NBA | ESPN `espn.com/espn/rss/nba/news`; Guardian `/sport/nba/rss`; CBS `/rss/headlines/nba/`; Yahoo `/nba/rss/` |
| NFL | ESPN `/espn/rss/nfl/news`; Guardian `/sport/nfl/rss`; CBS `/rss/headlines/nfl/`; Yahoo `/nfl/rss/` |
| MLB | `mlb.com/feeds/news/rss.xml`; Guardian `/sport/mlb/rss` |
| Cricket | ESPNcricinfo `espncricinfo.com/rss/content/story/feeds/0.xml` (follow redirect); BBC `/sport/cricket/rss.xml`; Guardian `/sport/cricket/rss` |
| F1 | BBC `/sport/formula1/rss.xml`; Guardian `/sport/formulaone/rss`; Motorsport.com `/rss/f1/news/`; Autosport `/rss/feed/f1`; Sky `skysports.com/rss/12433` |
| MotoGP | Motorsport.com `/rss/motogp/news/`; Guardian `/sport/motogp/rss`; BBC `/sport/motorsport/rss.xml`; ESPN `/espn/rss/rpm/news` |
| Tennis | ESPN `/espn/rss/tennis/news`; BBC `/sport/tennis/rss.xml`; Guardian `/sport/tennis/rss` |
| **Soccer** | BBC `/sport/football/rss.xml`, `/sport/football/premier-league/rss.xml`, `/sport/football/european/rss.xml`; Guardian `/football/rss`, `/football/premierleague/rss`; ESPN `/espn/rss/soccer/news`; Sky `skysports.com/rss/11095` and `/rss/12040` (section mapping **[UNVERIFIED]**) |

ESPN's NBA/NFL/MLB RSS returned 200 in one pass and timed out in another, so it is flaky. Always pair it with a second feed.

**Failed:** nba.com, nfl.com, tennis.com, Cricbuzz and wtatennis.com feeds (404/unreachable); atptour.com (403); formula1.com and motogp.com RSS (unreachable); premierleague.com and uefa.com RSS (unreachable); Reddit (404/429).

### 4.2 Reuse terms
- **ESPN RSS [DOCS]** (`espn.com/espn/news/story?page=rssinfo`): display only the feed content, link to espn.com, credit ESPN, don't modify headlines, summaries or URLs, no advertising with ESPN RSS content. This is separate from the general Disney terms and explicitly contemplates syndication.
- BBC: generally personal non-commercial **[UNVERIFIED]**. Guardian: free non-commercial developer key, paid commercial key **[SECONDARY]**. An anonymous API call returned 401 **[TESTED]**.

### 4.3 News APIs [SECONDARY]
NewsAPI.org (free = development only, 24 h delay, paid from ~$449/mo), GNews (12 h delay, non-commercial free), NewsData.io (12 h delay). None beats RSS plus the Guardian API for this use case.

### 4.4 Structured transfers and injuries (all sports)
| Sport | Free structured source | Otherwise |
|---|---|---|
| MLB | Stats API `/transactions` **[TESTED]** | — |
| Soccer (PL) | FPL availability **[TESTED]** | API-Football ~$19/mo **[SECONDARY]** |
| NBA | None (official injury PDFs, fragile) | balldontlie ALL-STAR $9.99/mo |
| NFL, other soccer leagues, cricket, F1, MotoGP, tennis | None | News headline matching |

---

## 5. Recommended data-source strategy (revised)

**Principles:** class A/B sources only; one adapter per provider; normalized internal model with provider-ID crosswalks; UTC storage, JST (user-configurable) at presentation; shared server-side cache with per-type TTLs; serve stale data with an age label on provider failure.

| Sport | Primary | Fallback | Paid upgrade path | $0 status |
|---|---|---|---|---|
| F1 | Jolpica | OpenF1 | OpenF1 €9.90 (live) | ✅ |
| MLB | MLB Stats API | — (news only) | Licence for public use | ✅ |
| Soccer | football-data.org (free key) | openfootball (int'l), OpenLigaDB (BL), FPL (PL injuries) | football-data €12 live / €49 30 comps; API-Football ~$19 | ✅ |
| NBA | balldontlie free (standings computed) | — | balldontlie ALL-STAR $9.99 (injuries) / GOAT $39.99 (standings) | ✅ |
| NFL | nflverse | balldontlie NFL | — | ✅ |
| Cricket | CricketData.org free + Cricsheet + Wikipedia | Third-party iCal (CalendarLabs) for schedules | CricAPI $5.99; Sportmonks €29/€75 | ✅ (pending key test) |
| Tennis | API-Tennis (paid) | Wikipedia | API-Tennis $40 | ⚠️ Wikipedia-only at $0 |
| MotoGP | Wikipedia + RSS (if motogp.com terms forbid backend use) | Pulselive only if terms permit | Sportradar (quote) | ⚠️ pending terms |
| News | RSS (incl. ESPN RSS under its RSS terms) | Guardian API (free key) | Licensed news API | ✅ |

**Cache TTLs (starting point):** fixtures 6–24 h; standings 1–6 h; today's scores 1–5 min; news 15–30 min; rankings/Wikipedia tables 12–24 h; Cricsheet daily.

**Rate-budget hot spots:** CricketData 100/day (the hardest constraint); balldontlie 5/min; football-data.org 10/min; OpenF1 30/min; Jolpica 500/hr.

---

## 6. Estimated monthly cost (personal use, recalculated)

| Scenario | Adds | Monthly (approx.) |
|---|---|---|
| **A. Compliant MVP (6 sports)** | Jolpica, OpenF1, MLB Stats API, football-data.org free, openfootball, OpenLigaDB, FPL, balldontlie free, nflverse, CricketData free, Cricsheet, Wikipedia, RSS | **$0** |
| **B. + Tennis** | API-Tennis Starter $40 | **≈ $40** |
| **C. Comfortable personal** | B + CricAPI S $5.99 + football-data live €12 (≈$13) + balldontlie NBA ALL-STAR $9.99 | **≈ $70** |
| **D. Richer data** | C + API-Football Pro ~$19 (soccer injuries/transfers) + OpenF1 €9.90 (≈$11) | **≈ $100** |
| **E. Full paid** | API-Tennis $40 + Sportmonks cricket World €75 (≈$82) + football-data Standard €49 (≈$53) + balldontlie GOAT $39.99 + API-Football ~$19 | **≈ $235** |
| **F. Public product** | Licensed enterprise feeds per league | Quote-based; third-party median ~$16.5K/yr for one vendor **[SECONDARY]** |

EUR→USD at ~1.08–1.10 **[ASSUMPTION]**. VAT excluded. Prices are from vendor pages or snippets read on 2026-12-31; API-Football prices are secondary. Nothing was purchased.

---

## 7. Technical and licensing risks (revised)

| # | Risk | Severity | Mitigation |
|---|---|---|---|
| 1 | **Non-commercial terms block a public launch** (MLB, Jolpica, CricketData free, Football-Data.co.uk, FPL/PL, TheSportsDB free, Wikipedia share-alike obligations) | High for public | Adapter design; decide commercial intent early; budget for licences |
| 2 | **Revision-1 error class: "it answers" mistaken for "it's allowed"** | High | Read terms for every provider before design sign-off; class each source A/B/C |
| 3 | **Unread terms**: balldontlie, API-Tennis, API-Football, football-data.org (404), FPL, motogp.com, BBC, Guardian, OpenF1 redistribution | High | Gating task before design (Q12) |
| 4 | **Wikipedia data quality** (cricket tables, tennis draws, MotoGP fallback): community-edited, lag, vandalism, fragile wikitext parsing | Medium | Label source + age; sanity checks (e.g. points arithmetic); treat as secondary |
| 5 | **CricketData free coverage unknown**; fantasy endpoints cost 10 hits | Medium | Free-key test before design; budget guard in adapter |
| 6 | **API-Football free plan may exclude the current season** | Medium | Test before relying on it; football-data.org is primary anyway |
| 7 | **Rate limits at multi-user scale** (CricketData 100/day, balldontlie 5/min, football-data 10/min) | Medium | Shared cache; paid tiers when needed |
| 8 | **Volunteer/community services** (Jolpica, OpenF1, OpenLigaDB, openfootball, nflverse) | Medium | Fallbacks; Jolpica database dumps exist |
| 9 | **Computed standings drift** (NBA/NFL tiebreakers, cricket NRR, soccer qualification) | Medium | Clearly marked as computed; verify against an official page manually early on |
| 10 | Entity matching across providers and news | Medium | Canonical entity table + crosswalk |
| 11 | Trademarks/logos (several APIs return logo URLs) | Medium for public | Names only in MVP; no hotlinking (CricketData terms forbid it) |
| 12 | Off-season testing bias | Low-Med | In-season smoke test |

---

## 8. Remaining data gaps

- **Tennis:** no compliant free live fixtures, results or order of play.
- **MotoGP:** no compliant source confirmed; terms unread.
- **Cricket:** ICC player rankings (weak, via Wikipedia); CricketData endpoint coverage unverified; no official ICC/BCCI feed.
- **Soccer:** Nations League, World Cup/Euro qualifiers, Copa América, Europa League not on free tiers; no free structured transfers; injuries only for PL.
- **Injuries/transactions:** structured only for MLB and PL (§4.4).
- **Qualification/playoff scenarios:** computed for every sport.
- **Broadcast/streaming availability in Japan:** not researched.
- **In-season behaviour of every source:** untested.

---

## 9. Feasibility ranking (revised)

| Rank | Sport | Why |
|---|---|---|
| 1 | **F1** | Two class-A sources with schedule/results/standings; tiny data volume |
| 2 | **MLB** | Richest free API incl. transactions; terms permit personal use |
| 3 | **Soccer** | football-data.org free covers PL, CL, top-5 leagues, World Cup, Euros; FPL injuries; strong RSS |
| 4 | **NBA** | balldontlie free games; standings computed; injuries paid |
| 5 | **NFL** | nflverse schedules/scores; computed standings; low volume |
| 6 | **Cricket** | Feasible at $0 via 3-source combination, but more integration work (wikitext parsing, 100/day budget) and a key test needed |
| 7 | **Tennis** | Needs $40/mo or settles for Wikipedia data |
| 8 | **MotoGP** | Blocked on terms; fallback is Wikipedia + RSS |

**Suggested MVP slice:** F1 + MLB + soccer, then NBA + NFL. These five prove the adapter, cache and computed-standings patterns. Cricket follows once a CricketData key has been tested.

---

## 10. Questions and decisions before system design

1. **Public product intent and timeline.** This decides whether to invest in licences.
2. **Hosting:** local vs cloud (affects IP blocking and cache design).
3. **Cricket scope:** which competitions (IPL, Tests/WTC, ODIs, T20Is, other T20 leagues)? Is Wikipedia-sourced WTC and rankings acceptable?
4. **Tennis:** pay $40/mo for API-Tennis, accept Wikipedia-level data, or defer tennis?
5. **MotoGP:** defer until motogp.com terms are read? Accept a Wikipedia + news-only version?
6. **Soccer scope:** are top-5 leagues + CL + World Cup/Euros enough, or are Europa League, Nations League and qualifiers needed (paid)?
7. **Budget ceiling:** $0, ~$40, ~$70 or ~$100/mo?
8. **Delayed scores:** acceptable on football-data.org free and CricketData free for a manual-refresh app?
9. **Followed entities:** how many teams and athletes (affects entity-resolution effort)?
10. **"Importance" rules** per sport (seeding races, derbies, title deciders, seed vs seed).
11. **Approve free-account sign-ups** for evaluation only: CricketData.org, football-data.org, balldontlie, API-Football. No payment details. These are needed to verify endpoint coverage and current-season access.
12. **Terms review as a gating task:** authorise reading and summarising the unread terms (§7 risk 3) before design sign-off.
13. **Attribution UI:** CC BY-SA (Wikipedia), ODC-BY (Cricsheet), ODbL (OpenLigaDB) and ESPN RSS all require attribution. Agree to a per-item "source" label.
14. **In-season smoke test** before finalizing source choices.

---

## 11. Sources

**Tested directly (2026-12-31):**
- `api.jolpi.ca/ergast/f1/…`
- `api.openf1.org/v1/…`
- `statsapi.mlb.com/api/v1/…`
- `api.football-data.org/v4/…`
- `fantasy.premierleague.com/api/…`
- `api.openligadb.de/…`
- `raw.githubusercontent.com/openfootball/worldcup.json/…`
- `site.api.espn.com/…`: class C, tested for completeness
- `api.motogp.pulselive.com/motogp/v1/…`
- `v3.football.api-sports.io/status`
- `api.cricapi.com/v1`: answers "Invalid API Key"
- `icc-cricket.com`: 403
- `iplt20.com`, `bcci.tv`: HTML only
- Wikipedia MediaWiki API
- TheSportsDB
- RSS URLs in §4

**Official / primary documentation read**
- **Terms and licences**
  - Disney terms of use (ESPN): https://disneytermsofuse.com/english/
  - ESPN RSS terms: https://www.espn.com/espn/news/story?page=rssinfo
  - MLB copyright notice: http://gdx.mlb.com/components/copyright.txt
  - ICC website terms: https://www.icc-cricket.com/about/the-icc/legal-notices/website-terms-of-use
  - IPL terms: https://www.iplt20.com/terms-and-conditions
  - UEFA terms: https://www.uefa.com/termsconditions/
  - Premier League terms: https://www.premierleague.com/terms-and-conditions
  - CricketData.org terms: https://cricketdata.org/terms-of-use/
  - Cricsheet licensing: https://cricsheet.org/licensing/
- **Cricket**
  - CricketData.org pricing: https://cricketdata.org/pricing/
  - Cricsheet downloads: https://cricsheet.org/downloads/
  - ICC × ECAL announcement: https://www.icc-cricket.com/news/icc-teams-up-with-ecal-to-keep-fans-in-the-know
  - Sportmonks cricket pricing: https://www.sportmonks.com/cricket-api/plans-pricing/
  - EntitySport pricing: https://www.entitysport.com/pricing/
- **Soccer**
  - football-data.org: https://www.football-data.org/pricing ; https://www.football-data.org/coverage ; https://docs.football-data.org/general/v4/policies.html
  - Sportmonks football: https://www.sportmonks.com/football-api/free-plan ; https://www.sportmonks.com/football-api/plans-pricing/ ; https://docs.sportmonks.com/v3/api/rate-limit
  - OpenLigaDB: https://www.openligadb.de/
  - openfootball: https://github.com/openfootball
  - Football-Data.co.uk: https://www.football-data.co.uk/data.php
  - StatsBomb open data: https://github.com/statsbomb/open-data
  - soccerdata: https://pypi.org/project/soccerdata/
- **F1**
  - Jolpica rate limits: https://github.com/jolpica/jolpica-f1/blob/main/docs/rate_limits.md
  - Jolpica terms: https://raw.githubusercontent.com/jolpica/jolpica-f1/main/TERMS.md
  - OpenF1: https://openf1.org ; https://openf1.org/docs
  - FastF1: https://docs.fastf1.dev/
- **US sports**
  - balldontlie: https://www.balldontlie.io ; https://docs.balldontlie.io
  - nba_api: https://github.com/swar/nba_api
  - nflreadpy: https://nflreadpy.nflverse.com/
  - SportsDataIO: https://sportsdata.io/pricing ; https://sportsdata.io/help/data-rights-and-licensing-questions
- **Tennis and MotoGP**
  - API-Tennis: https://api-tennis.com
  - Sportradar tennis: https://developer.sportradar.com/tennis/docs/ig-account-setup
  - Sportradar MotoGP: https://developer.sportradar.com/racing/reference/motogp-overview
- **TheSportsDB:** https://www.thesportsdb.com/documentation ; https://www.thesportsdb.com/pricing
- **News:** NBA injury report page: https://official.nba.com/nba-injury-report-2025-26-season/

**Secondary (leads only)**
- API-Football pricing and season restriction: search snippets; thestatsapi.com
- CalendarLabs WTC iCal: https://www.calendarlabs.com/ical-calendar/sports-cricket/icc-world-test-championship-1876/
- SmartCalendars cricket: https://smartcalendars.ai/en/feeds/c/sports/cricket
- ESPN hidden API guides: https://zuplo.com/blog/2024/10/01/espn-hidden-api-guide ; https://gist.github.com/akeaswaran/b48b02f1c94f873c6655e7129910fc3b
- News API comparisons: https://newsapi.org/pricing ; https://www.activepieces.com/blog/news-api-free-limits-and-paid-plan-prices-2026
- Transfermarkt data statement (2018, staff forum post)
