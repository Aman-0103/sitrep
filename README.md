# Sitrep

**India's defence and geopolitics, every morning at six.**

### [Read today's brief](https://aman-0103.github.io/sitrep/)

A free page rebuilt daily from about 35 public feeds: India first, then the world. No AI writes any of it. Each story shows its headline, outlet, time and the feed's own snippet, and links to the original.

## Put it on your phone

Open the page, then:

- **iPhone:** in Safari, tap Share, then Add to Home Screen.
- **Android:** in Chrome, tap the three dots, then Add to Home screen.

Open it once from its new icon, and from then on it works without a connection too.

## Get it on Telegram

1. In Telegram, message [@BotFather](https://t.me/BotFather), send `/newbot` and copy the token it gives you.
2. Send your new bot any message.
3. Open `https://api.telegram.org/bot<TOKEN>/getUpdates` in a browser, with your token in place of `<TOKEN>`. Copy the number after `"chat":{"id":`.
4. In this repository, go to Settings → Secrets and variables → Actions and add two secrets: `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`.

The India top 5 arrives each morning once the new page is live.

## Change what it covers

- [`feeds.yml`](feeds.yml): the sources.
- [`keywords.yml`](keywords.yml): what counts as important, what to leave out, how much to trust each outlet and where stories are filed.

Edits take effect at the next run. To run it now: Actions → Morning brief → Run workflow.

## How it works

GitHub starts the run at 06:00 IST, sometimes a few minutes late. [`daily.yml`](.github/workflows/daily.yml) fetches the feeds, saves the brief to [`archive/`](archive) and publishes the page in `docs/`.

To try it on your own computer:

```bash
pip install -r requirements.txt
python -m sitrep build
```
