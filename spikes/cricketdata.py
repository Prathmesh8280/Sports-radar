"""Spike: CricketData.org (CricAPI) free tier, 100 hits/day.

Spends roughly 6-10 hits per run (cached afterwards). Checks current matches,
upcoming fixtures, series coverage (India, Tests/ODIs/T20Is, WTC, ICC events,
IPL) and whether a points-table endpoint exists.

Usage:  CRICKETDATA_API_KEY=... python spikes/cricketdata.py
"""
from __future__ import annotations

from collections import Counter

from _common import calls_made, get_json, require_env, section, to_jst

BASE = "https://api.cricapi.com/v1"
KEYWORDS = ("india", "test", "odi", "t20i", "world test championship", "icc", "indian premier league", "ipl")


def cd(endpoint: str, key: str, **params):
    query = "&".join(f"{k}={v}" for k, v in params.items())
    status, body, _ = get_json("cricketdata", f"{BASE}/{endpoint}?apikey={key}" + (f"&{query}" if query else ""), min_interval=1.0)
    if status != 200 or not isinstance(body, dict):
        print(f"  {endpoint} -> HTTP {status}: {str(body)[:200]}")
        return None
    info = body.get("info", {})
    print(f"  [{endpoint}] status={body.get('status')} reason={body.get('reason')} info={info}")
    return body if body.get("status") == "success" else None


def describe_matches(label: str, matches: list[dict], n: int = 6) -> None:
    print(f"  {label}: {len(matches)}")
    if matches:
        print(f"  fields: {sorted(matches[0])}")
    for m in matches[:n]:
        gmt = m.get("dateTimeGMT")
        print(f"    {gmt} | {to_jst(gmt) if gmt else '-'} | {m.get('matchType')} | {m.get('name')} | {m.get('status')}")


def main() -> None:
    key = require_env("CRICKETDATA_API_KEY")

    section("currentMatches (live + recent)")
    cur = cd("currentMatches", key, offset=0)
    if cur:
        describe_matches("current", cur["data"])
        print(f"  matchType counts: {Counter(m.get('matchType') for m in cur['data'])}")

    section("matches (upcoming + recent list)")
    lst = cd("matches", key, offset=0)
    if lst:
        describe_matches("matches page 0", lst["data"])
        ids = Counter(m["id"] for m in lst["data"])
        print(f"  duplicate ids: {sum(1 for c in ids.values() if c > 1)}")
        india = [m for m in lst["data"] if any("india" in t.lower() for t in m.get("teams", []))]
        describe_matches("involving India", india, 4)

    section("series list, keyword coverage")
    found: dict[str, list[str]] = {k: [] for k in KEYWORDS}
    series_rows: list[dict] = []
    for offset in (0, 25):
        page = cd("series", key, offset=offset)
        if not page:
            break
        series_rows.extend(page["data"])
    for s in series_rows:
        name = s.get("name", "").lower()
        for k in KEYWORDS:
            if k in name:
                found[k].append(s["name"])
    print(f"  {len(series_rows)} series rows; fields: {sorted(series_rows[0]) if series_rows else []}")
    for k, names in found.items():
        print(f"  '{k}': {len(names)} e.g. {names[:2]}")

    target = next((s for s in series_rows if "premier league" in s["name"].lower() or "world test" in s["name"].lower()), None)
    if target:
        section(f"series_info + series_points for '{target['name']}'")
        info = cd("series_info", key, id=target["id"])
        if info:
            print(f"  info keys: {sorted(info['data'])}; matchList={len(info['data'].get('matchList', []))}")
        cd("series_points", key, id=target["id"])  # undocumented guess: reports success or failure

    print(f"\nAPI calls made this run (cache misses): {calls_made}")


if __name__ == "__main__":
    main()
