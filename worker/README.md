# Sitrep starter

GitHub's own 06:00 schedule has started Sitrep's run more than 7 hours late. This Cloudflare Worker (free plan) asks GitHub to start the Morning brief at 05:55 IST every day. If GitHub refuses, it sends you a Telegram message saying so. GitHub's schedule stays on as a backup, and does nothing once the day's brief is out.

## Set it up

You need Node.js 20 or later, a free Cloudflare account, and the Telegram bot token and chat ID from the main [README](../README.md#get-it-on-telegram).

1. **Make a GitHub token.** On GitHub go to Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token.
   - Repository access: **Only select repositories** → `Aman-0103/sitrep`.
   - Repository permissions: **Actions → Read and write**. Leave everything else as it is.
   - Choose an expiry date and note it. When the token expires, the Worker will tell you on Telegram.
   - Copy the token. GitHub shows it only once.
2. **Sign in to Cloudflare** from a terminal in this folder:
   ```bash
   cd worker
   npx wrangler@4 login
   ```
3. **Deploy:**
   ```bash
   npx wrangler@4 deploy
   ```
4. **Add the three secrets.** Each command asks you to paste the value, so nothing lands in your shell history:
   ```bash
   npx wrangler@4 secret put GITHUB_TOKEN
   npx wrangler@4 secret put TELEGRAM_BOT_TOKEN
   npx wrangler@4 secret put TELEGRAM_CHAT_ID
   ```
5. **Check the next morning.** In the repository's Actions tab, a "Morning brief" run marked `workflow_dispatch` should appear around 05:55 IST. If GitHub refused it, Telegram will tell you why.

If the token expires or is revoked, make a new one (step 1) and run `npx wrangler@4 secret put GITHUB_TOKEN` again.

## Tests

`node --test worker/` runs the Worker's tests from the repository folder. They make no network requests.
