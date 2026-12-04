"""Send the India top 5 and the page link to Telegram."""

import os
import sys
import time
from datetime import datetime
from html import escape

import requests

from sitrep.brief import NAME

WAIT_FOR_PAGE = 300  # seconds


def send(brief):
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat:
        print("Telegram: skipped, TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID is not set")
        return
    page = page_url()
    wait_until_live(page, brief)
    try:
        reply = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={
                "chat_id": chat,
                "text": message(brief, page),
                "parse_mode": "HTML",
                "link_preview_options": {"is_disabled": True},
            },
            timeout=20,
        )
    except requests.RequestException as error:
        sys.exit(f"Telegram: {type(error).__name__}")  # the full error would include the token
    if not reply.ok:
        sys.exit(f"Telegram: {reply.json().get('description', reply.status_code)}")
    print("Telegram: sent")


def message(brief, page):
    day = datetime.fromisoformat(brief["generated"])
    lines = [f"<b>{NAME}</b> · {day:%a} {day.day} {day:%b}", ""]
    for number, story in enumerate(brief["india"]["top"], 1):
        lines.append(f'{number}. <a href="{escape(story["url"])}">{escape(story["title"])}</a> ({escape(story["outlet"])} · {story["label"]})')
    return "\n".join([*lines, "", f'<a href="{escape(page)}">Read the full brief</a>'])


def page_url():
    owner, _, repo = os.environ["GITHUB_REPOSITORY"].partition("/")
    return f"https://{owner.lower()}.github.io/{repo}/"


def wait_until_live(page, brief):
    """GitHub takes a minute to publish. Don't send people to yesterday's page."""
    deadline = time.monotonic() + WAIT_FOR_PAGE
    while time.monotonic() < deadline:
        try:
            if brief["generated"] in requests.get(page, params={"at": brief["generated"]}, timeout=20).text:
                return
        except requests.RequestException:
            pass
        time.sleep(10)
    print("Telegram: the new page is not live yet, sending anyway")
