"""Spike: football-data.org v4 (free tier).

Checks Premier League and Champions League fixtures, results, standings,
stages, team identifiers, timestamps, and score delay behaviour.

Usage:  FOOTBALL_DATA_API_KEY=... python spikes/football_data.py
Without a key it only lists the free competition catalogue.
Free tier = 10 requests/minute.
"""
from __future__ import annotations

import os
from collections import Counter
from datetime import date, timedelta

from _common import calls_made, get_json, section, to_jst

BASE = "https://api.football-data.org/v4"
MIN_INTERVAL = 6.5  # 10 req/min


def fd(path: str, key: str | None):
    headers = {"X-Auth-Token": key} if key else {}
    status, body, resp_headers = get_json("fd", f"{BASE}{path}", headers=headers, min_interval=MIN_INTERVAL)
    quota = {k: v for k, v in resp_headers.items() if k.lower().startswith("x-")}
    if quota:
        print(f"  [{path}] quota headers: {quota}")
    if status != 200:
        print(f"  {path} -> HTTP {status}: {str(body)[:200]}")
        return None
    return body


def show_matches(label: str, matches: list[dict], n: int = 4) -> None:
    print(f"  {label}: {len(matches)} matches")
    for m in matches[:n]:
        ft = m["score"]["fullTime"]
        print(
            f"    {m['utcDate']} | {to_jst(m['utcDate'])} | {m.get('stage')} md={m.get('matchday')} | "
            f"{m['homeTeam'].get('tla')}({m['homeTeam'].get('id')}) {ft['home']}-{ft['away']} "
            f"{m['awayTeam'].get('tla')}({m['awayTeam'].get('id')}) | {m['status']} | lastUpdated {m.get('lastUpdated')}"
        )


def main() -> None:
    key = os.environ.get("FOOTBALL_DATA_API_KEY", "").strip() or None

    section("Competition catalogue")
    comps = fd("/competitions", key)
    if comps:
        free = [c for c in comps["competitions"] if c.get("plan") == "TIER_ONE"]
        print(f"  {comps['count']} competitions listed, {len(free)} TIER_ONE: {[c['code'] for c in free]}")
    if not key:
        print("\nFOOTBALL_DATA_API_KEY not set: stopping after the keyless check. See spikes/README.md.")
        return

    today = date.today()
    for code in ("PL", "CL"):
        section(f"{code} matches")
        data = fd(f"/competitions/{code}/matches", key)
        if not data:
            continue
        matches = data["matches"]
        print(f"  match fields: {sorted(matches[0])}")
        print(f"  statuses: {Counter(m['status'] for m in matches)}")
        print(f"  stages: {Counter(m.get('stage') for m in matches)}")
        dup = [k for k, v in Counter(m['id'] for m in matches).items() if v > 1]
        print(f"  duplicate match ids: {len(dup)}")
        no_team = [m["id"] for m in matches if not m["homeTeam"].get("id") or not m["awayTeam"].get("id")]
        print(f"  matches with TBD/missing team ids: {len(no_team)}")
        finished = [m for m in matches if m["status"] == "FINISHED"]
        upcoming = [m for m in matches if m["status"] in ("SCHEDULED", "TIMED")]
        show_matches("recent results", finished[-4:])
        show_matches("upcoming", upcoming[:4])

        section(f"{code} standings")
        st = fd(f"/competitions/{code}/standings", key)
        if st:
            print(f"  season: {st['season']}")
            for table in st["standings"][:2]:
                print(f"  type={table['type']} stage={table.get('stage')} group={table.get('group')} rows={len(table['table'])}")
                for row in table["table"][:5]:
                    print(
                        f"    {row['position']:2}. {row['team']['tla']:4} id={row['team']['id']:<5} "
                        f"P{row['playedGames']} W{row['won']} D{row['draw']} L{row['lost']} "
                        f"GD{row['goalDifference']} Pts{row['points']}"
                    )

    section("Score-delay probe: today's PL/CL matches")
    window = fd(f"/matches?dateFrom={today}&dateTo={today + timedelta(days=1)}", key)
    if window:
        for m in window["matches"][:10]:
            print(f"  {m['competition']['code']} {m['status']} {m['utcDate']} lastUpdated={m.get('lastUpdated')} score={m['score']['fullTime']}")
        print("  Re-run during a live match to observe how far behind the free tier is.")

    section("Out-of-plan competition (expected 403 on free)")
    fd("/competitions/EL/matches", key)

    print(f"\nAPI calls made this run (cache misses): {calls_made}")


if __name__ == "__main__":
    main()
