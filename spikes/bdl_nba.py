"""Spike: BALLDONTLIE NBA (free tier).

Checks teams, Golden State Warriors fixtures/results, pagination, timestamps,
and whether standings can be computed from game results.

Usage:  BALLDONTLIE_API_KEY=... python spikes/bdl_nba.py [season]
Season is the starting year (2026 = 2026-27). Free tier = 5 requests/minute,
so a full-season standings rebuild takes a few minutes on first run.
"""
from __future__ import annotations

import sys
from collections import Counter, defaultdict

from _common import calls_made, get_json, require_env, section, to_jst

BASE = "https://api.balldontlie.io/v1"
MIN_INTERVAL = 12.5  # 5 req/min on the free tier, with margin


def bdl(path: str, key: str):
    status, body, headers = get_json("bdl", f"{BASE}{path}", headers={"Authorization": key}, min_interval=MIN_INTERVAL)
    if status != 200:
        print(f"  {path} -> HTTP {status}: {str(body)[:200]}")
        rl = {k: v for k, v in headers.items() if "rate" in k.lower() or "limit" in k.lower()}
        if rl:
            print(f"  rate-limit headers: {rl}")
        return None
    return body


def fetch_games(key: str, query: str) -> list[dict]:
    games, cursor = [], None
    while True:
        page = bdl(f"/games?{query}&per_page=100" + (f"&cursor={cursor}" if cursor else ""), key)
        if page is None:
            break
        games.extend(page["data"])
        cursor = page.get("meta", {}).get("next_cursor")
        print(f"  fetched {len(games)} games (next_cursor={cursor})")
        if not cursor:
            break
    return games


def main() -> None:
    key = require_env("BALLDONTLIE_API_KEY")
    season = int(sys.argv[1]) if len(sys.argv) > 1 else 2026

    section("Teams")
    teams = bdl("/teams", key)
    if teams is None:
        return
    nba = [t for t in teams["data"] if t.get("conference") in ("East", "West")]
    print(f"  {len(teams['data'])} team records, {len(nba)} with East/West conference")
    print(f"  fields: {sorted(teams['data'][0])}")
    gsw = next(t for t in teams["data"] if t["abbreviation"] == "GSW")
    print(f"  Golden State Warriors: {gsw}")

    section(f"All games, season {season}")
    games = fetch_games(key, f"seasons[]={season}")
    if not games:
        return
    print(f"  game fields: {sorted(games[0])}")
    ids = Counter(g["id"] for g in games)
    print(f"  duplicates by id: {sum(1 for c in ids.values() if c > 1)}")
    print(f"  status values: {Counter(g['status'] for g in games).most_common(8)}")
    print(f"  postseason flags: {Counter(g['postseason'] for g in games)}")
    missing_dt = [g["id"] for g in games if not g.get("datetime")]
    print(f"  games without 'datetime': {len(missing_dt)}")

    section("Golden State Warriors")
    gsw_games = sorted(
        (g for g in games if gsw["id"] in (g["home_team"]["id"], g["visitor_team"]["id"])),
        key=lambda g: g.get("datetime") or g["date"],
    )
    final = [g for g in gsw_games if g["status"] == "Final"]
    upcoming = [g for g in gsw_games if g["status"] != "Final"]
    print(f"  {len(gsw_games)} games: {len(final)} final, {len(upcoming)} not final")
    for g in final[-3:] + upcoming[:3]:
        when = g.get("datetime") or g["date"]
        print(
            f"  {when} | {to_jst(when) if g.get('datetime') else 'no time'} | "
            f"{g['visitor_team']['abbreviation']} {g['visitor_team_score']} @ "
            f"{g['home_team']['abbreviation']} {g['home_team_score']} | {g['status']}"
        )

    section("Computed standings (regular season, Final games only)")
    record: dict[int, list[int]] = defaultdict(lambda: [0, 0])
    for g in games:
        if g["status"] != "Final" or g["postseason"]:
            continue
        h, v = g["home_team"]["id"], g["visitor_team"]["id"]
        home_won = g["home_team_score"] > g["visitor_team_score"]
        record[h][0 if home_won else 1] += 1
        record[v][1 if home_won else 0] += 1
    by_id = {t["id"]: t for t in nba}
    for conf in ("West", "East"):
        rows = sorted(
            ((by_id[t], w, l) for t, (w, l) in record.items() if t in by_id and by_id[t]["conference"] == conf),
            key=lambda r: (-(r[1] / max(r[1] + r[2], 1)), -r[1]),
        )
        print(f"  {conf}:")
        for i, (t, w, l) in enumerate(rows, 1):
            print(f"    {i:2}. {t['abbreviation']:4} {w:2}-{l:<2}")
    print("  NOTE: ties are not broken with NBA tiebreak rules; NBA Cup final is not excluded unless flagged.")

    section("Injuries endpoint (expected to need a paid tier)")
    bdl("/player_injuries?per_page=5", key)

    print(f"\nAPI calls made this run (cache misses): {calls_made}")


if __name__ == "__main__":
    main()
