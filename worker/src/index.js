// Asks GitHub to run Sitrep's Morning brief now. If GitHub says no, tells you on Telegram.
// Nothing here ever prints or sends a token.

export default {
  async scheduled(_controller, env) {
    await start(env);
  },
};

export async function start(env, wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms))) {
  let problem;
  for (const attempt of [1, 2]) {
    try {
      const reply = await fetch(
        `https://api.github.com/repos/${env.REPO}/actions/workflows/${env.WORKFLOW}/dispatches`,
        {
          method: "POST",
          headers: {
            Authorization: `Bearer ${env.GITHUB_TOKEN}`,
            Accept: "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "sitrep-starter",
          },
          body: JSON.stringify({ ref: "main" }),
        },
      );
      if (reply.ok) {
        console.log("Morning brief started");
        return null;
      }
      problem = `HTTP ${reply.status}${await reason(reply)}`;
      if (reply.status < 500) break; // a wrong or expired token won't fix itself
    } catch (error) {
      problem = error.name; // the error could include the request, which carries the token
    }
    if (attempt === 1) await wait(60_000);
  }
  console.log(`GitHub did not start the brief: ${problem}`);
  await tell(env, `Sitrep: GitHub did not start this morning's brief (${problem}). Today's brief may be late.`);
  return problem;
}

async function reason(reply) {
  try {
    const { message } = await reply.json();
    return message ? `, ${String(message).slice(0, 120)}` : "";
  } catch {
    return "";
  }
}

async function tell(env, text) {
  if (!env.TELEGRAM_BOT_TOKEN || !env.TELEGRAM_CHAT_ID) {
    console.log("Telegram: not set up, so no message was sent");
    return;
  }
  try {
    const reply = await fetch(`https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/sendMessage`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ chat_id: env.TELEGRAM_CHAT_ID, text }),
    });
    console.log(reply.ok ? "Telegram: sent" : `Telegram: HTTP ${reply.status}`);
  } catch (error) {
    console.log(`Telegram: ${error.name}`);
  }
}
