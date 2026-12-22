/**
 * Lightweight, in-memory rate limiter middleware for sensitive authentication endpoints.
 * Protects against credential brute-forcing and activation abuse.
 */

const createRateLimiter = ({ windowMs = 60 * 1000, max = 60, message = "Too many requests, please try again later." } = {}) => {
    const hits = new Map();

    // Periodic cleanup of expired IP records every 5 minutes
    setInterval(() => {
        const now = Date.now();
        for (const [ip, record] of hits.entries()) {
            if (now - record.resetTime > 0) {
                hits.delete(ip);
            }
        }
    }, 5 * 60 * 1000).unref();

    return (req, res, next) => {
        // Only the server's own configuration can turn the limit off, never a request header
        if (process.env.NODE_ENV === "test") {
            return next();
        }

        // After authentication count per user, so staff behind one hospital network address do not share a limit
        const ip = (req.user && req.user.user_id && `user:${req.user.user_id}`) ||
            req.ip || req.headers["x-forwarded-for"] || req.socket.remoteAddress || "127.0.0.1";
        const now = Date.now();

        let record = hits.get(ip);
        if (!record || now > record.resetTime) {
            record = { count: 1, resetTime: now + windowMs };
            hits.set(ip, record);
        } else {
            record.count += 1;
        }

        res.setHeader("X-RateLimit-Limit", max);
        res.setHeader("X-RateLimit-Remaining", Math.max(0, max - record.count));
        res.setHeader("X-RateLimit-Reset", Math.ceil(record.resetTime / 1000));

        if (record.count > max) {
            res.setHeader("Retry-After", Math.ceil((record.resetTime - now) / 1000));
            return res.status(429).json({
                message,
                retry_after_seconds: Math.ceil((record.resetTime - now) / 1000)
            });
        }

        next();
    };
};

const authRateLimiter = createRateLimiter({
    windowMs: 60 * 1000, // 1 minute
    max: 60,            // 60 auth requests per minute per IP
    message: "Too many authentication requests from this IP. Please try again after 60 seconds."
});

/**
 * Per-account sign-in lockout (DEC-097): after LOCKOUT_FAILURES failed sign-ins for one email within
 * LOCKOUT_WINDOW_MS, that account's sign-in is refused for LOCKOUT_WINDOW_MS. A success clears the count.
 * Wraps the login handler without changing it: it reads the response status when the response finishes.
 * Unlike the IP limiter it also runs under NODE_ENV=test, so the integration test can exercise it.
 * ponytail: in-memory and per process; move to a DB table (users.failed_logins, locked_until) for several servers.
 */
const LOCKOUT_FAILURES = 10;
const LOCKOUT_WINDOW_MS = 15 * 60 * 1000;
const loginFailures = new Map();

const loginLockout = (req, res, next) => {
    const email = typeof req.body?.email === "string" ? req.body.email.trim().toLowerCase() : "";
    if (!email) return next();
    const key = `${req.path}|${email}`;
    const now = Date.now();
    const record = loginFailures.get(key);
    if (record && now - record.first > LOCKOUT_WINDOW_MS && !record.lockedUntil) loginFailures.delete(key);
    const current = loginFailures.get(key);
    if (current && current.lockedUntil && now < current.lockedUntil) {
        const retry = Math.ceil((current.lockedUntil - now) / 1000);
        res.setHeader("Retry-After", retry);
        return res.status(429).json({
            message: `Too many failed sign-in attempts for this account. Try again in ${Math.ceil(retry / 60)} minutes.`,
            error: "ACCOUNT_TEMPORARILY_LOCKED",
            retry_after_seconds: retry
        });
    }
    if (current && current.lockedUntil) loginFailures.delete(key);  // lock expired
    res.on("finish", () => {
        if (res.statusCode === 200) {
            loginFailures.delete(key);
        } else if (res.statusCode === 401) {
            const r = loginFailures.get(key) || { count: 0, first: Date.now() };
            r.count += 1;
            if (r.count >= LOCKOUT_FAILURES) r.lockedUntil = Date.now() + LOCKOUT_WINDOW_MS;
            loginFailures.set(key, r);
        }
    });
    next();
};

// Expensive or abusable clinical routes: CDS questions (model inference) and file uploads (OCR)
const cdsRateLimiter = createRateLimiter({
    windowMs: 60 * 1000,
    max: 30,
    message: "Too many clinical assistant requests. Please wait a minute and try again."
});
const uploadRateLimiter = createRateLimiter({
    windowMs: 60 * 1000,
    max: 10,
    message: "Too many uploads. Please wait a minute and try again."
});

module.exports = {
    createRateLimiter,
    authRateLimiter,
    loginLockout,
    LOCKOUT_FAILURES,
    cdsRateLimiter,
    uploadRateLimiter
};
