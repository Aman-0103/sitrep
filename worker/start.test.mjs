// node --test worker/   No network: every request is answered here.
import assert from "node:assert/strict";
import { test } from "node:test";
import { start } from "./src/index.js";

const env = { REPO: "Aman-0103/sitrep", WORKFLOW: "daily.yml", GITHUB_TOKEN: "gh-secret", TELEGRAM_BOT_TOKEN: "tg-secret", TELEGRAM_CHAT_ID: "42" };

function answer(...replies) {
  const calls = [];
  globalThis.fetch = async (url, options) => {
    calls.push({ url, options });
    const next = replies.shift();
    if (next instanceof Error) throw next;
    return new Response(next.body ? JSON.stringify(next.body) : null, { status: next.status });
  };
  return calls;
}

function quietly(run) {
  const lines = [];
  const log = console.log;
  console.log = (line) => lines.push(line);
  return run().finally(() => (console.log = log)).then((result) => ({ result, lines }));
}

test("starts the workflow on main and stays quiet when GitHub agrees", async () => {
  const calls = answer({ status: 204 });
  const { result } = await quietly(() => start(env));
  assert.equal(result, null);
  assert.equal(calls.length, 1);
  assert.equal(calls[0].url, "https://api.github.com/repos/Aman-0103/sitrep/actions/workflows/daily.yml/dispatches");
  assert.deepEqual(JSON.parse(calls[0].options.body), { ref: "main" });
});

test("a refusal is sent to Telegram without either token", async () => {
  const calls = answer({ status: 401, body: { message: "Bad credentials" } }, { status: 200 });
  const { result, lines } = await quietly(() => start(env, async () => {}));
  assert.equal(result, "HTTP 401, Bad credentials");
  assert.equal(calls.length, 2); // no retry for a bad token
  const text = JSON.parse(calls[1].options.body).text;
  assert.match(text, /did not start this morning's brief \(HTTP 401, Bad credentials\)/);
  for (const secret of ["gh-secret", "tg-secret"]) {
    assert.ok(!text.includes(secret) && !lines.join("\n").includes(secret));
  }
});

test("a GitHub outage gets one more try a minute later", async () => {
  const waits = [];
  answer({ status: 503 }, { status: 204 });
  const { result } = await quietly(() => start(env, async (ms) => waits.push(ms)));
  assert.equal(result, null);
  assert.deepEqual(waits, [60_000]);
});

test("network failures are reported by name only", async () => {
  const calls = answer(new TypeError("fetch failed for gh-secret"), new TypeError("again"), { status: 200 });
  const { result } = await quietly(() => start(env, async () => {}));
  assert.equal(result, "TypeError");
  assert.ok(!calls[2].options.body.includes("gh-secret"));
});
