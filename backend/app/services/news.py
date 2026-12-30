"""News ingestion (RSS) and relevance.

What we store: headline, the summary exactly as the feed supplies it (HTML tags
stripped for display), link, source, timestamp. We never fetch article pages.
ESPN's RSS terms require crediting ESPN and linking back; the UI does both.

Relevance is computed at read time against the *current* preferences, so editing
favourites immediately re-ranks the news panel.
"""
from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime
from email.utils import parsedate_to_datetime

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import FeedConfig
from ..db.models import Athlete, NewsArticle, NewsLink, Team
from .preferences import Preferences
from .timeutil import to_naive_utc, utcnow

CATEGORY_RULES: dict[str, re.Pattern[str]] = {
    "injury": re.compile(r"\b(injur\w*|hamstring|ankle|knee|concussion|ruled out|sidelined|day-to-day|surgery)\b", re.I),
    "trade/transfer": re.compile(r"\b(trade[sd]?|transfer\w*|sign(s|ed|ing)?|waive[sd]?|released?|free agen\w*|contract|extension)\b", re.I),
    "coaching": re.compile(r"\b(coach\w*|manager|fired|sacked|hired|appoint\w*|team principal|coordinator)\b", re.I),
    "championship": re.compile(r"\b(champion\w*|title|playoffs?|clinch\w*|finals?|world cup|standings)\b", re.I),
    "announcement": re.compile(r"\b(announce\w*|confirm\w*|retire\w*|suspend\w*|ban(ned)?|calendar)\b", re.I),
}
TAG_RE = re.compile(r"<[^>]+>")


@dataclass
class FeedItem:
    guid: str
    title: str
    summary: str | None
    url: str
    published_utc: datetime | None


def _text(el: ET.Element | None) -> str | None:
    if el is None or el.text is None:
        return None
    return el.text.strip()


def _clean(raw: str | None) -> str | None:
    if not raw:
        return None
    return re.sub(r"\s+", " ", html.unescape(TAG_RE.sub(" ", raw))).strip() or None


def parse_feed(xml_text: str) -> list[FeedItem]:
    """Parse RSS 2.0 (and basic Atom) into FeedItems. Pure function."""
    # Feeds never need custom entities; refusing them blocks entity-expansion attacks
    # without adding a dependency (defusedxml would be the fuller option).
    if "<!ENTITY" in xml_text:
        raise ValueError("Feed declares XML entities; refusing to parse")
    root = ET.fromstring(xml_text)
    items: list[FeedItem] = []
    atom = "{http://www.w3.org/2005/Atom}"
    for item in root.iter("item"):
        link = _text(item.find("link"))
        title = _clean(_text(item.find("title")))
        if not link or not title:
            continue
        guid = _text(item.find("guid")) or link
        published = None
        if (pub := _text(item.find("pubDate"))):
            try:
                published = to_naive_utc(parsedate_to_datetime(pub))
            except (TypeError, ValueError):
                published = None
        items.append(FeedItem(guid=guid, title=title, summary=_clean(_text(item.find("description"))),
                              url=link, published_utc=published))
    for entry in root.iter(f"{atom}entry"):
        link_el = entry.find(f"{atom}link")
        link = link_el.get("href") if link_el is not None else None
        title = _clean(_text(entry.find(f"{atom}title")))
        if not link or not title:
            continue
        published = None
        if (pub := _text(entry.find(f"{atom}updated"))):
            try:
                published = to_naive_utc(datetime.fromisoformat(pub.replace("Z", "+00:00")))
            except ValueError:
                published = None
        items.append(FeedItem(guid=_text(entry.find(f"{atom}id")) or link, title=title,
                              summary=_clean(_text(entry.find(f"{atom}summary"))), url=link, published_utc=published))
    return items


def categorize(text: str) -> list[str]:
    return [name for name, pattern in CATEGORY_RULES.items() if pattern.search(text)]


def _name_pattern(name: str) -> re.Pattern[str]:
    # Short tokens (e.g. "GSW") must match exactly in upper case to avoid false hits.
    flags = 0 if len(name) <= 3 else re.I
    return re.compile(rf"\b{re.escape(name)}\b", flags)


def link_entities(session: Session, article: NewsArticle, sport: str) -> None:
    """Attach links to teams/athletes of the same sport mentioned in the article."""
    text = f"{article.title} {article.summary or ''}"
    existing = {(l.entity_type, l.entity_key) for l in article.links}
    for team in session.scalars(select(Team).where(Team.sport_id == sport)):
        for name in {team.name, *(team.aliases or [])}:
            if name and _name_pattern(name).search(text):
                key = ("team", str(team.id))
                if key not in existing:
                    article.links.append(NewsLink(entity_type="team", entity_key=str(team.id), reason=f"Mentions {team.name}"))
                    existing.add(key)
                break
    for ath in session.scalars(select(Athlete).where(Athlete.sport_id == sport)):
        surname = ath.name.split()[-1]
        if _name_pattern(ath.name).search(text) or (len(surname) > 3 and _name_pattern(surname).search(text)):
            key = ("athlete", str(ath.id))
            if key not in existing:
                article.links.append(NewsLink(entity_type="athlete", entity_key=str(ath.id), reason=f"Mentions {ath.name}"))
                existing.add(key)


def ingest_feed(session: Session, feed: FeedConfig, xml_text: str) -> int:
    """Upsert a feed's items by (source, guid). Returns the number of new articles."""
    now = utcnow()
    new = 0
    for item in parse_feed(xml_text):
        row = session.scalar(select(NewsArticle).where(NewsArticle.source_id == feed.source_id,
                                                       NewsArticle.guid == item.guid))
        if row is None:
            row = NewsArticle(source_id=feed.source_id, guid=item.guid, title=item.title, summary=item.summary,
                              url=item.url, published_utc=item.published_utc or now, sport_id=feed.sport,
                              categories=categorize(f"{item.title} {item.summary or ''}"), is_mock=False,
                              fetched_at=now)
            session.add(row)
            new += 1
        else:
            row.title, row.summary, row.url = item.title, item.summary, item.url
            row.categories = categorize(f"{item.title} {item.summary or ''}")
            row.fetched_at = now
        link_entities(session, row, feed.sport)
    session.flush()
    return new


async def fetch_feed(client: httpx.AsyncClient, feed: FeedConfig) -> str:
    resp = await client.get(feed.url, follow_redirects=True)
    resp.raise_for_status()
    return resp.text


def favourite_matches(article: NewsArticle, prefs: Preferences) -> list[str]:
    """Which of the user's favourites the article mentions (same sport only)."""
    text = f"{article.title} {article.summary or ''}"
    hits = []
    for fav in [*prefs.favorite_teams, *prefs.favorite_athletes]:
        if fav.sport != article.sport_id:
            continue
        if any(_name_pattern(n).search(text) for n in [fav.name, *fav.aliases]):
            hits.append(fav.name)
    return hits
