"""Put the day's brief together and save it to /archive."""

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from sitrep import dedupe
from sitrep.feeds import fetch_all, load_feeds
from sitrep.rank import Rules

NAME = "Sitrep"
TAGLINE = "India's defence and geopolitics, every morning at six"
IST = ZoneInfo("Asia/Kolkata")
ARCHIVE = Path("archive")
TOP = 5
QUIET_DAYS = 3
MEMORY_DAYS = 7


def make(now, archive=ARCHIVE):
    rules, past = Rules.load(), earlier_briefs(now, archive)
    fetched = fetch_all(load_feeds(), now)
    since = window(now, past)
    items = [item for found in fetched.values() for item in found if item.published >= since]
    if not items:
        sys.exit("No feed returned anything, so the last brief stays up.")
    weight = dedupe.rarity(item.title for item in items)
    groups = dedupe.merge([story for item in items if (story := rules.judge(item))], weight)
    stories = dedupe.choose(groups, shown(past), weight)
    log_near_misses(items, groups, shown(past), weight, rules)
    return {
        "name": NAME,
        "date": now.astimezone(IST).date().isoformat(),
        "generated": now.astimezone(IST).isoformat(timespec="seconds"),
        **arrange(stories, rules),
        **feed_report(fetched, past, now),
    }


def log_near_misses(items, groups, seen, weight, rules):
    """Print the best stories that scored too low, to help tune keywords.yml."""
    weak = [story for item in items if (story := rules.score(item)) and story.score < rules.min_score]
    seen = seen + [(story.item.url, story.item.title) for group in groups for story in group]
    missed = dedupe.choose(dedupe.merge(weak, weight), seen, weight)
    print(f"Near misses (min_score is {rules.min_score}):")
    for section in rules.sections:
        print(f"  {section.title}")
        best = sorted((s for s in missed if s.section == section.key), key=lambda s: -s.score)[:3]
        for story in best:
            print(f"    {story.score:4}  {story.item.title} ({story.item.outlet})")


def window(now, past):
    """The last 24 hours, or back to the previous brief when GitHub started that one earlier."""
    day_ago = now - timedelta(hours=24)
    previous = max((datetime.fromisoformat(brief["generated"]) for brief in past), default=day_ago)
    return min(day_ago, previous) if day_ago - previous < timedelta(hours=6) else day_ago


def arrange(stories, rules):
    """Top 5s first, then the sections. Every story is used once."""
    left = list(stories)

    def take(half, wanted, limit):
        def rank(story):
            return (story.world_score if half == "world" else story.score, story.item.published)

        chosen = sorted(filter(wanted, left), key=rank, reverse=True)[:limit]
        for story in chosen:
            left.remove(story)
        return [entry(story, half) for story in chosen]

    top = {
        "india": take("india", lambda s: s.half == "india" or s.india_headline, TOP),
        "world": take("world", lambda s: s.half == "world", TOP),
    }
    return {
        half: {
            "top": top[half],
            "sections": [
                {
                    "title": section.title,
                    "stories": take(half, lambda s: s.section == section.key, rules.per_section[half]),
                }
                for section in rules.sections
                if section.half == half
            ],
        }
        for half in ("india", "world")
    }


def entry(story, half):
    item = story.item
    return {
        "title": item.title,
        "outlet": item.outlet,
        "published": item.published.astimezone(IST).isoformat(timespec="minutes"),
        "url": item.url,
        "snippet": item.snippet,
        "india_angle": story.india_angle and half == "world",
        "score": round(story.world_score if half == "world" else story.score, 1),
    }


def earlier_briefs(now, archive=ARCHIVE):
    """Briefs from the last week. Today's is left out, so a second run rebuilds it."""
    today = now.astimezone(IST).date()
    days = (today - timedelta(days=n) for n in range(1, MEMORY_DAYS + 1))
    return [json.loads(file.read_text("utf-8")) for day in days if (file := archive / f"{day}.json").exists()]


def every_story(brief):
    for half in (brief["india"], brief["world"]):
        yield from half["top"]
        for section in half["sections"]:
            yield from section["stories"]


def shown(past):
    return [(story["url"], story["title"]) for brief in past for story in every_story(brief)]


def feed_report(fetched, past, now):
    """Remember each feed's newest item, and list the feeds that have gone quiet."""
    newest, quiet = {}, []
    for feed, items in fetched.items():
        known = [item.published for item in items]
        known += [datetime.fromisoformat(b["feeds"][feed.name]) for b in past if b["feeds"].get(feed.name)]
        newest[feed.name] = max(known).astimezone(IST).isoformat(timespec="minutes") if known else None
        # A feed that has never worked is quiet from the first brief that listed it.
        tracked = [datetime.fromisoformat(b["generated"]) for b in past if feed.name in b["feeds"]]
        since = max(known) if known else min(tracked, default=now)
        if (days := (now - since).days) >= QUIET_DAYS:
            quiet.append({"name": feed.name, "days": days})
    return {"quiet": quiet, "feeds": newest}
