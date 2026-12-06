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
MEMORY_DAYS = 7


def make(now, archive=ARCHIVE):
    rules, past = Rules.load(), earlier_briefs(now, archive)
    since = window(now, past)
    fetched = fetch_all(load_feeds(days=1 if now - since <= timedelta(hours=24) else 2), now)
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
    debunks = dedupe.merge([story for check in checks if (story := rules.judge_fact_check(check))], weight)
    debunks = [group[0] for group in dedupe.choose(debunks, shown_checks(past), weight)]
    history = earlier_briefs(now, archive, days=max(feed.quiet_days for feed in fetched) + 2)
    return {
        "name": NAME,
        "date": now.astimezone(IST).date().isoformat(),
        "generated": now.astimezone(IST).isoformat(timespec="seconds"),
        **arrange(stories, rules, debunks),
        **feed_report(fetched, history, now),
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
    """Everything since the previous brief: at least the last 24 hours, and at most 48 after a missed day."""
    previous = max((datetime.fromisoformat(brief["generated"]) for brief in past), default=now)
    return max(now - timedelta(hours=48), min(now - timedelta(hours=24), previous))


def built_today(now, archive=ARCHIVE):
    """Has today's brief gone out since 05:00 IST? Then the backup schedule has nothing to do."""
    today = now.astimezone(IST)
    file = archive / f"{today.date()}.json"
    if not file.exists():
        return False
    generated = datetime.fromisoformat(json.loads(file.read_text("utf-8"))["generated"])
    return generated >= today.replace(hour=5, minute=0, second=0, microsecond=0)


def arrange(stories, rules, debunks=()):
    """Top 5s first, then the sections. Every story is used once, and disputed ones only as fact checks.

    `debunks` are fact-checks that fill what is left of the Fact checks section."""
    left = list(stories)

    def take(half, wanted, limit, top=False):
        def rank(story):
            score = story.world_score if half == "world" else story.score
            return (score * sources.PENALTY if top and story.label in sources.WEAK else score, story.item.published)

        chosen = sorted(filter(wanted, left), key=rank, reverse=True)[:limit]
        for story in chosen:
            left.remove(story)
        return [entry(story, half) for story in chosen]

    disputed = take("india", lambda s: s.label == "Disputed", len(left))[:FACT_CHECKS]
    linked = {story["fact_check"]["url"] for story in disputed}
    spare = [entry(s, "india") for s in sorted(debunks, key=lambda s: -s.score) if s.item.url not in linked]
    top = {
        "india": take("india", lambda s: s.half == "india" or s.india_headline, TOP, top=True),
        "world": take("world", lambda s: s.half == "world", TOP, top=True),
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
    halves["india"]["sections"].append({"title": "Fact checks", "stories": (disputed + spare)[:FACT_CHECKS]})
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


def earlier_briefs(now, archive=ARCHIVE, days=MEMORY_DAYS):
    """Briefs from the last week, or `days`. Today's is left out, so a second run rebuilds it."""
    today = now.astimezone(IST).date()
    dates = (today - timedelta(days=n) for n in range(1, days + 1))
    return [json.loads(file.read_text("utf-8")) for day in dates if (file := archive / f"{day}.json").exists()]


def every_story(brief):
    for half in (brief["india"], brief["world"]):
        yield from half["top"]
        for section in half["sections"]:
            yield from section["stories"]


def shown(past):
    """Stories readers have seen. A fact-check is not a report, so it never blocks the story it is about."""
    return [(s["url"], s["title"]) for brief in past for s in every_story(brief) if s.get("label") != "Fact check"]


def shown_checks(past):
    stories = [s for brief in past for s in every_story(brief)]
    checks = [s for s in stories if s.get("label") == "Fact check"] + [s["fact_check"] for s in stories if s.get("fact_check")]
    return [(check["url"], check["title"]) for check in checks]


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
        if (days := (now - since).days) >= feed.quiet_days:
            quiet.append({"name": feed.name, "days": days})
    return {"quiet": quiet, "feeds": newest}
