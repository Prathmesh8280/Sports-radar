# Sports Radar — Technical Feasibility Spike: API Validation

**Date:** 2026-12-31
**Scope:** NBA (BALLDONTLIE), Cricket (CricketData.org, Cricsheet), Soccer (football-data.org). Provider terms of use for each.
**Inputs:** [data-sources.md](data-sources.md) (revision 2).
**Status:** Feasibility assessment only. No production code, no subscriptions, no accounts created, no credentials used, no third-party data committed.

---

## 0. Read this first: what was and wasn't tested

**No API keys were available** (`BALLDONTLIE_API_KEY`, `FOOTBALL_DATA_API_KEY`, `CRICKETDATA_API_KEY` were unset), and creating accounts is your decision. So:

| Provider | Practically tested today | Waiting on your key |
|---|---|---|
| Cricsheet | **Fully**: downloaded two archives, parsed 269 recent matches plus the full IPL archive, derived the IPL 2026 table, compared it with published sources | — |
| football-data.org | Keyless catalogue, quota headers, 403 on keyed resources | PL/CL fixtures, results, standings, stages, delay |
| BALLDONTLIE | Keyless 401 only | Everything else |
| CricketData.org | Keyless "Invalid API Key" only | Everything else |

The test scripts are written, compiled and ready ([spikes/](../../spikes/), instructions in [spikes/README.md](../../spikes/README.md)). Each one exits cleanly without a key, caches responses to save quota, and never prints a key. **Sections marked BLOCKED can be completed in one sitting once you run the scripts with your keys.**

Evidence labels: **[TESTED]** run today · **[DOCS]** read on the provider's official page today · **[SECONDARY]** third-party · **[UNVERIFIED]** not confirmed · **[ASSUMPTION]** my inference.

---

## 1. Classification summary

| Provider | Use | Class | Why |
|---|---|---|---|
| **Cricsheet** | Cricket results history, derived tables, analytics | **PASS** (historical/derived) · **FAIL** (fixtures/live) | Clean, consistent, open-licence data. Derived IPL 2026 table matched published standings. No fixtures, and data lands days after matches |
| **football-data.org** | Soccer fixtures, results, standings (PL, CL + 10 more) | **BLOCKED** (key) → expected **PARTIAL** | Terms acceptable (attribution required). Free plan delays **both scores and schedules** **[DOCS]**; size of delay unknown |
| **BALLDONTLIE** | NBA teams, fixtures, results | **BLOCKED** (key) → expected **PARTIAL** | Most permissive terms of any provider. Standings and injuries are paid; standings must be computed and tiebreakers implemented |
| **CricketData.org** | Cricket fixtures and live/recent results | **BLOCKED** (key **and** terms clarification) | Strictly personal, non-commercial. Terms prohibit "compiling" and redistribution, so caching and sharing need written confirmation. Fixtures only ~1–2 weeks ahead **[DOCS]** |
| Wikipedia (rankings/standings) | ICC rankings, WTC table, IPL table | Not re-tested; remains a fallback | See §5.4: no authoritative free alternative exists |
| ICC / IPL official sites | Rankings, WTC, IPL table | **FAIL** for automation | Bot-blocked (403) **[TESTED]**, JS-rendered, and terms restrict reuse **[DOCS]**. Fine for manual reference and link-outs |
| Sportmonks Cricket | Licensed rankings + standings | Not tested (paid) | `team-rankings` and `standings` endpoints on every plan from €29/mo **[DOCS]** |

---

## 2. NBA — BALLDONTLIE

### 2.1 Endpoint validation
| Check | Result | Evidence |
|---|---|---|
| Auth | `Authorization: <key>` header; 401 without key | TESTED (401), DOCS |
| Teams | Free tier | DOCS; script ready |
| Games (fixtures and results) | Free tier; cursor pagination (`meta.next_cursor`), `per_page` up to 100 | DOCS; script ready |
| Golden State Warriors coverage | Not yet checked | **BLOCKED** |
| Standings endpoint | **GOAT tier only** ($39.99/mo) | DOCS |
| Injuries | ALL-STAR tier and up ($9.99/mo) | DOCS; script probes it and expects 401 |
| Rate limit | 5 requests/min free | DOCS |
| Timestamps | Game `datetime` field expected in UTC | **BLOCKED** (script checks for missing `datetime`, converts to JST) |
| Freshness after a final whistle | Unknown | **BLOCKED**; re-run on a game night |

### 2.2 Can standings be computed accurately from games?
**Win-loss records: yes in principle [ASSUMPTION].** Every regular-season game with `status = Final` and `postseason = false` gives one win and one loss. The script computes conference tables and prints them for comparison with NBA.com.

**What makes them less than accurate (must be handled in design):**
1. **NBA Cup final.** The NBA Cup championship game does **not** count toward regular-season standings. Unless BALLDONTLIE flags it, a naive count gives two teams an extra game **[ASSUMPTION; to verify with key]**.
2. **Tiebreakers.** The NBA rules (head-to-head, division leader, conference record, etc.) need head-to-head and conference/division records. These can all be derived from the games data, but it is real logic to write and test.
3. **Play-in and seeding.** Seeds 7–10 go to the play-in. Seeding needs tiebreakers. Clinch/elimination flags are extra maths.
4. **Data accuracy disclaimer.** BALLDONTLIE's terms say data "may be erroneous, omitted, duplicated, incomplete, stale, delayed … may not match official league statistics" (§8) **[DOCS]**. The script checks for duplicate IDs.

**Verdict:** computed standings are feasible for personal use if clearly labelled "computed". Manually compare them with NBA.com weekly during early use. If accuracy matters more than $40/mo, the GOAT tier provides official-style standings.

### 2.3 Calls per manual refresh
| Action | Calls | Notes |
|---|---|---|
| Today/upcoming games (`dates[]` filter) | 1 | |
| Followed team games (e.g. GSW, season) | 1 | |
| Incremental standings update (games finalized since last refresh) | 1–2 | |
| **Typical refresh** | **3–4** | ~1 minute at 5/min |
| First full-season backfill | ~13 | ~1,230 games ÷ 100 per page; ~3 minutes once |

### 2.4 Terms [DOCS: balldontlie.io/terms, updated 2026-12-20]
| Question | Answer |
|---|---|
| Automated access | Yes, through official interfaces (§7(d)) |
| Personal / commercial | "any lawful personal or commercial purpose" |
| Caching / storage | "copy, cache, store, archive … distribute, sublicense, sell" (§6). No retention deadline; data remains usable after access ends (§17) |
| Attribution | Not required. Must not imply data is official league data or endorsed (§7(f)) |
| Private sharing / public | Allowed by BALLDONTLIE. It cannot grant league or team rights (§11), so team logos and trademarks are your problem |
| Other | Must not share keys or evade rate limits (§7(b),(c)); access can be terminated at any time |

**Classification: BLOCKED (key) → expected PARTIAL** (standings computed; injuries paid).

---

## 3. Soccer — football-data.org

### 3.1 Endpoint validation
| Check | Result | Evidence |
|---|---|---|
| Free competitions | 12 `TIER_ONE`: BSA, ELC, **PL**, **CL**, EC, FL1, BL1, SA, DED, PPL, PD, WC | **TESTED** (live catalogue, 192 competitions listed) |
| Keyless quota | `X-Requests-Available: 47` remaining, `X-Authenticated-Client: anonymous` (100/24 h) | **TESTED** |
| Keyed resources without key | 403 "restricted … check your subscription" | **TESTED** |
| PL / CL fixtures, results, standings | — | **BLOCKED** (script ready: `/competitions/{PL,CL}/matches`, `/standings`) |
| Competition stages (CL league phase, knockout rounds) | `stage` field on matches and standings | **BLOCKED**; script prints stage counts |
| Team identifiers | Numeric `team.id` + `tla` | **BLOCKED**; script checks TBD/missing IDs (expected for undrawn knockout ties) |
| Timestamps | `utcDate` (UTC, ISO-8601) + `lastUpdated` | **BLOCKED**; script converts to JST |
| Score delay | Free plan: "**Scores delayed**" **and** "**Schedules delayed**" | DOCS (pricing). Size not stated; **BLOCKED** (script includes a probe to run during a live match) |
| Out-of-plan competition (Europa League) | Expected 403 | **BLOCKED**; script checks |
| Rate limit | 10/min free; quota headers returned | DOCS + TESTED (headers) |

### 3.2 Challenge: "delayed" covers schedules too
Revision 2 assumed only scores were delayed. The pricing page lists **schedules** as delayed on the free plan as well **[DOCS]**. For a manual-refresh personal app, a delay of minutes to hours on kickoff-time changes is acceptable. Last-minute postponements may show late. The €12/mo tier removes both delays.

### 3.3 Calls per manual refresh
| Action | Calls |
|---|---|
| PL season matches (fixtures + results in one list) | 1 |
| PL standings | 1 |
| CL matches | 1 |
| CL standings | 1 |
| Each extra followed competition | +2 |
| **Typical refresh (PL + CL)** | **4**, well under 10/min |

### 3.4 Terms [DOCS: football-data.org/about → "Terms & Conditions", last updated 2018-06-01]
| Question | Answer |
|---|---|
| Automated access | Yes, with registration (§2.1). **One key = one application/domain** (§2.3) |
| Personal / commercial | **No non-commercial restriction found.** Free plan "Free Forever" |
| Caching / storage | No explicit clause; docs ask clients to avoid polling and to cache. **After cancellation you may not keep showing the data** (§9.1), so purge on account closure |
| Attribution | **Mandatory:** "Football data provided by the Football-Data.org API" in a visible place (§7.1) |
| Private sharing / public | Not prohibited. Logos/crests need owners' consent (§9.2) |
| Credentials | "Developer credentials may not be stored in code repositories" (§6.1). Our env-var approach complies |
| Other | Fair use; service can be cancelled for excessive use (§3.3); no accuracy guarantee (§8.1) |

**Classification: BLOCKED (key) → expected PARTIAL** (delayed scores and schedules; 12 competitions only; no injuries/transfers).

---

## 4. Cricket — CricketData.org

### 4.1 Endpoint validation
| Check | Result | Evidence |
|---|---|---|
| Auth | `apikey` query parameter; keyless call returns `{"status":"failure","reason":"Invalid API Key"}` | **TESTED** |
| Documented endpoints | countries, currentMatches, matches, players, players_info, series (search), series_info, match_info; fantasy: match_squad, match_scorecard, match_points | DOCS |
| **Standings / points table** | **No `series_points` or rankings endpoint in the official docs.** `match_points` is fantasy points, not a league table | DOCS (absence). Script probes `series_points` anyway |
| Upcoming-fixture horizon | "Matches will have the upcoming list of games approximately **1–2 weeks in advance**" | DOCS (FAQ) |
| Latency | Unregistered ≈ 5-minute lag; registered ≈ 30 seconds | DOCS (terms) |
| Quota | 100 hits/day; daily quota; responses carry `hitsToday`/`hitsLimit`; "FREE vs PAID changes usage volume, not data type" | DOCS |
| Coverage of India, Tests, ODIs, T20Is, WTC, ICC events, IPL | — | **BLOCKED**. Script searches the series list for each keyword and reports counts |
| Field quality, duplicates, `dateTimeGMT` → JST | — | **BLOCKED**; script checks |

### 4.2 Challenges from the docs
1. **"What's coming up" is short-sighted for cricket.** The `matches` list covers roughly 1–2 weeks ahead. Longer horizons (a Test series in two months, the next ICC event) would need `series_info` for each known series **[ASSUMPTION; to test]**, or Wikipedia season pages.
2. **No standings from this provider.** Points tables must be derived (see §5.3) or taken from Wikipedia or Sportmonks.

### 4.3 Calls per manual refresh
| Action | Hits |
|---|---|
| `currentMatches` | 1 |
| `matches` (upcoming list) | 1 |
| `series_info` for each followed series (e.g. India tour, IPL, ICC event) | 1 each, typically 1–3 |
| **Typical refresh** | **3–5** → ~20–30 refreshes/day within 100 hits |
| Avoid | Fantasy endpoints (reported 10 hits each on free **[SECONDARY]**) |

### 4.4 Terms [DOCS: cricketdata.org/terms-of-use, undated, © 2022]
| Question | Answer |
|---|---|
| Automated access | Yes. Registered key gives 30 s latency. Multiple accounts or shared keys forbidden |
| Personal / commercial | **"only for your personal and non-commercial use"**. Commercial use = any remuneration, needs paid credits |
| Caching / storage | **Ambiguous.** Materials may not be "copied, reproduced, … compiled" without written permission; one personal backup copy allowed. A local response cache is arguably personal use, but "compiled" could cover a database |
| Attribution | Link-back when sharing socially; **no hot-linking of images** |
| Private sharing (multi-user) | **Grey at best.** Use "on any other web site or networked computer environment … for any purpose other than personal, non-commercial use" is prohibited |
| Public / commercial | Needs paid credits and likely written permission |
| Other | Fair-use suspension; IP-distribution forbidden; no accuracy warranty |

**Classification: BLOCKED** for two reasons: (1) the key test is needed for coverage; (2) **written confirmation from CricketData.org** (contact@cricketdata.org) is needed that a local cache and a small private multi-user app count as personal, non-commercial use. Until then, design should treat it as **single-user only**.

---

## 5. Cricket — Cricsheet

### 5.1 Validation results [TESTED]
| Check | Result |
|---|---|
| Access | `https://cricsheet.org/downloads/recently_added_30_json.zip` (1.6 MB) and `ipl_json.zip` (5.2 MB), HTTP 200, no key. Stored outside the repo |
| Recent archive contents | **269 matches**: 200 T20, 44 ODI, 18 multi-day domestic, 7 Tests; 220 men's, 49 women's |
| Freshness | Latest match date **2026-12-21** on 2026-12-31. The Adelaide Test (ended 2026-12-21) is present; the Melbourne Test (started 2026-12-26) is not. **Lag ≈ 3–10 days**. Not for "recent results" in the UI |
| India coverage | 8 India matches in the 30-day window: men's Tests v NZ (2 draws), men's ODIs v Sri Lanka (3), women's Test + ODIs v South Africa |
| ICC events | "ICC Cricket World Cup Qualifier Play-off" (28 matches), "ICC Women's Emerging Nations Trophy" (10) |
| Schema consistency | All 269 on data version 1.3.0; **0 missing outcomes, 0 missing player registries**; consistent `info` keys (`event`, `match_type`, `season`, `teams`, `outcome`, `registry`, `dates`, `venue`, `toss`) |
| Stable identifiers | `info.registry.people` gives stable person IDs (also links to the Cricsheet people register) |
| Timestamps | **Dates only, no start times, no time zone.** Fine for history, unusable for scheduling |
| WTC | No explicit WTC marker found in the sampled `event` fields. Tests are labelled by tour (e.g. "New Zealand tour of Australia"). WTC membership must be mapped separately **[TESTED, sample only]** |

### 5.2 Accuracy check: derived IPL 2026 table vs published
Derived by [spikes/cricsheet.py](../../spikes/cricsheet.py) from 74 IPL 2026 matches (playoffs excluded via `event.stage`):

| Team | Derived Pts | Derived NRR | Published Pts | Published NRR | Match? |
|---|---|---|---|---|---|
| Royal Challengers Bengaluru | 18 | +0.794 | 18 | +0.783 | Pts ✅, NRR off by 0.011 |
| Gujarat Titans | 18 | +0.695 | 18 | +0.695 | ✅ |
| Sunrisers Hyderabad | 18 | +0.524 | 18 | +0.524 | ✅ |
| Rajasthan Royals | 16 | +0.189 | 16 | — | Pts ✅ (4th, final playoff berth) |
| Mumbai Indians / Lucknow Super Giants | 8 / 8 | −0.584 / −0.751 | 8 / 8, LSG bottom | — | ✅ |

Published figures from [Free Press Journal](https://www.freepressjournal.in/sports/ipl-2026-qualification-race-ends-check-final-standings-and-top-4-playoff-teams), [Wisden](https://www.wisden.com/series/ipl-2026/cricket-news/ipl-2026-points-table-after-league-stage-latest-standings-and-net-run-rate-after-rr-beat-mi-and-dc-beat-kkr) and [Daily Mirror](https://www.dailymirror.lk/breaking-news/IPL-2026-Points-Table-Group-Tables-Standings/108-336628) (secondary press reproductions of the official table).

**Result spot-check:** Cricsheet records New Zealand beat Australia by 77 runs (Adelaide, 2nd Test). Confirmed by [Al Jazeera](https://www.aljazeera.com/sports/2026/12/21/new-zealand-australia-second-test-adelaide-fisher-ravindra-rae-cricket) and [Khaleej Times](https://www.khaleejtimes.com/cricket/new-zealand-beat-australia-by-77-runs-to-win-second-test-thriller-2).

**Conclusion:** positions, points and most NRR values match. The small RCB NRR gap is consistent with an edge case (rain-reduced match or super over) in my simplified NRR maths **[ASSUMPTION]**. Production logic must implement the full ICC NRR rules and be tested against a known season.

### 5.3 Suitability
| Use | Verdict |
|---|---|
| Historical results, scorecards, player career stats | **PASS**: rich, consistent, open licence |
| Derived league tables (IPL, BBL, etc.) after the fact | **PASS** with full NRR rules |
| Derived WTC table | **PARTIAL**: needs a manual mapping of which Tests are WTC matches, the points system, and **over-rate penalty deductions**, which are published only in ICC press releases. A derived WTC table will drift from the official one |
| Fixtures, live or same-day results | **FAIL**: no fixtures; 3–10 day lag; no start times |

### 5.4 Refresh cost
Not per manual refresh. Download `recently_added_2_json.zip` or `_7_` once a day or week (cached). No published bandwidth policy; incremental zips are the polite route **[DOCS: absence of policy]**.

### 5.5 Terms [DOCS: cricsheet.org/licensing; ODC-BY 1.0]
- Open Data Commons Attribution licence (XML: CC BY 4.0). **Commercial use allowed.** Caching and storage allowed.
- **Attribution:** private use needs none. Use "to Persons other than You" is public use. **Sharing with friends or family counts as public**, so show a notice such as "Contains information from Cricsheet, made available under the ODC Attribution License", with links.

**Classification: PASS** (history and derived analytics) / **FAIL** (fixtures, live).

---

## 6. Authoritative alternatives to Wikipedia for cricket rankings and standings

| Need | Official source | Machine-readable? | Terms | Verdict |
|---|---|---|---|---|
| ICC team and player rankings | icc-cricket.com/rankings | No API; **403 to scripts** **[TESTED]**; JS-rendered | Personal viewing/extracts; no commercial use; acknowledge ICC **[DOCS]** | Manual reference / link-out only |
| WTC standings | icc-cricket.com WTC standings page | JS-rendered, no rows in HTML **[DOCS]** | Same | Link-out; derived table drifts (§5.3) |
| IPL points table | iplt20.com/points-table/men | JS-rendered **[DOCS]** | "may not reproduce, publish … display … without prior written authorization of the BCCI" **[DOCS]** | **Copying prohibited**. Deriving our own table from results is fine |
| All of the above, licensed | **Sportmonks Cricket** `team-rankings`, `standings/season/{id}` | Yes (REST, key) | Commercial licence | **€29/mo** Major (IPL, T20 WCs); internationals need World **€75/mo**; 14-day trial; **no player rankings endpoint found** **[DOCS]** |
| CricketData.org | — | No rankings/points endpoint documented | — | Not a source |

**Conclusion:** there is **no free, authoritative, machine-readable source** for ICC rankings, the WTC table or the IPL table. The realistic options:
1. **Derive** league tables from results (works well for IPL: §5.2). Show "computed" and link to the official page.
2. **Link out** to ICC/IPL pages for rankings and WTC.
3. **Wikipedia** as a labelled, non-authoritative fallback.
4. **Pay** Sportmonks €29–75/mo for licensed tables and team rankings.

---

## 7. Data quality and freshness observations

| Provider | Observation | Evidence |
|---|---|---|
| Cricsheet | Excellent consistency (0 missing outcomes/registries in 269). 3–10 day lag. Dates without times | TESTED |
| football-data.org | Scores and schedules delayed on free; delay size unknown | DOCS; BLOCKED |
| BALLDONTLIE | Self-declared possible errors, duplicates, staleness; must not be presented as official | DOCS; BLOCKED |
| CricketData.org | ~30 s latency with key; 1–2 week fixture horizon; no accuracy warranty | DOCS; BLOCKED |
| All | Off-season/mid-season test date; live-match behaviour untested | — |

**Timezone handling:** the common helper parses ISO-8601 and converts with `zoneinfo` `Asia/Tokyo` (UTC+9, no DST). It is checked indirectly on keyless data. Naive timestamps (e.g. CricketData `dateTimeGMT` without an offset) are treated as UTC **[ASSUMPTION; verify with key]**. Cricsheet has no times at all.

---

## 8. Remaining technical uncertainties

1. Every BLOCKED item in §2–§4 (needs keys).
2. Whether BALLDONTLIE flags the NBA Cup final and play-in games.
3. The actual size of football-data.org's free-tier score and schedule delay.
4. CricketData.org's coverage of WTC, ICC events and IPL, and whether `series_info` gives longer-range fixtures.
5. CricketData.org's written stance on caching and private multi-user use.
6. Exact NRR edge cases (DLS, super overs) for derived cricket tables.
7. WTC membership mapping and penalty data.
8. In-season live behaviour of every provider.

---

## 9. Primary and fallback recommendations (per validated area)

| Sport | Primary | Fallback | Status |
|---|---|---|---|
| Soccer | football-data.org (free; attribution line) | openfootball (international schedules), OpenLigaDB (Bundesliga); FPL for PL availability | Proceed once key test passes |
| NBA | BALLDONTLIE free (computed standings) | None free and compliant. Upgrade: GOAT $39.99 for standings, ALL-STAR $9.99 for injuries | Proceed once key test passes |
| Cricket fixtures/live | CricketData.org (single-user until permission) | Wikipedia season pages (labelled); manual link-outs | Blocked on key + permission |
| Cricket history/tables | Cricsheet (derived tables, ODC-BY notice) | Sportmonks (paid) | Proceed |
| Cricket rankings / WTC | Link out to ICC | Wikipedia (labelled) or Sportmonks €29–75 | Accept a gap for MVP |

---

## 10. Final recommendation

**Proceed to system design with:**
1. **F1** (Jolpica + OpenF1) and **MLB** (MLB Stats API). Both are keyless, validated in revision 1, and have no new concerns.
2. **Soccer** (football-data.org) and **NBA** (BALLDONTLIE), **conditional on a successful key run** of the spike scripts. Both providers have acceptable terms. Design for delayed data (soccer) and computed standings with explicit tiebreak logic (NBA).
3. **Cricket, in reduced form:** results history and derived league tables from Cricsheet, plus link-outs for rankings and WTC. **Live fixtures/results via CricketData.org only after** the key test and written permission. Design the cricket adapter as single-user until then.

**Do not proceed to design yet with:** tennis (no compliant free source) and MotoGP (terms unread). Unchanged from revision 2.

### Assumptions challenged by this spike
| Earlier assumption | What the evidence says |
|---|---|
| "football-data.org free = delayed scores" | **Schedules are delayed too.** Last-minute changes can show late |
| "CricketData.org covers upcoming fixtures" | Only **~1–2 weeks ahead** via `matches`. Longer horizons need per-series calls or another source |
| "CricketData.org may have a points-table endpoint" | **Not documented.** Standings must be derived or bought |
| "Personal-use terms are enough for a small private app" | **CricketData.org's terms make private multi-user use grey.** Cricsheet treats sharing with friends as public use (attribution required). football-data.org allows one app per key and requires purge on cancellation |
| "Wikipedia is the only route to rankings" | Still true for **free and machine-readable**. Official pages are for viewing only; Sportmonks is the licensed route |
| "Derived standings are a reasonable substitute" | **Validated for IPL** (positions and points exact, NRR within 0.011). **Not reliable for WTC** (penalties, match mapping). NBA tiebreakers still unproven |
| "Revision 2's cricket $0 combination is enough" | For personal, single-user use: **yes for history and tables, pending for fixtures/live**. Rankings and WTC remain link-outs |

---

## 11. Next steps for you
1. Register the three free accounts (§1 of [spikes/README.md](../../spikes/README.md)), set the environment variables in a terminal, and run the scripts. Share the output (never the keys) to complete the BLOCKED sections.
2. Run `football_data.py` once more **during a live PL or CL match** to measure the delay.
3. Email CricketData.org (contact@cricketdata.org) to ask whether a local cache and a private app for a few people count as personal, non-commercial use.
4. Decide whether $9.99–$39.99/mo (BALLDONTLIE) or €29/mo (Sportmonks) is worth paying for official-style standings and rankings.

---

## 12. Sources

**Tested today:**
- `api.football-data.org/v4/competitions`
- `api.balldontlie.io/v1/teams`
- `api.cricapi.com/v1/currentMatches`
- `cricsheet.org/downloads/recently_added_30_json.zip`
- `cricsheet.org/downloads/ipl_json.zip`
- `icc-cricket.com`: 403

**Terms and docs read today:**
- BALLDONTLIE terms: https://www.balldontlie.io/terms ; docs: https://docs.balldontlie.io/
- football-data.org terms (bottom of page): https://www.football-data.org/about ; pricing: https://www.football-data.org/pricing ; policies: https://docs.football-data.org/general/v4/policies.html
- CricketData.org terms: https://cricketdata.org/terms-of-use/ ; pricing and FAQ: https://cricketdata.org/pricing/
- Cricsheet licensing: https://cricsheet.org/licensing/ ; ODC-BY 1.0: https://opendatacommons.org/licenses/by/1-0/ ; downloads: https://cricsheet.org/downloads/
- ICC website terms: https://www.icc-cricket.com/about/the-icc/legal-notices/website-terms-of-use ; rankings: https://www.icc-cricket.com/rankings
- IPL terms: https://www.iplt20.com/terms-and-conditions ; points table: https://www.iplt20.com/points-table/men
- Sportmonks cricket pricing: https://www.sportmonks.com/cricket-api/plans-pricing/

**Comparison sources (secondary):**
- IPL 2026 table: Free Press Journal, Wisden, Daily Mirror (links in §5.2)
- NZ v AUS result: Al Jazeera, Khaleej Times (links in §5.2)
