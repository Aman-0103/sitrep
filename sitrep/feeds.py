"""Fetch the feeds listed in feeds.yml."""

import calendar
import re
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import feedparser
import requests
import yaml

from sitrep.text import calm, plain, snippet

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; FeedReader/1.0)",
    "Accept": "application/rss+xml, application/atom+xml, application/xml;q=0.9, */*;q=0.8",
}
EDITIONS = {
    "india": {"hl": "en-IN", "gl": "IN", "ceid": "IN:en"},
    "world": {"hl": "en-US", "gl": "US", "ceid": "US:en"},
}
# Google News writes some outlets more than one way.
SAME_OUTLET = {"pib.gov.in": "PIB", "Livemint": "Mint", "financialexpress.com": "The Financial Express"}
EDITIONS["fact_check"] = EDITIONS["india"]
FACT_CHECK_DAYS = 3


@dataclass(frozen=True)
class Feed:
    name: str
    side: str  # "india", "world" or "fact_check"
    url: str
    outlet: str | None  # None when each story names its own
    quiet_days: int = 3  # days without news before the brief warns about it


@dataclass(frozen=True)
class Item:
    title: str
    url: str
    outlet: str
    published: datetime
    snippet: str
    side: str


def load_feeds(path="feeds.yml", days=1):
    """The feeds. Google News searches look back `days` days; fact-check searches always 3."""
    with open(path, encoding="utf-8") as file:
        listed = yaml.safe_load(file)
    feeds = []
    for side in ("india", "world", "fact_check"):
        for entry in listed[side]:
            if "search" in entry:
                back = FACT_CHECK_DAYS if side == "fact_check" else days
                query = urlencode({"q": f"{entry['search']} when:{back}d", **EDITIONS[side]})
                url = f"https://news.google.com/rss/search?{query}"
                feeds.append(Feed(entry["name"], side, url, entry.get("outlet"), entry.get("quiet_days", 3)))
            else:
                feeds.append(Feed(entry["name"], side, entry["url"], entry["name"], entry.get("quiet_days", 3)))
    return feeds


def _name(source):
    """Some outlets come through as a web address."""
    name = re.sub(r"^(?:https?://)?(?:www\.)?|/$", "", source)
    return SAME_OUTLET.get(name, name)


def parse(feed, content, now):
    """Turn a feed's XML into items."""
    items = []
    for entry in feedparser.parse(content).entries:
        stamp = entry.get("published_parsed") or entry.get("updated_parsed")
        title, url = plain(entry.get("title")), entry.get("link", "")
        if not stamp or not title or not url.startswith(("http://", "https://")):
            continue
        published = datetime.fromtimestamp(calendar.timegm(stamp), timezone.utc)
        if published > now + timedelta(hours=12):
            continue
        source = plain(entry.get("source", {}).get("title"))
        google = "news.google.com" in feed.url
        if google and source:
            title = re.sub(rf"\s+-\s+(?:www\.)?{re.escape(source)}$", "", title)
            if source == "The Economic Times" and len(title) == 106:
                title = title.rsplit(" ", 1)[0] + "…"  # they cut long headlines off mid-word
        title = calm(re.sub(r"\s+\|\s+[^|]{1,30}$|^\([\w ]{2,20}\)\s+", "", title))
        items.append(
            Item(
                title=title,
                url=url,
                outlet=feed.outlet or _name(source) or feed.name,
                published=min(published, now),
                # Google News puts a list of links where a summary would be.
                snippet="" if google else snippet(entry.get("summary"), title),
                side=feed.side,
            )
        )
    return items


def fetch(feed, now):
    """A feed's items, or None if anything at all went wrong."""
    try:
        response = requests.get(feed.url, headers=HEADERS, timeout=20)
        response.raise_for_status()
        return parse(feed, response.content, now)
    except Exception as error:
        print(f"{feed.name} failed: {error}")
        return None


def fetch_all(feeds, now):
    """One at a time, because Google News turns away bursts. Failures get two more tries."""
    fetched = dict.fromkeys(feeds)
    for wait in (0, 30, 90):
        if failed := [feed for feed in feeds if fetched[feed] is None]:
            time.sleep(wait)
            fetched.update((feed, fetch(feed, now)) for feed in failed)
    return {feed: items or [] for feed, items in fetched.items()}
