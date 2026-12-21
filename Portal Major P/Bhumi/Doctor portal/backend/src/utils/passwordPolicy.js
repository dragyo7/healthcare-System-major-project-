// Password rules for every place a password is set (DEC-097), after NIST SP 800-63B-4 section 3.1.1.2:
// a password used as the only sign-in factor needs at least 15 characters (counted as Unicode code points),
// at least 64 must be allowed, no composition rules, and common or context-specific passwords are refused.
const MIN_LENGTH = 15;
const MAX_LENGTH = 64;
const BCRYPT_MAX_BYTES = 72;  // bcrypt ignores bytes past 72; refuse instead of silently truncating

// ponytail: short built-in blocklist of common long passwords; swap for a breached-password corpus
// (e.g. a k-anonymity range lookup) when the server may make outbound calls
const BLOCKLIST = new Set([
    "passwordpassword", "password1234567", "password12345678", "123456789012345", "1234567890123456",
    "qwertyuiopasdfg", "qwertyuiopasdfgh", "qwerty123456789", "abcdefghijklmno", "iloveyouiloveyou",
    "welcome12345678", "letmein12345678", "administrator123", "changemechangeme", "healthcare12345",
    "doctor123456789", "patient12345678", "hospital1234567"
]);
const SERVICE_WORDS = ["cdss", "healthcare", "medai"];

/** Returns a reason string when the password is not acceptable, otherwise null. */
function passwordProblem(password, { email } = {}) {
    if (typeof password !== "string") return "Password is required";
    const pw = password.trim();
    const length = [...pw].length;
    if (length < MIN_LENGTH) return `Password must be at least ${MIN_LENGTH} characters long`;
    if (length > MAX_LENGTH || Buffer.byteLength(pw, "utf8") > BCRYPT_MAX_BYTES) {
        return `Password must be at most ${MAX_LENGTH} characters (72 bytes)`;
    }
    const lower = pw.toLowerCase();
    if (BLOCKLIST.has(lower) || /^(.)\1+$/.test(pw)) return "This password is too common; choose another";
    const local = typeof email === "string" ? email.split("@")[0].toLowerCase() : "";
    if ((local.length >= 4 && lower.includes(local)) || SERVICE_WORDS.some((w) => lower.includes(w))) {
        return "Password must not contain your email name or the service name";
    }
    return null;
}

module.exports = { MIN_LENGTH, MAX_LENGTH, passwordProblem };

if (require.main === module) {
    const assert = require("assert");
    assert.match(passwordProblem("short"), /at least 15/);
    assert.match(passwordProblem("passwordpassword"), /too common/);
    assert.match(passwordProblem("aaaaaaaaaaaaaaaa"), /too common/);
    assert.match(passwordProblem("my cdss login phrase"), /service name/);
    assert.match(passwordProblem("aarav-sunny-river-77", { email: "aarav@gmail.com" }), /email name/);
    assert.match(passwordProblem("x".repeat(65)), /at most/);
    assert.equal(passwordProblem("correct horse battery"), null);
    assert.equal(passwordProblem("मेरा पासवर्ड बहुत लंबा"), null);  // Unicode counted by code point
    console.log("passwordPolicy self-check passed");
}
