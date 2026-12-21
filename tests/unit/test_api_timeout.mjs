// Runs the real resilientFetch against a request that never answers.
// node tests/unit/test_api_timeout.mjs
import { readFileSync } from "node:fs";
import assert from "node:assert";
const src = readFileSync(new URL("../../frontend/src/api/client.js", import.meta.url), "utf8").replaceAll("import.meta.env", "({})");
globalThis.window = { dispatchEvent() {}, localStorage: { getItem: () => null } };
globalThis.localStorage = window.localStorage;
globalThis.fetch = (_url, { signal }) => new Promise((_, reject) =>
  signal.addEventListener("abort", () => reject(Object.assign(new Error("aborted"), { name: "AbortError" }))));
const { resilientFetch } = await import("data:text/javascript," + encodeURIComponent(src));
for (const ms of [1500, 2500]) {
  const t0 = Date.now();
  const err = await resilientFetch("/doctor/cds", { timeoutMs: ms }).catch((e) => e);
  const took = Date.now() - t0;
  assert.ok(err.isTimeout && err.status === 504, "a timeout error");
  assert.ok(took >= ms - 50 && took < ms + 500, `gave up after ${took} ms, expected ~${ms}`);
  assert.match(err.message, new RegExp(`after ${Math.round(ms / 1000)} seconds`), `message names the real wait: ${err.message}`);
}
console.log("timeout checks pass");
