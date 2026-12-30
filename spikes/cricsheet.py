"""Spike: Cricsheet JSON archives (no key).

Reads one or more Cricsheet *_json.zip archives (downloaded separately, kept
OUT of the repo) and reports coverage, freshness, field consistency, and a
derived IPL-style points table with net run rate for one competition season.

Usage:  python spikes/cricsheet.py <archive.zip> [<archive.zip> ...] [--event "Indian Premier League" --season 2026]
Downloads:  https://cricsheet.org/downloads/  (e.g. recently_added_30_json.zip, ipl_json.zip)
"""
from __future__ import annotations

import argparse
import json
import zipfile
from collections import Counter, defaultdict
from datetime import date


def overs_to_balls(overs: float) -> int:
    whole = int(overs)
    return whole * 6 + round((overs - whole) * 10)


def innings_totals(innings: dict, balls_per_over: int = 6) -> tuple[int, int, int]:
    """Return (runs, wickets, legal_balls) for one innings."""
    runs = wkts = balls = 0
    for over in innings.get("overs", []):
        for d in over["deliveries"]:
            runs += d["runs"]["total"]
            wkts += len(d.get("wickets", []))
            extras = d.get("extras", {})
            if "wides" not in extras and "noballs" not in extras:
                balls += 1
    return runs, wkts, balls


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("archives", nargs="+")
    ap.add_argument("--event")
    ap.add_argument("--season")
    args = ap.parse_args()

    matches = []
    for path in args.archives:
        with zipfile.ZipFile(path) as zf:
            for name in zf.namelist():
                if name.endswith(".json"):
                    matches.append((name, json.loads(zf.read(name))))
    print(f"Loaded {len(matches)} matches from {len(args.archives)} archive(s)")

    types = Counter(m["info"].get("match_type") for _, m in matches)
    genders = Counter(m["info"].get("gender") for _, m in matches)
    events = Counter(m["info"].get("event", {}).get("name", "(none)") for _, m in matches)
    last_dates = sorted(m["info"]["dates"][-1] for _, m in matches)
    print(f"match_type: {dict(types)}\ngender: {dict(genders)}")
    print(f"date range: {last_dates[0]} .. {last_dates[-1]} (today {date.today()})")
    print(f"versions: {Counter(m['meta'].get('data_version') for _, m in matches)}")
    print("top events:")
    for ev, n in events.most_common(15):
        print(f"  {n:4}  {ev}")
    india = [m for _, m in matches if "India" in m["info"].get("teams", [])]
    print(f"matches with India (men+women): {len(india)}")
    no_outcome = sum(1 for _, m in matches if "outcome" not in m["info"])
    no_registry = sum(1 for _, m in matches if "registry" not in m["info"])
    print(f"missing outcome: {no_outcome}; missing player registry: {no_registry}")
    print(f"info keys (first match): {sorted(matches[0][1]['info'])}")

    if not args.event:
        return
    sel = [
        m for _, m in matches
        if m["info"].get("event", {}).get("name") == args.event
        and (not args.season or str(m["info"].get("season")) == args.season)
    ]
    print(f"\nDerived table for {args.event} {args.season or ''}: {len(sel)} matches")
    tbl = defaultdict(lambda: {"P": 0, "W": 0, "L": 0, "NR": 0, "Pts": 0, "rf": 0, "bf": 0, "ra": 0, "bb": 0})
    for m in sel:
        info = m["info"]
        stage = info.get("event", {}).get("stage")
        if stage:  # playoffs/finals do not count toward the league table
            continue
        t1, t2 = info["teams"]
        out = info.get("outcome", {})
        for t in (t1, t2):
            tbl[t]["P"] += 1
        winner = out.get("winner") or (out.get("eliminator") if out.get("result") == "tie" else None)
        if winner:
            loser = t2 if winner == t1 else t1
            tbl[winner]["W"] += 1
            tbl[winner]["Pts"] += 2
            tbl[loser]["L"] += 1
        else:
            for t in (t1, t2):
                tbl[t]["NR"] += 1
                tbl[t]["Pts"] += 1
            continue  # no-result matches are excluded from NRR
        overs_limit = info.get("overs", 20)
        for inn in m["innings"]:
            if inn.get("super_over"):
                continue
            bat = inn["team"]
            bowl = t2 if bat == t1 else t1
            runs, wkts, balls = innings_totals(inn)
            revised = inn.get("target", {}).get("overs")
            quota = overs_to_balls(revised) if revised else overs_limit * 6
            if wkts >= 10:  # all out: NRR counts the full (possibly DLS-revised) quota
                balls = quota
            tbl[bat]["rf"] += runs
            tbl[bat]["bf"] += balls
            tbl[bowl]["ra"] += runs
            tbl[bowl]["bb"] += balls
    rows = []
    for team, r in tbl.items():
        nrr = (r["rf"] / (r["bf"] / 6) if r["bf"] else 0) - (r["ra"] / (r["bb"] / 6) if r["bb"] else 0)
        rows.append((team, r, nrr))
    rows.sort(key=lambda x: (-x[1]["Pts"], -x[2]))
    for i, (team, r, nrr) in enumerate(rows, 1):
        print(f"  {i:2}. {team:30} P{r['P']:2} W{r['W']:2} L{r['L']:2} NR{r['NR']} Pts{r['Pts']:3} NRR {nrr:+.3f}")
    print("NOTE: NRR approximation; verify against the official table.")


if __name__ == "__main__":
    main()
