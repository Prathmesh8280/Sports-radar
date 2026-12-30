"""Event importance engine: deterministic, sport-specific, explainable.

Two independent scores (0-100):
  personal     - how much THIS user cares (favourites, followed sport, preferred competition)
  significance - how much the event matters in its sport (stage, rivalry, title stakes)

    total = 0.55 * personal + 0.45 * significance

Every rule that fires adds a human-readable reason. Missing context adds a
*limitation* instead of guessed significance. Change weights here, in one place;
bump RULES_VERSION when you do.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from pydantic import BaseModel

from ..db.models import Athlete, Event, Standing, Team
from .preferences import Preferences

RULES_VERSION = "2026-12-31.2"

PERSONAL_WEIGHT = 0.55
SIGNIFICANCE_WEIGHT = 0.45

FAVOURITE_POINTS = 60
SECOND_FAVOURITE_POINTS = 10
PREFERRED_COMPETITION_POINTS = 20
INTEREST_POINTS_PER_LEVEL = 8  # interest 1..5 -> 8..40

LEVELS = [(70, "must-watch"), (50, "high"), (30, "medium"), (0, "low")]


class Assessment(BaseModel):
    personal: int
    significance: int
    total: int
    level: str
    reasons: list[str]
    limitations: list[str]
    rules_version: str = RULES_VERSION


@dataclass
class Context:
    """Read-only lookups the rules may use. Built once per request."""

    teams: dict[int, Team] = field(default_factory=dict)
    athletes: dict[int, Athlete] = field(default_factory=dict)
    # standings keyed by (competition_id, season_id)
    standings: dict[tuple[int, int | None], list[Standing]] = field(default_factory=dict)


@dataclass
class _Score:
    value: int = 0
    reasons: list[str] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)

    def add(self, points: int, reason: str) -> None:
        self.value += points
        self.reasons.append(reason)


def _names_for_participant(p, ctx: Context) -> set[str]:
    names = {p.display_name.lower()}
    team = ctx.teams.get(p.team_id) if p.team_id else None
    if team:
        names |= {n.lower() for n in [team.name, team.short_name, team.abbreviation, *(team.aliases or [])] if n}
    athlete = ctx.athletes.get(p.athlete_id) if p.athlete_id else None
    if athlete:
        names.add(athlete.name.lower())
    return names


# --- personal relevance ------------------------------------------------------

def personal_relevance(event: Event, prefs: Preferences, ctx: Context) -> _Score:
    score = _Score()
    sport_pref = prefs.sport_pref(event.sport_id)
    if not sport_pref or not sport_pref.followed:
        score.limitations.append("You don't follow this sport")
        return score

    favourites = [f for f in prefs.favorite_teams if f.sport == event.sport_id] + \
                 [f for f in prefs.favorite_athletes if f.sport == event.sport_id]
    matched: list[str] = []
    for p in event.participants:
        names = _names_for_participant(p, ctx)
        for fav in favourites:
            keys = {fav.name.lower(), *(a.lower() for a in fav.aliases)}
            if names & keys and fav.name not in matched:
                matched.append(fav.name)
    for i, name in enumerate(matched):
        score.add(FAVOURITE_POINTS if i == 0 else SECOND_FAVOURITE_POINTS, f"{name} is one of your favourites")

    comp_name = (event.competition.name if event.competition else "").lower()
    for pc in prefs.preferred_competitions:
        if pc.sport == event.sport_id and pc.name.lower() in comp_name:
            score.add(PREFERRED_COMPETITION_POINTS, f"Part of {pc.name}, a competition you follow")
            break

    sport_label = event.sport_id.upper() if len(event.sport_id) <= 3 else event.sport_id.capitalize()
    score.add(sport_pref.interest * INTEREST_POINTS_PER_LEVEL, f"You follow {sport_label} (interest {sport_pref.interest}/5)")
    score.value = min(score.value, 100)
    return score


# --- sporting significance: one function per sport ---------------------------

def _record_pct(st: Standing | None) -> float | None:
    if not st or not st.played:
        return None
    return ((st.wins or 0) + 0.5 * (st.draws or 0)) / st.played


def _nfl(event: Event, ctx: Context) -> _Score:
    s = _Score()
    extra = event.extra or {}
    game_type = extra.get("game_type", "REG")
    playoff = {"WC": (70, "Wild Card playoff game"), "DIV": (80, "Divisional-round playoff game"),
               "CON": (90, "Conference championship: winner goes to the Super Bowl"),
               "SB": (100, "Super Bowl")}
    if game_type in playoff:
        pts, reason = playoff[game_type]
        s.add(pts, reason)
        return s
    s.add(35, "NFL regular-season game (17-game season, every game matters)")
    week = extra.get("week") or 0
    if week >= 15:
        s.add(10, f"Week {week}: late season, when playoff places are decided")
    if extra.get("div_game"):
        s.add(10, "Divisional rivalry: affects the division title directly")
    table = ctx.standings.get((event.competition_id, event.season_id), [])
    by_team = {st.team_id: st for st in table}
    pcts = [_record_pct(by_team.get(p.team_id)) for p in event.participants]
    if not table:
        s.limitations.append("No standings available: playoff implications unknown")
    elif all(p is not None and p >= 0.5 for p in pcts):
        s.add(10, "Both teams have winning records (computed from results)")
    s.limitations.append("Exact playoff-clinching scenarios are not computed")
    return s


def _nba(event: Event, ctx: Context) -> _Score:
    s = _Score()
    stage = (event.stage or "").lower()
    if "playoff" in stage or (event.extra or {}).get("postseason"):
        s.add(75, "NBA playoff game")
        return s
    if "play-in" in stage:
        s.add(60, "Play-in game: last route into the playoffs")
        return s
    s.add(25, "NBA regular-season game (82-game season)")
    s.limitations.append("Standings not available from this source: playoff-race context unknown")
    return s


def _mlb(event: Event, ctx: Context) -> _Score:
    s = _Score()
    stage = (event.stage or "").lower()
    if "world series" in stage:
        s.add(100, "World Series")
    elif "spring" in stage or "exhibition" in stage:
        s.add(5, "Spring training / exhibition: results don't count")
    elif "postseason" in stage or "playoff" in stage:
        s.add(75, "MLB postseason game")
    else:
        s.add(15, "MLB regular-season game (162-game season, single games matter less)")
        s.limitations.append("Pennant-race context not computed")
    return s


def _motorsport(event: Event, ctx: Context, base: int, label: str) -> _Score:
    s = _Score()
    extra = event.extra or {}
    total, rnd = extra.get("total_rounds"), extra.get("round")
    s.add(base, f"{label} Grand Prix" + (f": one of only {total} this season" if total else ""))
    if rnd and total and rnd == total:
        s.add(15, "Season finale")
    table = ctx.standings.get((event.competition_id, event.season_id), [])
    drivers = sorted((st for st in table if st.group_label == "Drivers" and st.points is not None),
                     key=lambda st: -(st.points or 0))
    if rnd and not total:
        s.reasons.append(f"Round {rnd} of the season")
        s.limitations.append("Season length not provided by this source: finale and title context unknown")
    elif not rnd or not total:
        s.limitations.append("Round information unavailable: championship context unknown")
    elif len(drivers) < 2:
        s.limitations.append("No championship standings for this season yet: title context unknown")
    else:
        remaining = total - rnd + 1
        gap = (drivers[0].points or 0) - (drivers[1].points or 0)
        if remaining <= 3:
            if gap <= remaining * 25:
                s.add(20, f"Title still open: {drivers[0].display_name} leads {drivers[1].display_name} "
                          f"by {gap:g} pts with {remaining} race(s) left (sprint points ignored)")
            else:
                s.reasons.append(f"Championship already decided in {drivers[0].display_name}'s favour")
    return s


def _cricket(event: Event, ctx: Context) -> _Score:
    s = _Score()
    extra = event.extra or {}
    stage = (event.stage or "").lower()
    fmt = (extra.get("format") or event.stage or "").upper()
    if "final" in stage and "semi" not in stage:
        s.add(100, "Final")
    elif "semi" in stage:
        s.add(85, "Semi-final")
    elif any(k in stage for k in ("qualifier", "eliminator", "knockout")):
        s.add(70, "Knockout match")
    elif fmt == "TEST":
        s.add(40, "Test match: five days, the format's highest level")
        if extra.get("is_wtc"):
            s.add(10, "Counts toward the ICC World Test Championship")
    elif fmt in ("ODI", "T20I"):
        s.add(30, f"International {fmt}")
    elif fmt == "T20":
        s.add(25, "T20 franchise-league match")
    else:
        s.add(25, "Cricket match")
    s.limitations.append("Series and points-table context not available from this source")
    return s


def _soccer(event: Event, ctx: Context) -> _Score:
    s = _Score()
    stage = (event.stage or "").lower()
    if stage == "final" or stage.endswith(" final"):
        s.add(100, "Final")
    elif any(k in stage for k in ("semi", "quarter", "round of", "knockout", "play-off")):
        s.add(70, "Knockout tie")
    else:
        s.add(30, "League match")
        s.limitations.append("Table and qualification context not computed")
    return s


def _default(event: Event, ctx: Context) -> _Score:
    s = _Score()
    s.add(25, "Scheduled event")
    s.limitations.append("No sport-specific importance rules yet")
    return s


SIGNIFICANCE_RULES = {
    "nfl": _nfl,
    "nba": _nba,
    "mlb": _mlb,
    "f1": lambda e, c: _motorsport(e, c, 55, "Formula 1"),
    "motogp": lambda e, c: _motorsport(e, c, 50, "MotoGP"),
    "cricket": _cricket,
    "soccer": _soccer,
}


def assess(event: Event, prefs: Preferences, ctx: Context) -> Assessment:
    personal = personal_relevance(event, prefs, ctx)
    significance = SIGNIFICANCE_RULES.get(event.sport_id, _default)(event, ctx)
    significance.value = min(significance.value, 100)
    if event.status in ("postponed", "cancelled"):
        significance.limitations.append(f"Event is {event.status}")
    if event.status == "tbd":
        significance.limitations.append("Should have finished, but the source has not published a result yet")
    if not event.start_time_known:
        significance.limitations.append("Start time not announced yet: date only")
    if event.is_mock:
        significance.limitations.append("Sample data: not a real fixture")

    total = round(PERSONAL_WEIGHT * personal.value + SIGNIFICANCE_WEIGHT * significance.value)
    level = next(name for threshold, name in LEVELS if total >= threshold)
    # Must-watch requires a personal connection: big events in sports you don't follow never jump the queue.
    if level == "must-watch" and personal.value == 0:
        level = "high"
    return Assessment(
        personal=personal.value,
        significance=significance.value,
        total=total,
        level=level,
        reasons=personal.reasons + significance.reasons,
        limitations=personal.limitations + significance.limitations,
    )
