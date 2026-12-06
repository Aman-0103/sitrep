"""python -m sitrep build   fetch the feeds and write today's brief and page
python -m sitrep send    send the India top 5 to Telegram
python -m sitrep due     say whether a scheduled run still needs to build, for GitHub Actions"""

import json
import sys
from datetime import datetime, timezone

from sitrep import brief, page, telegram


def build():
    today = brief.make(datetime.now(timezone.utc))
    brief.ARCHIVE.mkdir(exist_ok=True)
    stem = brief.ARCHIVE / today["date"]
    stem.with_suffix(".json").write_text(json.dumps(today, ensure_ascii=False, indent=2) + "\n", "utf-8")
    stem.with_suffix(".md").write_text(page.markdown(today), "utf-8")
    page.PAGE.write_text(page.html(today), "utf-8")
    for name, newest in today["feeds"].items():
        print(f"{newest or 'nothing yet':25} {name}")
    print(f"{sum(1 for _ in brief.every_story(today))} stories in the brief for {today['date']}")
    if note := page.warning(today):
        print(note)


def due():
    if brief.built_today(datetime.now(timezone.utc)):
        print("Today's brief is already out, so this scheduled run stops here.", file=sys.stderr)
        print("build=false")
    else:
        print("build=true")


def send():
    latest = max(brief.ARCHIVE.glob("*.json"))
    telegram.send(json.loads(latest.read_text("utf-8")))


if __name__ == "__main__":
    commands = {"build": build, "send": send, "due": due}
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        sys.exit(__doc__)
    commands[sys.argv[1]]()
