"""Score stories and file them, using keywords.yml."""

import re
from dataclasses import dataclass, replace

import yaml

from sitrep.feeds import Item
from sitrep.text import tokens


@dataclass(frozen=True)
class Story:
    item: Item
    score: float
    half: str  # "india" or "world"
    section: str | None  # None: no section fits, so it can only make the India top 5
    india_headline: bool = False
    india_angle: bool = False
    boost: float = 1  # world stories that mention India rise within the World half
    label: str = "Reported"  # how well it is sourced, see sources.py
    reported_by: tuple = ()
    fact_check: Item | None = None

    @property
    def world_score(self):
        return self.score * self.boost


@dataclass(frozen=True)
class Section:
    key: str
    title: str
    half: str
    words: list
    india_words: list


def _pattern(words):
    """One pattern for many words. Plurals match too; capitals match exactly."""
    parts = []
    for word in words:
        text = re.escape(str(word)).replace(r"\ ", r"[\s–—-]+").replace(r"\-", r"[\s–—-]")
        parts.append(f"(?:{text}s?)" if any(c.isupper() for c in str(word)) else f"(?i:{text}s?)")
    return re.compile(rf"(?<!\w)(?:{'|'.join(parts)})(?!\w)") if parts else re.compile(r"(?!)")


def _weighted(groups):
    """{points: [words]} as one (pattern, points) pair per word, so each word counts once."""
    return [(_pattern([word]), points) for points, words in (groups or {}).items() for word in words]


def _points(weighted, item):
    """Points for each word found; headline matches count double."""
    found = []
    for pattern, points in weighted:
        if pattern.search(item.title):
            found.append(2 * points)
        elif pattern.search(item.snippet):
            found.append(points)
    return found


class Rules:
    def __init__(self, rules):
        self.min_score = rules["min_score"]
        self.india_boost = rules["india_boost"]
        self.per_section = rules["per_section"]
        self.exclude = _pattern(rules["exclude"])
        self.india = _pattern(rules["india"])
        self.signals = _weighted(rules["signals"])
        self.sections = [
            Section(key, s["title"], s["half"], _weighted(s["words"]), _weighted(s.get("india_words")))
            for key, s in rules["sections"].items()
        ]
        self.trust = {
            _outlet(name): weight
            for weight, names in rules["sources"].items()
            if weight != "default"
            for name in names
        }
        self.default_trust = rules["sources"]["default"]
        labels = rules["labels"]
        self.hedges, self.claims, self.battle, self.debunks = (
            _pattern(labels[name]) for name in ("hedges", "claims", "battle", "debunks")
        )
        self.debunk_words = frozenset().union(*map(tokens, labels["debunks"]))
        self.official = {_outlet(name) for name in labels["official"]}
        self.wires = {name: _pattern(words) for name, words in labels["wires"].items()}

    @classmethod
    def load(cls, path="keywords.yml"):
        with open(path, encoding="utf-8") as file:
            return cls(yaml.safe_load(file))

    def trust_in(self, outlet):
        return self.trust.get(_outlet(outlet), self.default_trust)

    def is_official(self, outlet):
        return _outlet(outlet) in self.official

    def wire(self, item):
        """The news agency a report comes from, if it is one or credits one."""
        if (first := item.outlet.split()[0]) in self.wires:
            return first
        text = f"{item.title} {item.snippet}"
        return next((name for name, pattern in self.wires.items() if pattern.search(text)), None)

    def source(self, item):
        return self.wire(item) or _outlet(item.outlet)

    def mentions_india(self, text):
        return bool(self.india.search(re.sub(r"(?i)\bindian ocean\b|\bwest indian", " ", text)))

    def judge(self, item):
        """Return a Story, or None if the item should be left out."""
        story = self.score(item)
        return story if story and story.score >= self.min_score else None

    def score(self, item):
        """Score and file an item, however weak. None if its outlet or headline is excluded."""
        trust = self.trust_in(item.outlet)
        if not trust or self.exclude.search(item.title):
            return None
        return self._file(item, trust)

    def judge_fact_check(self, item):
        """A fact-check about defence or geopolitics, or None. Outlet trust plays no part."""
        if not self.debunks.search(item.title):
            return None
        item = replace(item, title=re.sub(r"(?i)^fact[\s-]*check:\s*", "", item.title))
        story = None if self.exclude.search(item.title) else self._file(item, trust=1)
        return replace(story, label="Fact check") if story and story.score >= self.min_score else None

    def _file(self, item, trust):
        in_headline = self.mentions_india(item.title)
        mentions_india = in_headline or self.mentions_india(item.snippet)
        best = {"india": ([], None), "world": ([], None)}
        for section in self.sections:
            found = _points(section.words, item)
            if mentions_india or item.side == "india":
                found += _points(section.india_words, item)
            if sum(found) > sum(best[section.half][0]):
                best[section.half] = (found, section.key)

        (india, india_section), (world, world_section) = best["india"], best["world"]
        if india and sum(india) >= sum(world):
            half, section, topic = "india", india_section, max(india)
        elif world:
            half, section, topic = "world", world_section, max(world)
        elif in_headline or item.side == "india":
            half, section, topic = "india", None, 0
        else:
            half, section, topic = "world", "rest_of_world", 0

        # One strong topic word is enough: naming five countries is not five times the news.
        score = trust * (topic + sum(_points(self.signals, item)))
        angle = half == "world" and mentions_india
        return Story(item, round(score, 1), half, section, in_headline, angle, self.india_boost if angle else 1)


def _outlet(name):
    return re.sub(r"^(?:www\.|the )", "", str(name).lower())
