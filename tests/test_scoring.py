from conftest import item

from sitrep.feeds import load_feeds
from sitrep.rank import Rules


def test_headline_words_count_double(rules):
    in_headline = rules.judge(item("Russia fires missile at port"))
    in_snippet = rules.judge(item("Russia hits port", snippet="One missile was used."))
    assert in_headline.score == 5 * 2 + 4 * 2
    assert in_snippet.score == 5 * 2 + 4


def test_naming_many_countries_does_not_inflate_the_score(rules):
    assert rules.judge(item("Russia, Poland and NATO hold talks over Ukraine")).score == 7 * 2 + 2 * 2


def test_outlet_weight_multiplies_the_score(rules):
    assert rules.judge(item("Ukraine talks", outlet="PIB")).score == 1.5 * rules.judge(item("Ukraine talks")).score


def test_left_out_stories(rules):
    assert rules.judge(item("Pakistan beat India in cricket thriller, missile yorkers")) is None
    assert rules.judge(item("Missile killed dozens in Ukraine", outlet="Rumour Mill")) is None
    assert rules.judge(item("Ukrainian folk festival opens")) is None  # below the bar


def test_capitals_match_exactly_and_lower_case_matches_any_case(rules):
    assert rules.judge(item("US missile talks")).section == "powers"
    assert rules.judge(item("Give us missile talks, killed in error")).section == "rest_of_world"
    assert rules.judge(item("RUSSIA FIRES MISSILES")).score == 5 * 2 + 4 * 2


def test_world_stories_that_mention_india_are_boosted_and_tagged(rules):
    plain = rules.judge(item("Russia and Ukraine hold missile talks"))
    angle = rules.judge(item("Russia and Ukraine hold missile talks", snippet="An Indian envoy attended."))
    assert (plain.half, plain.india_angle) == ("world", False)
    assert (angle.half, angle.india_angle) == ("world", True)
    assert angle.world_score == 1.5 * plain.world_score


def test_the_indian_ocean_is_not_a_mention_of_india(rules):
    assert not rules.judge(item("US missile destroyer crosses the Indian Ocean")).india_angle


def test_indian_topics_go_to_the_india_half_whoever_reports_them(rules):
    assert rules.judge(item("Pakistan tests missile")).section == "pakistan"
    assert rules.judge(item("India sends warship after missile scare")).section == "navy"
    assert rules.judge(item("Russia sends warship after missile scare")).section == "europe"


def test_mainstream_indian_outlets_outrank_unknown_ones():
    rules = Rules.load()

    def score(outlet):
        return rules.score(item("Army chief reviews preparedness along LAC in eastern Ladakh", outlet, "india")).score

    # As Google News spells them.
    for outlet in ("WION", "News18", "Zee News English", "The Statesman", "Deccan Chronicle", "The Financial Express"):
        assert score(outlet) > score("Some Unknown Blog")


def test_the_real_settings_load():
    rules = Rules.load()
    assert {"india", "world"} == {section.half for section in rules.sections}
    assert len(load_feeds()) >= 30
