/**
 * The auth rate limit cannot be switched off by anything the caller sends (RECTIFICATION_LIST item 3).
 * No database needed:  node tests/unit/test_rate_limiter.js
 */
const assert = require("assert");
const path = require("path");
const { createRateLimiter } = require(path.resolve(__dirname, "../../Portal Major P/Bhumi/Doctor portal/backend/src/middleware/rateLimiter"));

delete process.env.NODE_ENV;
const limit = createRateLimiter({ windowMs: 60000, max: 2 });
const call = (headers) => {
  let status = 200;
  const res = { setHeader() {}, status(c) { status = c; return this; }, json() { return this; } };
  limit({ ip: "10.0.0.1", headers, socket: {} }, res, () => {});
  return status;
};
const statuses = [1, 2, 3, 4].map(() => call({ "x-test-bypass-rate-limit": "true", "x-forwarded-for": "1.2.3.4" }));
assert.deepStrictEqual(statuses, [200, 200, 429, 429], `bypass header must not skip the limit: ${statuses}`);
console.log("PASS rate limit ignores client bypass headers");

// DEC-097: authenticated requests are counted per user, not per shared network address
const perUser = createRateLimiter({ windowMs: 60000, max: 1 });
const callAs = (userId) => {
  let status = 200;
  const res = { setHeader() {}, status(c) { status = c; return this; }, json() { return this; } };
  perUser({ ip: "10.9.9.9", headers: {}, socket: {}, user: { user_id: userId } }, res, () => {});
  return status;
};
assert.deepStrictEqual([callAs(1), callAs(2), callAs(1)], [200, 200, 429], "two users behind one IP get separate limits");
console.log("PASS limits count per signed-in user");

// DEC-097: per-account lockout after repeated failed sign-ins; a success clears the count
const { EventEmitter } = require("events");
const { loginLockout, LOCKOUT_FAILURES } = require(path.resolve(__dirname, "../../Portal Major P/Bhumi/Doctor portal/backend/src/middleware/rateLimiter"));
const attempt = (email, outcome) => {
  const res = Object.assign(new EventEmitter(), { statusCode: 200, setHeader() {}, status(c) { this.statusCode = c; return this; }, json() { return this; } });
  let reached = false;
  loginLockout({ path: "/doctor/login", body: { email } }, res, () => { reached = true; res.statusCode = outcome; });
  res.emit("finish");
  return reached ? outcome : res.statusCode;
};
for (let i = 0; i < LOCKOUT_FAILURES - 1; i++) attempt("a@x.org", 401);
assert.strictEqual(attempt("a@x.org", 200), 200, "success before the limit is allowed");
for (let i = 0; i < LOCKOUT_FAILURES; i++) attempt("a@x.org", 401);
assert.strictEqual(attempt("a@x.org", 200), 429, "locked after repeated failures, even with the right password");
assert.strictEqual(attempt("B@x.org", 200), 200, "other accounts are not affected");
assert.strictEqual(attempt("A@X.ORG", 200), 429, "email matching ignores case");
console.log("PASS per-account sign-in lockout");
