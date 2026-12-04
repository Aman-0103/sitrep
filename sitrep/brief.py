"""Put the day's brief together and save it to /archive."""

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from sitrep import dedupe, sources
from sitrep.feeds import FACT_CHECK_DAYS, fetch_all, load_feeds
from sitrep.rank import Rules

NAME = "Sitrep"
TAGLINE = "India's defence and geopolitics, every morning at six"
IST = ZoneInfo("Asia/Kolkata")
ARCHIVE = Path("archive")
TOP = 5
FACT_CHECKS = 4
QUIET_DAYS = 3
MEMORY_DAYS = 7


def make(now, archive=ARCHIVE):
    rules, past = Rules.load(), earlier_briefs(now, archive)
    fetched = fetch_all(load_feeds(), now)
    since = window(now, past)
    items = [
        item for feed, found in fetched.items() for item in found if feed.side != "fact_check" and item.published >= since
    ]
    checks = [
        item
        for feed, found in fetched.items()
        for item in found
        if feed.side == "fact_check" and item.published >= now - timedelta(days=FACT_CHECK_DAYS)
    ]
    if not items:
        sys.exit("No feed returned anything, so the last brief stays up.")
    weight = dedupe.rarity(item.title for item in items)
    groups = dedupe.merge([story for item in items if (story := rules.judge(item))], weight)
    weak = [story for item in items if (story := rules.score(item)) and story.score < rules.min_score]
    dedupe.attach(groups, weak, weight)
    log_near_misses(weak, groups, shown(past), weight, rules)
    stories = [sources.describe(group, checks, rules, weight) for group in dedupe.choose(groups, shown(past), weight)]
    return {
        "name": NAME,
        "date": now.astimezone(IST).date().isoformat(),
        "generated": now.astimezone(IST).isoformat(timespec="seconds"),
        **arrange(stories, rules),
        **feed_report(fetched, past, now),
    }


def log_near_misses(weak, groups, seen, weight, rules):
    """Print the best stories that scored too low, to help tune keywords.yml."""
    seen = seen + [(story.item.url, story.item.title) for group in groups for story in group]
    missed = [group[0] for group in dedupe.choose(dedupe.merge(weak, weight), seen, weight)]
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
    """Top 5s first, then the sections. Every story is used once, and disputed ones only as fact checks."""
    left = list(stories)

    def take(half, wanted, limit):
        def rank(story):
            return (story.world_score if half == "world" else story.score, story.item.published)

        chosen = sorted(filter(wanted, left), key=rank, reverse=True)[:limit]
        for story in chosen:
            left.remove(story)
        return [entry(story, half) for story in chosen]

    disputed = take("india", lambda s: s.label == "Disputed", len(left))[:FACT_CHECKS]
    top = {
        "india": take("india", lambda s: s.half == "india" or s.india_headline, TOP),
        "world": take("world", lambda s: s.half == "world", TOP),
    }
    halves = {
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
    halves["india"]["sections"].append({"title": "Fact checks", "stories": disputed})
    return halves


def entry(story, half):
    item, check = story.item, story.fact_check
    return {
        "title": item.title,
        "outlet": item.outlet,
        "label": story.label,
        "reported_by": list(story.reported_by) or [item.outlet],
        "published": item.published.astimezone(IST).isoformat(timespec="minutes"),
        "url": item.url,
        "snippet": item.snippet,
        "india_angle": story.india_angle and half == "world",
        "score": round(story.world_score if half == "world" else story.score, 1),
        "fact_check": {"title": check.title, "outlet": check.outlet, "url": check.url} if check else None,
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
