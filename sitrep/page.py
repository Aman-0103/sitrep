"""Write the brief as a web page and as Markdown."""

import re
from datetime import datetime
from html import escape
from pathlib import Path
from string import Template

from sitrep.brief import NAME, TAGLINE
from sitrep.sources import WEAK

PAGE = Path("docs/index.html")
TEMPLATE = Template(Path(__file__).with_name("page.html").read_text("utf-8"))
NOTHING = "Nothing significant to report."


def clock(time):
    return f"{time.hour % 12 or 12}:{time.minute:02} {'am' if time.hour < 12 else 'pm'}"


def when(story, brief):
    """ "5:10 am", or "Thu 10:15 pm" for the day before the brief."""
    time = datetime.fromisoformat(story["published"])
    day = "" if time.date().isoformat() == brief["date"] else f"{time:%a} "
    return day + clock(time)


def long_date(brief):
    time = datetime.fromisoformat(brief["generated"])
    return f"{time:%A} {time.day} {time:%B %Y}, {clock(time)}"


def backers(story):
    """ "Sources: BBC, Reuters +2". Wire copies are already counted once."""
    if story["label"] == "Fact check":
        return story["outlet"]
    first, rest = story["reported_by"][:2], len(story["reported_by"]) - 2
    return f"Sources: {', '.join(first)}" + (f" +{rest}" if rest > 0 else "")


def warning(brief):
    """One line naming the feeds that have gone quiet, or nothing."""
    quiet = [f"{feed['name']} for {feed['days']} days" for feed in brief["quiet"]]
    return f"Feed check: nothing new from {', '.join(quiet)}." if quiet else ""


# Web page


def html(brief):
    halves = "\n".join(_half(key, title, brief) for key, title in (("india", "India"), ("world", "World")))
    note = warning(brief)
    return TEMPLATE.substitute(
        name=NAME,
        tagline=escape(TAGLINE),
        generated=brief["generated"],
        date=long_date(brief),
        warning=f'<p class="warning">{escape(note)}</p>' if note else "",
        halves=halves,
    )


def _half(key, title, brief):
    half = brief[key]
    parts = [f'<section class="{key}">', f"<h2>{title}</h2>", "<h3>Top 5</h3>"]
    parts += ["<ol>", *(_story(story, brief) for story in half["top"]), "</ol>"]
    for section in half["sections"]:
        parts.append(f"<h3>{escape(section['title'])}</h3>")
        if section["stories"]:
            parts += ["<ul>", *(_story(story, brief) for story in section["stories"]), "</ul>"]
        else:
            parts.append(f'<p class="nothing">{NOTHING}</p>')
    return "\n".join([*parts, "</section>"])


def _story(story, brief):
    angle = ' <span class="angle">India angle</span>' if story["india_angle"] else ""
    snippet = f"<p>{escape(story['snippet'])}</p>" if story["snippet"] else ""
    weak = " weak" if story["label"] in ("Disputed", *WEAK) else ""
    label = f'<span class="label{weak}">{escape(story["label"])}</span> '
    if check := story["fact_check"]:
        snippet += f'<p class="check">{escape(check["outlet"])}: <a href="{escape(check["url"])}">{escape(check["title"])}</a></p>'
    return (
        f'<li><a href="{escape(story["url"])}">{escape(story["title"])}</a>'
        f'<p class="meta">{label}{escape(backers(story))} · {when(story, brief)}{angle}</p>{snippet}</li>'
    )


# Markdown, for /archive


def markdown(brief):
    lines = [f"# {NAME}, {long_date(brief)}", f"_{TAGLINE}_"]
    if note := warning(brief):
        lines.append(f"> {_plain(note)}")
    for key, title in (("india", "India"), ("world", "World")):
        lines += [f"## {title}", "### Top 5", _bullets(brief[key]["top"], brief)]
        for section in brief[key]["sections"]:
            lines += [f"### {section['title']}", _bullets(section["stories"], brief)]
    return "\n\n".join(lines) + "\n"


def _bullets(stories, brief):
    if not stories:
        return NOTHING
    lines = []
    for story in stories:
        angle = " **India angle**" if story["india_angle"] else ""
        lines.append(f"- [{_plain(story['title'])}](<{story['url']}>) · {_plain(backers(story))} · {when(story, brief)} · **{story['label']}**{angle}")
        if check := story["fact_check"]:
            lines.append(f"  Fact check: [{_plain(check['title'])}](<{check['url']}>) ({_plain(check['outlet'])})")
        if story["snippet"]:
            lines.append(f"  {_plain(story['snippet'])}")
    return "\n".join(lines)


def _plain(text):
    """Feed text must not turn into Markdown."""
    return re.sub(r"([\\`*_\[\]<>#|~])", r"\\\1", text)
