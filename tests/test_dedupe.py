from conftest import item

from sitrep import dedupe
from sitrep.rank import Story
from sitrep.text import tokens

# Ordinary headlines, so the tests know which words are common and which are rare.
BACKGROUND = [
    "Indian Army holds exercise in Rajasthan", "Indian Navy ships visit Vietnam", "Indian Army chief visits border",
    "Indian Navy rescues fishermen", "Defence ministry reviews border roads", "Defence minister meets army chief",
    "Russia launches drone attack on Ukraine", "Ukraine says Russia attacked power grid", "Russia and Ukraine swap prisoners",
    "Israel strikes Gaza", "Iran warns Israel", "US sends troops to Gulf", "US and China hold talks", "Navy chief visits Japan",
    "Army signs deal for drones", "Ministry signs contract for trucks", "Drone attack kills three in Sudan",
    "Missile attack on port", "Pakistan army chief visits China", "Army gets new radars", "Kyiv mayor speaks to reporters",
]


def weight(*titles):
    return dedupe.rarity([*BACKGROUND, *titles])


def story(title, score=20, outlet="Reuters", url=None):
    return Story(item(title, outlet=outlet, url=url), score, "india", None)


def groups(*stories):
    return dedupe.merge(stories, weight(*(s.item.title for s in stories)))


def test_reports_of_one_event_merge_and_the_best_one_leads():
    merged = groups(
        story("Defence ministry signs Rs 540 crore deal for mountain howitzers", score=20),
        story("MoD inks ₹540-cr contract for mountain howitzers", score=30, outlet="PIB"),
        story("Indian Navy rescues crew of burning tanker"),
    )
    assert len(merged) == 2
    assert merged[0][0].item.outlet == "PIB"


def test_a_third_report_can_link_two_that_look_different():
    first = story("Houthi missile hits tanker near Aden")
    second = story("Oil ship ablaze off Yemen, crew rescued")
    link = story("Tanker ablaze near Aden after Houthi missile, crew rescued off Yemen")
    assert len(groups(first, second)) == 2
    assert len(groups(first, second, link)) == 1


def test_british_and_american_spellings_of_defence_match():
    assert tokens("Air defense") == tokens("Air defence") == tokens("Air defenses") == tokens("Air defences")


def test_different_sums_of_money_are_different_stories():
    a = story("MoD signs Rs 540 crore contract for army radars")
    b = story("MoD signs Rs 610 crore contract for army radars")
    assert len(groups(a, b)) == 2


def test_daily_series_are_not_merged():
    a = story("Ukraine war: list of key events, day 1,378")
    b = story("Ukraine war: list of key events, day 1,379")
    assert len(groups(a, b)) == 2


def test_a_direct_link_beats_the_same_report_through_google_news():
    google = story("Army chief visits Siachen", url="https://news.google.com/rss/articles/abc")
    direct = story("Army chief visits Siachen", url="https://example.com/siachen")
    assert groups(google, direct)[0][0] is direct


def left(today, shown):
    """Which of today's stories survive, given what earlier briefs showed."""
    titles = [today.item.title, *(title for _, title in shown)]
    return dedupe.choose([[today]], shown, weight(*titles))


def test_nothing_is_shown_twice():
    shown = [("https://example.com/a", "Indian Navy deploys 20 warships in the Arabian Sea")]
    assert not left(story("Completely new headline", url="https://example.com/a"), shown)
    assert not left(story("Indian Navy deploys 20 warships in Arabian Sea to guard trade"), shown)


def test_tonights_attack_is_not_last_nights():
    shown = [("https://example.com/a", "Russian drone attack on Kyiv kills 3")]
    assert left(story("Russian drone attack on Kyiv kills 11"), shown)


def test_follow_ups_are_kept():
    shown = [("https://example.com/a", "Israeli troops demolish six settler outposts in West Bank")]
    assert left(story("Settlers return to West Bank outposts after army raid"), shown)
