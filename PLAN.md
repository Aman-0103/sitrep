# Sitrep v1 plan

**India's defence and geopolitics, every morning at six.**

One page, rebuilt once a day from public RSS feeds. No AI, no paid services, no article text: only headline, outlet, time, link and the feed's own snippet.

## How a day works

1. 00:30 UTC (06:00 IST): GitHub Actions starts on `ubuntu-latest`.
2. Fetch every feed in `feeds.yml`, keep items from the last 24 hours.
3. Drop excluded topics, score the rest with `keywords.yml`, merge duplicate headlines, drop anything already shown.
4. File each story in exactly one section, India half first.
5. Write `archive/YYYY-MM-DD.json` and `.md`, and the page in `docs/`. Commit and push.
6. Once the new page is live, send the India top 5 and the link to Telegram.

## Layout

| Half | Top | Sections |
|---|---|---|
| India | 5 | China & LAC · Pakistan & LoC · Navy & IOR · Procurement & DRDO · Intelligence & internal security |
| World | 5 | Indo-Pacific · Russia–Ukraine & Europe · Middle East · US & great powers · Rest of world (max 4 each) |

## Files

| File | Purpose |
|---|---|
| `feeds.yml` | The ~35 sources |
| `keywords.yml` | Keyword weights, exclusions, source weights, section rules |
| `sitrep/` | The Python that builds the brief |
| `tests/` | Scoring and dedupe tests |
| `docs/` | The published page (GitHub Pages) |
| `archive/` | Every past brief |
| `.github/workflows/daily.yml` | The 06:00 IST run |

## Choices made where the brief left room

- **Hosting:** Pages serves the `docs/` folder of `main` directly, so the workflow uploads no artifacts.
- **"Already shown":** checked against earlier days in `archive/`, by link and by headline. Running twice on one day rebuilds that day's brief instead of emptying it.
- **India stories from foreign outlets** go in the India half. "India angle" marks stories in the World half that mention India.
- **India sections** hold up to 5 stories each. The brief only limited the World regions.
- **Starting on time:** a Cloudflare Worker starts the run at 05:55 IST, and GitHub's schedule is the backup. Each brief covers everything since the previous one: at least 24 hours, at most 48.
- **Quiet feeds:** a feed with nothing new for 3 days gets a warning line, whether it is broken or just silent.
- **Telegram:** needs two secrets, the bot token and the chat ID. Without them the run still publishes the page and skips the message.

## Order

1. This plan
2. Build
3. Tests for scoring and dedupe
4. One manual run on GitHub
5. Live page URL

Anything outside this goes in `V2.md`.
