from conftest import item

from sitrep import brief, dedupe, sources
from sitrep.feeds import load_feeds
from sitrep.rank import Rules, Story


def described(rules, *reports, checks=()):
    """The label and outlets for one story. Each report is (outlet, headline) or (outlet, headline, snippet)."""
    group = [Story(item(title, outlet, snippet=snippet[0] if snippet else ""), 20, "world", "europe") for outlet, title, *snippet in reports]
    titles = [story.item.title for story in group] + [check.title for check in checks]
    return sources.describe(group, checks, rules, dedupe.rarity(titles))


def test_disputed_when_a_fact_checker_covered_the_same_claim(rules):
    check = item("Fake: Pakistan jets bombed Jodhpur airbase", "BOOM")
    story = described(rules, ("Reuters", "Pakistan jets bombed Jodhpur airbase"), checks=[check])
    assert (story.label, story.fact_check) == ("Disputed", check)
    ordinary = item("Pakistan jets bombed Jodhpur airbase", "Alt News")  # fact-checkers publish normal articles too
    assert described(rules, ("Reuters", "Pakistan jets bombed Jodhpur airbase"), checks=[ordinary]).label != "Disputed"


def test_claim_unless_a_trusted_outlet_reports_it_as_fact(rules):
    claim = ("Reuters", "Russia claims it captured Pokrovsk")
    assert described(rules, claim).label == "Claim"
    assert described(rules, claim, ("BBC", "Russia says it captured Pokrovsk")).label == "Claim"
    assert described(rules, claim, ("BBC", "Pokrovsk captured as Ukraine retreats")).label != "Claim"
    assert described(rules, ("Reuters", "Landslide claims three lives as 20 killed")).label != "Claim"


def test_unverified_when_hedged_or_resting_on_one_weak_outlet(rules):
    rules.trust.update({"some blog": 0.6, "other blog": 0.6})
    assert described(rules, ("Reuters", "Russia could move troops")).label == "Unverified"
    assert described(rules, ("Some Blog", "Russia moves troops")).label == "Unverified"
    assert described(rules, ("Some Blog", "Russia moves troops"), ("Other Blog", "Russian troops move")).label == "Reported"


def test_official_when_government_reported_it_too(rules):
    assert described(rules, ("Reuters", "India tests missile"), ("PIB", "DRDO tests missile")).label == "Official"


def test_confirmed_needs_three_independent_trusted_outlets(rules):
    reports = [("BBC", "Missile hits Kyiv"), ("The Hindu", "Kyiv struck by missile"), ("NDTV", "Missile strike on Kyiv")]
    assert described(rules, *reports).label == "Confirmed"
    assert described(rules, *reports[:2]).label == "Reported"


def test_copies_of_one_wire_story_are_one_source(rules):
    story = described(
        rules,
        ("The Hindu", "Missile hits Kyiv", "New Delhi (PTI) A missile hit Kyiv."),
        ("NDTV", "Kyiv struck by missile", "The strike, PTI reported, came at dawn."),
        ("Mint", "Missile hits Kyiv"),  # the same headline, uncredited
        ("BBC", "Missile strike on Kyiv"),
    )
    assert story.reported_by == ("The Hindu", "BBC")
    assert story.label == "Reported"


def test_weak_sourcing_counts_against_a_story_only_in_the_top_5(rules):
    def story(name, score, label="Reported"):
        return Story(item(name), score, "india", "pakistan", label=label)

    stories = [story(f"Solid {n}", 20) for n in range(5)] + [story("Speculation", 24, "Unverified"), story("Minor", 19)]
    india = brief.arrange(stories, rules)["india"]
    assert "Speculation" not in [s["title"] for s in india["top"]]  # 24 counts as 19.2 here
    assert [(s["title"], s["score"]) for s in india["sections"][0]["stories"]] == [("Speculation", 24), ("Minor", 19)]


def test_disputed_stories_go_to_fact_checks_only(rules):
    check = item("Fake", "BOOM")
    disputed = [Story(item(f"Disputed {n}"), 90 + n, "india", "pakistan", label="Disputed", fact_check=check) for n in range(6)]
    normal = [Story(item(f"Normal {n}"), 20, "india", "pakistan") for n in range(3)]
    result = brief.arrange(disputed + normal, rules)
    checks = result["india"]["sections"][-1]
    assert checks["title"] == "Fact checks"
    assert [s["title"] for s in checks["stories"]] == ["Disputed 5", "Disputed 4", "Disputed 3", "Disputed 2"]
    assert checks["stories"][0]["fact_check"]["url"] == check.url
    elsewhere = [s["title"] for s in brief.every_story(result) if s not in checks["stories"]]
    assert sorted(elsewhere) == ["Normal 0", "Normal 1", "Normal 2"]


def test_fact_checkers_stay_out_of_the_normal_sections():
    rules = Rules.load()
    for outlet in ("BOOM", "BOOM Fact Check", "Alt News", "FACTLY", "AFP Fact Check"):
        assert rules.judge(item("Pakistan missile attack kills 20 soldiers in Ladakh", outlet, "india")) is None
    assert rules.judge(item("Fact Check: Video does not show missile attack on Indian soldiers", "Reuters")) is None
    assert sum(feed.side == "fact_check" for feed in load_feeds()) == 6


def test_only_defence_fact_checks_qualify(rules):
    def judged(title):
        return rules.judge_fact_check(item(title, "BOOM", "fact_check"))

    assert judged("Fake video of Pakistan missile attack").label == "Fact check"
    assert judged("Fact Check: False claim of Pakistan missile strike").item.title.startswith("False claim")
    assert judged("Video of Pakistan missile attack") is None  # nothing debunked
    assert judged("Fake letter offers government jobs") is None  # not about defence
    assert judged("Fake clip of Pakistan cricket captain and missile") is None  # excluded topic


def test_fact_checks_fill_spare_slots_after_disputed_stories(rules):
    linked = item("Fake: linked already", "BOOM", "fact_check")
    disputed = [Story(item("Disputed"), 50, "india", "pakistan", label="Disputed", fact_check=linked)]
    checks = [Story(item(f"Debunk {n}", "BOOM"), 20 + n, "india", "pakistan", label="Fact check") for n in range(5)]
    checks.append(Story(linked, 99, "india", "pakistan", label="Fact check"))
    india = brief.arrange(disputed, rules, checks)["india"]
    assert [s["title"] for s in india["sections"][-1]["stories"]] == ["Disputed", "Debunk 4", "Debunk 3", "Debunk 2"]
    assert india["top"] == []
