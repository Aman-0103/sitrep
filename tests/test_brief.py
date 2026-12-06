import json
from datetime import datetime, timedelta, timezone

from conftest import NOW, item

from sitrep import brief, page
from sitrep.feeds import Feed, load_feeds


def saved(folder, day, **extra):
    empty = {"top": [], "sections": []}
    data = {"date": f"2026-12-{day:02}", "generated": f"2026-12-{day:02}T06:00:00+05:30", "india": empty, "world": empty, "feeds": {}, **extra}
    (folder / f"{data['date']}.json").write_text(json.dumps(data))


def test_every_story_appears_once_and_limits_hold(rules):
    titles = [f"Pakistan missile test number {n}" for n in "abcdefghij"] + [f"Ukraine missile talks {n}" for n in "abcdefghij"]
    result = brief.arrange([rules.judge(item(title)) for title in titles], rules)
    shown = [story["title"] for story in brief.every_story(result)]
    assert len(shown) == len(set(shown)) == 5 + 2 + 5 + 2
    assert len(result["india"]["top"]) == len(result["world"]["top"]) == 5


def test_a_second_run_rebuilds_todays_brief(tmp_path):
    saved(tmp_path, 3)
    saved(tmp_path, 4)
    assert [past["date"] for past in brief.earlier_briefs(NOW, tmp_path)] == ["2026-12-03"]


def test_a_late_start_leaves_no_gap():
    yesterday = {"generated": (NOW - timedelta(hours=24, minutes=25)).isoformat()}
    assert brief.window(NOW, [yesterday]) == NOW - timedelta(hours=24, minutes=25)
    assert brief.window(NOW, []) == NOW - timedelta(hours=24)


def test_after_a_missed_day_the_brief_covers_up_to_48_hours():
    def since(hours_ago):
        return brief.window(NOW, [{"generated": (NOW - timedelta(hours=hours_ago)).isoformat()}])

    assert since(20) == NOW - timedelta(hours=24)  # never less than a day
    assert since(31) == NOW - timedelta(hours=31)  # one day missed: back to the last brief
    assert since(72) == NOW - timedelta(hours=48)  # several missed: two days at most
    searches = [feed.url for feed in load_feeds(days=2) if "news.google.com" in feed.url]
    assert all("when%3A2d" in url or "when%3A3d" in url for url in searches)  # fact-checks always look back 3


def test_the_backup_schedule_skips_once_todays_brief_is_out(tmp_path):
    morning = datetime(2026, 12, 4, 7, 30, tzinfo=timezone.utc)  # 13:00 IST
    assert not brief.built_today(morning, tmp_path)
    saved(tmp_path, 4, generated="2026-12-04T04:40:00+05:30")  # a run before 05:00 IST does not count
    assert not brief.built_today(morning, tmp_path)
    saved(tmp_path, 4, generated="2026-12-04T05:55:10+05:30")
    assert brief.built_today(morning, tmp_path)
    assert not brief.built_today(morning + timedelta(days=1), tmp_path)  # a new day


def test_feeds_quiet_for_three_days_are_reported():
    def feed(name):
        return Feed(name, "india", "https://example.com/rss", name)

    past = [{"generated": "2026-12-01T06:00:00+05:30", "feeds": {"Broken": "2026-11-30T09:00+05:30", "Never worked": None}}]
    fetched = {
        feed("Busy"): [item("Story", hours_ago=2)],
        feed("Stale"): [item("Story", hours_ago=80)],
        feed("Broken"): [],
        feed("Never worked"): [],
        feed("Added today"): [],
    }
    quiet = {entry["name"]: entry["days"] for entry in brief.feed_report(fetched, past, NOW)["quiet"]}
    assert quiet == {"Stale": 3, "Broken": 3, "Never worked": 3}


def test_a_feed_can_have_its_own_quiet_days():
    slow, normal = (Feed(name, "fact_check", "https://example.com/rss", name, days) for name, days in (("Slow", 14), ("Normal", 3)))
    old = [item("Story", hours_ago=24 * 5)]
    quiet = brief.feed_report({slow: old, normal: old}, [], NOW)["quiet"]
    assert [entry["name"] for entry in quiet] == ["Normal"]
    quiet = brief.feed_report({slow: [item("Story", hours_ago=24 * 15)]}, [], NOW)["quiet"]
    assert quiet == [{"name": "Slow", "days": 15}]
    assert {feed.quiet_days for feed in load_feeds() if feed.side == "fact_check"} == {14}
    assert {feed.quiet_days for feed in load_feeds() if feed.side != "fact_check"} == {3}


def test_feed_text_cannot_add_markup_to_the_page(rules):
    nasty = item('Pakistan missile <script>alert(1)</script>', snippet="<b>bold</b>", url='https://example.com/"onclick="x')
    result = {"name": "Sitrep", "date": "2026-12-04", "generated": "2026-12-04T06:00:00+05:30", "quiet": []}
    written = page.html({**result, **brief.arrange([rules.judge(nasty)], rules)})
    assert "<script>alert" not in written and "<b>bold" not in written and '"onclick="' not in written
