"""Merge reports of the same story and drop anything shown on an earlier day."""

import math
from collections import Counter

from sitrep.text import markers, tokens

SAME_STORY = 0.28  # two outlets reporting one event on the same day
REPEAT = 0.45  # a story from an earlier day; follow-ups share fewer words than this


def rarity(titles):
    """Weigh words by how unusual they are today: "BEML" says more than "Indian"."""
    titles = set(titles)
    seen = Counter(word for title in titles for word in tokens(title))
    return lambda word: math.log((len(titles) + 1) / (seen[word] + 0.5))


def likeness(a, b, weight):
    """0 for unrelated headlines, 1 for identical ones."""
    for ours, theirs in zip(markers(a), markers(b)):
        if ours and theirs and not ours & theirs:
            return 0  # 3 December is not 2 December, and ₹767 crore is not ₹770 crore
    words_a, words_b = tokens(a), tokens(b)
    total = sum(weight(word) for word in words_a | words_b)
    return sum(weight(word) for word in words_a & words_b) / total if total else 0


def merge(stories, weight):
    """Group reports of the same event, best-scoring report first."""

    def related(story, group):
        return any(likeness(story.item.title, other.item.title, weight) >= SAME_STORY for other in group)

    groups = []
    for story in sorted(stories, key=lambda s: (-s.score, "news.google.com" in s.item.url)):
        matches = [group for group in groups if related(story, group)]
        if matches:
            matches[0].append(story)
            for group in matches[1:]:  # this story links two groups
                matches[0].extend(group)
                groups.remove(group)
        else:
            groups.append([story])
    return groups


def attach(groups, weak, weight):
    """Add reports too weak to be shown on their own, so that every source is counted."""
    for group in groups:
        group += [
            report
            for report in weak
            if any(likeness(report.item.title, story.item.title, weight) >= SAME_STORY for story in group)
        ]


def _numbers(title):
    return {word for word in tokens(title) if word.isdigit() and not 1900 <= int(word) < 2100}


def repeats(item, shown, weight):
    """Was this already in an earlier brief? `shown` is [(url, title)]."""
    for url, title in shown:
        if item.url == url:
            return True
        ours, theirs = _numbers(item.title), _numbers(title)
        if ours and theirs and not ours & theirs:
            continue  # "kills 5" after "kills 3" is a new attack
        if likeness(item.title, title, weight) >= REPEAT:
            return True
    return False


def choose(groups, shown, weight):
    """Leave out stories already shown."""
    return [group for group in groups if not repeats(group[0].item, shown, weight)]
