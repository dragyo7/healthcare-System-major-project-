/**
 * outOfBandDeliveryService.js
 *
 * Out-of-band delivery abstraction for patient activation and password reset links.
 * Strictly prohibits returning or logging raw tokens/URLs in production or when
 * ENABLE_DEV_LOCAL_ACTIVATION_LINKS !== "true".
 */

function isDevTokenEchoAllowed(env = process.env) {
    return env.NODE_ENV !== "production" && env.ENABLE_DEV_LOCAL_ACTIVATION_LINKS === "true";
}

async function deliverOutOfBandLink({ purpose, recipientEmail, actionPath, expiresInMinutes }) {
    const webhookUrl = (process.env.OUT_OF_BAND_DELIVERY_WEBHOOK_URL || "").trim();

    if (!webhookUrl) {
        return {
            delivered: false,
            status: "unverified_no_provider",
            channel: "out_of_band",
            message: "Out-of-band delivery provider is not configured; delivery is unverified."
        };
    }

    const publicOrigin = (process.env.PUBLIC_APP_URL || "").trim().replace(/\/+$/, "");
    const targetUrl = publicOrigin && actionPath.startsWith("/") ? `${publicOrigin}${actionPath}` : actionPath;

    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 5000);
    try {
        const headers = { "Content-Type": "application/json" };
        if (process.env.OUT_OF_BAND_DELIVERY_TOKEN) {
            headers.Authorization = `Bearer ${process.env.OUT_OF_BAND_DELIVERY_TOKEN.trim()}`;
        }

        const res = await fetch(webhookUrl, {
            method: "POST",
            headers,
            body: JSON.stringify({
                purpose,
                recipient_email: recipientEmail,
                action_url: targetUrl,
                expires_in_minutes: expiresInMinutes
            }),
            signal: controller.signal
        });
        clearTimeout(timeoutId);

        if (!res.ok) {
            return {
                delivered: false,
                status: "delivery_failed",
                channel: "webhook",
                message: `Out-of-band delivery provider returned HTTP ${res.status}.`
            };
        }

        return {
            delivered: true,
            status: "dispatched",
            channel: "webhook"
        };
    } catch (_) {
        clearTimeout(timeoutId);
        return {
            delivered: false,
            status: "delivery_failed",
            channel: "webhook",
            message: "Out-of-band delivery provider could not be reached."
        };
    }
}

module.exports = {
    isDevTokenEchoAllowed,
    deliverOutOfBandLink
};
