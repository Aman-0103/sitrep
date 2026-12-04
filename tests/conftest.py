from datetime import datetime, timedelta, timezone

import pytest

from sitrep.feeds import Item
from sitrep.rank import Rules

NOW = datetime(2026, 12, 4, 0, 30, tzinfo=timezone.utc)  # 06:00 IST

RULES = {
    "min_score": 10,
    "india_boost": 1.5,
    "per_section": {"india": 2, "world": 2},
    "exclude": ["cricket"],
    "india": ["india", "indian"],
    "sources": {"default": 1, 1.5: ["PIB"], 0: ["Rumour Mill"]},
    "signals": {4: ["missile", "killed"], 2: ["talks"]},
    "labels": {
        "hedges": ["reportedly", "could"],
        "claims": ["claim", "says it", "according to ISPR"],
        "battle": ["shot down", "killed", "captured"],
        "official": ["PIB"],
        "wires": {"PTI": ["PTI"], "ANI": ["ANI"], "IANS": ["IANS"], "Reuters": ["Reuters"], "AP": ["(AP)"], "AFP": ["AFP"]},
        "debunks": ["fake", "false"],
    },
    "sections": {
        "pakistan": {"title": "Pakistan & LoC", "half": "india", "words": {6: ["pakistan", "LoC"]}},
        "navy": {"title": "Navy & IOR", "half": "india", "words": {7: ["indian navy"]}, "india_words": {5: ["warship"]}},
        "europe": {"title": "Russia–Ukraine & Europe", "half": "world", "words": {7: ["ukraine", "NATO"], 5: ["russia", "poland"]}},
        "powers": {"title": "US & great powers", "half": "world", "words": {7: ["US"]}},
        "rest_of_world": {"title": "Rest of world", "half": "world", "words": {4: ["sudan"]}},
    },
}


@pytest.fixture
def rules():
    return Rules(RULES)


def item(title, outlet="Reuters", side="world", snippet="", hours_ago=5, url=None):
    return Item(title, url or f"https://example.com/{abs(hash((title, outlet)))}", outlet, NOW - timedelta(hours=hours_ago), snippet, side)
