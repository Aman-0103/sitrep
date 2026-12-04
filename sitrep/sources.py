"""Label each story by how well it is sourced. A label says nothing about whether it is true."""

import re
from dataclasses import replace

from sitrep.text import tokens

WEAK = ("Claim", "Unverified")
PENALTY = 0.8  # weakly sourced stories lose 20% of their score
SAME_CLAIM = 0.55  # strict: a fake picture of a real event must not mark the event as disputed
FILLER = tokens("video image photo clip footage viral claim shared old social media users posts")
_DEATH_TOLL = re.compile(r"(?i)\bclaims? (?:[\w-]+ ){0,3}li(?:fe|ves)\b")  # "blast claims three lives"


def describe(group, checks, rules, weight):
    """The group's best report, with its label and everyone who reported the story."""
    lead, found = group[0], sources(group, rules)
    check = fact_check(group, checks, rules, weight)
    label = "Disputed" if check else _label(lead, found, rules)
    # Outlets after the first are listed by trust.
    first, *others = found.values()
    others.sort(key=lambda reports: -_trust(reports, rules))
    return replace(
        lead,
        score=round(lead.score * (PENALTY if label in WEAK else 1), 1),
        label=label,
        reported_by=tuple(reports[0].item.outlet for reports in (first, *others)),
        fact_check=check,
    )


def sources(group, rules):
    """{source: its reports}. Copies of one wire story, credited or not, are one source."""
    origin = {}
    for story in sorted(group, key=lambda s: not rules.wire(s.item)):  # credited copies first
        origin.setdefault(_wording(story.item.title), rules.source(story.item))
    found = {}
    for story in group:
        found.setdefault(rules.wire(story.item) or origin[_wording(story.item.title)], []).append(story)
    return found


def _wording(title):
    return re.sub(r"\W+", " ", title.lower()).strip()


def _trust(reports, rules):
    return max(rules.trust_in(story.item.outlet) for story in reports)


def _label(lead, found, rules):
    others = [reports for reports in found.values() if lead not in reports]
    trusted = sum(_trust(reports, rules) >= 1 for reports in found.values())
    if is_claim(lead.item.title, rules) and not any(_confirms(reports, rules) for reports in others):
        return "Claim"
    if rules.hedges.search(lead.item.title) or (not others and not trusted):
        return "Unverified"
    if any(rules.is_official(story.item.outlet) for reports in found.values() for story in reports):
        return "Official"
    return "Confirmed" if trusted >= 3 else "Reported"


def is_claim(title, rules):
    """Does the headline pin a battlefield or casualty claim on one side?"""
    title = _DEATH_TOLL.sub(" ", title)
    return bool(rules.claims.search(title) and rules.battle.search(title))


def _confirms(reports, rules):
    """Does a trusted outlet state it as fact, rather than repeat the claim?"""
    return any(
        rules.trust_in(story.item.outlet) >= 1
        and not is_claim(story.item.title, rules)
        and not rules.hedges.search(story.item.title)
        for story in reports
    )


def fact_check(group, checks, rules, weight):
    """The fact-check that covers the same claim, if there is one."""
    for check in checks:
        if not rules.debunks.search(check.title):
            continue  # fact-checkers publish ordinary articles too
        about = tokens(check.title) - FILLER - rules.debunk_words
        for story in group:
            words = tokens(story.item.title) - FILLER - rules.debunk_words
            total = sum(weight(word) for word in words | about)
            if total and sum(weight(word) for word in words & about) / total >= SAME_CLAIM:
                return check
    return None
