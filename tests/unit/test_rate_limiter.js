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
