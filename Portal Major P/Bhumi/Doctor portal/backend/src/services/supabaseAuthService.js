/**
 * supabaseAuthService.js
 *
 * Server-side verification of Supabase Auth user sessions against the configured
 * Supabase project without relying on client-supplied claims or service_role keys.
 */

const getSupabaseConfig = (env = process.env) => {
    const rawUrl = (env.SUPABASE_URL || "").trim().replace(/\/+$/, "");
    const rawKey = (env.SUPABASE_PUBLISHABLE_KEY || env.SUPABASE_ANON_KEY || "").trim();
    return {
        supabaseUrl: rawUrl,
        supabaseKey: rawKey
    };
};

const isValidSupabaseBaseUrl = (urlStr) => {
    if (!urlStr) return false;
    try {
        const parsed = new URL(urlStr);
        return (parsed.protocol === "https:" || parsed.protocol === "http:") && !urlStr.includes("placeholder");
    } catch {
        return false;
    }
};

/**
 * Verifies a Supabase access token against ${SUPABASE_URL}/auth/v1/user.
 * Never trusts client-supplied role metadata or email-only identity claims.
 */
async function verifySupabaseSessionToken(accessToken, options = {}) {
    const { requireGoogleProvider = true } = options;

    if (!accessToken || typeof accessToken !== "string" || accessToken.trim().split(".").length !== 3) {
        const err = new Error("A valid Supabase session access token is required.");
        err.status = 400;
        err.code = "INVALID_SUPABASE_TOKEN_FORMAT";
        throw err;
    }

    const { supabaseUrl, supabaseKey } = getSupabaseConfig();
    if (!isValidSupabaseBaseUrl(supabaseUrl) || !supabaseKey || supabaseKey.includes("placeholder")) {
        const err = new Error("Supabase server verification is not configured (SUPABASE_URL and SUPABASE_ANON_KEY/SUPABASE_PUBLISHABLE_KEY required).");
        err.status = 503;
        err.code = "SUPABASE_NOT_CONFIGURED";
        throw err;
    }

    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 6000);

    let response;
    let payload = null;
    try {
        response = await fetch(`${supabaseUrl}/auth/v1/user`, {
            method: "GET",
            headers: {
                apikey: supabaseKey,
                Authorization: `Bearer ${accessToken.trim()}`
            },
            signal: controller.signal
        });
        payload = await response.json().catch(() => null);
    } catch (fetchErr) {
        clearTimeout(timeoutId);
        const err = new Error("Unable to reach Supabase authentication service for session verification.");
        err.status = 502;
        err.code = "SUPABASE_VERIFICATION_UNAVAILABLE";
        throw err;
    }
    clearTimeout(timeoutId);

    if (!response.ok || !payload || !payload.id) {
        const err = new Error("Supabase session verification failed or token has expired.");
        err.status = 401;
        err.code = "INVALID_SUPABASE_SESSION";
        throw err;
    }

    const email = typeof payload.email === "string" ? payload.email.trim().toLowerCase() : "";
    if (!email) {
        const err = new Error("Verified Supabase session does not include a confirmed email address.");
        err.status = 403;
        err.code = "SUPABASE_EMAIL_MISSING";
        throw err;
    }

    const isEmailConfirmed = Boolean(payload.email_confirmed_at || payload.confirmed_at);
    if (!isEmailConfirmed) {
        const err = new Error("Supabase account email address is not verified.");
        err.status = 403;
        err.code = "SUPABASE_EMAIL_UNVERIFIED";
        throw err;
    }

    const providers = new Set([
        ...(Array.isArray(payload.app_metadata?.providers) ? payload.app_metadata.providers : []),
        ...(payload.app_metadata?.provider ? [payload.app_metadata.provider] : []),
        ...(Array.isArray(payload.identities)
            ? payload.identities.map((ident) => ident && ident.provider).filter(Boolean)
            : [])
    ]);

    if (requireGoogleProvider && !providers.has("google")) {
        const err = new Error("Verified Supabase session is not backed by Google OAuth.");
        err.status = 403;
        err.code = "GOOGLE_PROVIDER_REQUIRED";
        throw err;
    }

    return {
        supabaseUserId: String(payload.id),
        email,
        provider: providers.has("google") ? "google" : (payload.app_metadata?.provider || "unknown")
    };
}

module.exports = {
    getSupabaseConfig,
    verifySupabaseSessionToken
};
