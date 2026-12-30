from __future__ import annotations

from datetime import datetime

import pytest

from app.db.models import NewsArticle
from app.services.news import categorize, favourite_matches, parse_feed
from app.services.preferences import Preferences
from app.services.timeutil import iso_z, local_date

RSS = """<?xml version="1.0"?><rss version="2.0"><channel><title>t</title>
<item><title>Warriors trade for star forward</title><link>https://example.com/a</link>
<guid>a-1</guid><description><![CDATA[<p>Golden State <b>completes</b> a deal &amp; more.</p>]]></description>
<pubDate>Wed, 30 Dec 2026 22:15:00 GMT</pubDate></item>
<item><title>No link item</title></item>
</channel></rss>"""


def test_parse_rss_strips_html_and_converts_dates():
    items = parse_feed(RSS)
    assert len(items) == 1  # item without link skipped
    item = items[0]
    assert item.guid == "a-1"
    assert item.summary == "Golden State completes a deal & more."
    assert item.published_utc == datetime(2026, 12, 30, 22, 15)


def test_parse_refuses_entity_declarations():
    with pytest.raises(ValueError):
        parse_feed('<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "b">]><rss/>')


def test_categorize_keywords():
    assert "trade/transfer" in categorize("Warriors trade for star forward")
    assert "injury" in categorize("Curry ruled out with ankle injury")
    assert "coaching" in categorize("Team fires head coach")


def test_favourite_matching_is_sport_scoped():
    prefs = Preferences.model_validate({"favorite_teams": [{"sport": "nba", "name": "Golden State Warriors",
                                                              "aliases": ["Warriors", "GSW"]}]})
    nba = NewsArticle(title="Warriors win again", summary="", sport_id="nba")
    other = NewsArticle(title="Warriors rugby club news", summary="", sport_id="cricket")
    assert favourite_matches(nba, prefs) == ["Golden State Warriors"]
    assert favourite_matches(other, prefs) == []


def test_jst_bucketing_crosses_midnight():
    # 20:15 ET on Dec 31 = 01:15 UTC Jan 1 = 10:15 JST Jan 1
    utc = datetime(2027, 1, 1, 1, 15)
    assert local_date(utc, "Asia/Tokyo").isoformat() == "2027-01-01"
    assert local_date(utc, "America/New_York").isoformat() == "2026-12-31"
    assert iso_z(utc) == "2027-01-01T01:15:00Z"


def test_preferences_reject_unknown_timezone():
    with pytest.raises(ValueError):
        Preferences.model_validate({"timezone": "Mars/Olympus"})
