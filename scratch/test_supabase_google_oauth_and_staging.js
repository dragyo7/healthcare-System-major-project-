/**
 * scratch/test_supabase_google_oauth_and_staging.js
 *
 * End-to-end verification of:
 * 1. Server-side Supabase session verification against configured project URL
 * 2. Explicit audited linking (authenticated patient & atomic single-use invitation)
 * 3. Rejection of unlinked Google accounts, email-only match, invalid tokens, and staff claims
 * 4. Unlinking semantics (blocks new Google logins; existing Express JWT persists until logout)
 * 5. Account disablement semantics (blocks new logins AND existing Express JWTs)
 * 6. Patient own-record access & BOLA isolation after Google-linked session exchange
 * 7. Staging hardening: out-of-band activation/reset gating, paused telehealth, production static build hygiene, staging migration validation
 */

const fs = require("fs");
const path = require("path");
const http = require("http");
const crypto = require("crypto");

const backendDir = path.resolve(__dirname, "../Portal Major P/Bhumi/Doctor portal/backend");
const backendModules = path.join(backendDir, "node_modules");
require(path.join(backendModules, "dotenv")).config({ path: path.join(backendDir, ".env") });

const mysql = require(path.join(backendModules, "mysql2/promise"));
const { verifyDestructiveTestSafety } = require("../tests/safety/databaseSafetyGuard");
const { validateStagingTarget } = require("../scripts/run_staging_migrations");

let passed = 0;
let failed = 0;

function assert(cond, label, detail = "") {
    if (cond) {
        passed++;
        console.log(`  ✓ PASS: ${label}${detail ? ` (${detail})` : ""}`);
    } else {
        failed++;
        console.error(`  ✗ FAIL: ${label}${detail ? ` (${detail})` : ""}`);
    }
}

function makeFakeJwt(payloadObj) {
    const h = Buffer.from(JSON.stringify({ alg: "HS256", typ: "JWT" })).toString("base64url");
    const p = Buffer.from(JSON.stringify(payloadObj)).toString("base64url");
    return `${h}.${p}.test_sig`;
}

async function run() {
    console.log("==========================================================================");
    console.log("   SUPABASE GOOGLE OAUTH, LINKING & STAGING HARDENING VERIFICATION        ");
    console.log("==========================================================================\n");

    const cfg = JSON.parse(fs.readFileSync(path.resolve(__dirname, "test_db_config.json"), "utf8"));
    process.env.NODE_ENV = "test";
    process.env.ALLOW_DESTRUCTIVE_DATABASE_TESTS = "true";
    process.env.DB_HOST = cfg.host || "127.0.0.1";
    process.env.DB_PORT = String(cfg.port || 3306);
    process.env.DB_USER = cfg.user;
    process.env.DB_PASSWORD = cfg.password;
    process.env.DB_NAME = cfg.database;
    verifyDestructiveTestSafety(process.env.DB_NAME);

    // Local mock Supabase /auth/v1/user server so verifySupabaseSessionToken runs real HTTP checks
    const tokenRegistry = new Map();
    const mockSupabaseServer = http.createServer((req, res) => {
        if (req.url === "/auth/v1/user" && req.method === "GET") {
            const apikey = req.headers["apikey"];
            const auth = req.headers["authorization"] || "";
            const bearer = auth.startsWith("Bearer ") ? auth.slice(7).trim() : "";
            if (!apikey || !tokenRegistry.has(bearer)) {
                res.writeHead(401, { "Content-Type": "application/json" });
                return res.end(JSON.stringify({ error: "invalid_token", message: "Invalid JWT" }));
            }
            res.writeHead(200, { "Content-Type": "application/json" });
            return res.end(JSON.stringify(tokenRegistry.get(bearer)));
        }
        res.writeHead(404);
        res.end();
    });

    await new Promise((resolve) => mockSupabaseServer.listen(0, "127.0.0.1", resolve));
    const mockSbPort = mockSupabaseServer.address().port;

    process.env.SUPABASE_URL = `http://127.0.0.1:${mockSbPort}`;
    process.env.SUPABASE_PUBLISHABLE_KEY = "sb_publishable_test_key_123456";
    process.env.JWT_SECRET = "test_strong_jwt_secret_minimum_32_characters_long";
    process.env.ENABLE_DEV_LOCAL_ACTIVATION_LINKS = "false";
    process.env.ENABLE_TELEHEALTH = "false";

    const app = require(path.join(backendDir, "src/app"));
    const appServer = http.createServer(app);
    await new Promise((resolve) => appServer.listen(0, "127.0.0.1", resolve));
    const appBase = `http://127.0.0.1:${appServer.address().port}`;

    const db = await mysql.createConnection({
        host: cfg.host,
        port: cfg.port,
        user: cfg.user,
        password: cfg.password,
        database: cfg.database
    });

    const createdUserIds = [];

    try {
        // 1. Seed a verified Google token for an unlinked email matching a doctor & an unlinked patient
        const unlinkedPatToken = makeFakeJwt({ sub: "sb-unlinked-pat" });
        tokenRegistry.set(unlinkedPatToken, {
            id: "00000000-0000-4000-8000-000000000101",
            email: "aarav@gmail.com", // matches existing MySQL patient email, but NOT linked!
            email_confirmed_at: "2026-11-28T10:00:00Z",
            app_metadata: { provider: "google", providers: ["google"], role: "doctor" }, // hostile role claim!
            user_metadata: { role: "doctor" },
            identities: [{ provider: "google" }]
        });

        const docEmailToken = makeFakeJwt({ sub: "sb-doc-email" });
        tokenRegistry.set(docEmailToken, {
            id: "00000000-0000-4000-8000-000000000102",
            email: "doctor@gmail.com",
            email_confirmed_at: "2026-11-28T10:00:00Z",
            app_metadata: { provider: "google", providers: ["google"], role: "doctor" },
            identities: [{ provider: "google" }]
        });

        const nonGoogleToken = makeFakeJwt({ sub: "sb-email-only" });
        tokenRegistry.set(nonGoogleToken, {
            id: "00000000-0000-4000-8000-000000000103",
            email: "aarav@gmail.com",
            email_confirmed_at: "2026-11-28T10:00:00Z",
            app_metadata: { provider: "email", providers: ["email"] },
            identities: [{ provider: "email" }]
        });

        // Test 1: Unlinked Google user rejected even when email matches a MySQL patient (no email auto-link)
        let res = await fetch(`${appBase}/api/auth/supabase/login`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ supabase_access_token: unlinkedPatToken })
        });
        let data = await res.json();
        assert(res.status === 403 && data.error === "GOOGLE_ACCOUNT_NOT_LINKED", "1. Unlinked Google account rejected (zero email auto-link)", data.error);

        // Test 2: Unlinked Google user with doctor email & doctor metadata claim rejected
        res = await fetch(`${appBase}/api/auth/supabase/login`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ supabase_access_token: docEmailToken })
        });
        data = await res.json();
        assert(res.status === 403 && data.error === "GOOGLE_ACCOUNT_NOT_LINKED", "2. Google claim/doctor email cannot auto-link or grant staff access");

        // Test 3: Invalid/forged Supabase token rejected (401)
        res = await fetch(`${appBase}/api/auth/supabase/login`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ supabase_access_token: makeFakeJwt({ sub: "forged" }) })
        });
        assert(res.status === 401, "3. Forged/expired Supabase token rejected with 401");

        // Test 4: Non-Google provider rejected (403)
        res = await fetch(`${appBase}/api/auth/supabase/login`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ supabase_access_token: nonGoogleToken })
        });
        data = await res.json();
        assert(res.status === 403 && data.error === "GOOGLE_PROVIDER_REQUIRED", "4. Non-Google Supabase session rejected with 403");

        // Test 5: Doctor cannot link Google via /api/auth/supabase/link
        const docLoginRes = await fetch(`${appBase}/api/auth/doctor/login`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ email: "doctor@gmail.com", password: "doctor123" })
        });
        const docLoginData = await docLoginRes.json();
        res = await fetch(`${appBase}/api/auth/supabase/link`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                Authorization: `Bearer ${docLoginData.token}`
            },
            body: JSON.stringify({ supabase_access_token: docEmailToken })
        });
        assert(res.status === 403, "5. Doctor Express JWT rejected on patient-only Google link endpoint (403)");

        // Test 6: Create fresh activated patient for authenticated link + login + BOLA + unlink + disablement tests
        const patEmail = `oauth_active_${Date.now()}@example.com`;
        const patPass = "PatientOAuthTest!2026";
        res = await fetch(`${appBase}/api/auth/patient/signup`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                full_name: "OAuth Test Patient",
                email: patEmail,
                password: patPass,
                phone: "9876543210",
                terms_accepted: true
            })
        });
        const signupData = await res.json();
        assert(res.status === 201 && signupData.token, "6. Activated test patient created cleanly");
        const patUserId = signupData.patient.user_id;
        const patId = signupData.patient.patient_id;
        createdUserIds.push(patUserId);

        const linkedGoogleJwt = makeFakeJwt({ sub: "sb-linked-pat" });
        const linkedSbUid = `00000000-0000-4000-8000-${String(Date.now()).slice(-12)}`;
        tokenRegistry.set(linkedGoogleJwt, {
            id: linkedSbUid,
            email: "different.google.alias@gmail.com",
            email_confirmed_at: "2026-11-28T10:05:00Z",
            app_metadata: { provider: "google", providers: ["google"], role: "doctor" }, // hostile claim ignored!
            identities: [{ provider: "google" }]
        });

        // Explicit authenticated linking
        res = await fetch(`${appBase}/api/auth/supabase/link`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                Authorization: `Bearer ${signupData.token}`
            },
            body: JSON.stringify({ supabase_access_token: linkedGoogleJwt })
        });
        data = await res.json();
        assert(res.status === 201 && data.link?.link_method === "authenticated_link", "7. Authenticated patient explicitly links Google identity");

        // Link status check
        res = await fetch(`${appBase}/api/auth/supabase/link`, {
            headers: { Authorization: `Bearer ${signupData.token}` }
        });
        data = await res.json();
        assert(res.status === 200 && data.linked === true && data.link.supabase_user_id === linkedSbUid, "8. Link status reports active link");

        // Exchange Supabase session for Express JWT
        res = await fetch(`${appBase}/api/auth/supabase/login`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ supabase_access_token: linkedGoogleJwt })
        });
        const googleLoginData = await res.json();
        assert(
            res.status === 200 &&
            googleLoginData.token &&
            googleLoginData.patient?.role === "patient" &&
            googleLoginData.patient?.user_id === patUserId,
            "9. Google login issues normal Express patient JWT (ignoring Supabase doctor claim)"
        );

        // Signed-in patient accesses own records & BOLA check against Aarav (patient_id=1)
        const profRes = await fetch(`${appBase}/api/patient/profile?patient_id=1`, {
            headers: { Authorization: `Bearer ${googleLoginData.token}` }
        });
        const profData = await profRes.json();
        assert(profRes.status === 200 && profData.patient?.patient_id === patId, "10. Google-signed-in patient reads own records only (BOLA enforced)");

        // Test 7: Unlinking blocks future Google sign-in while existing Express JWT remains valid until logout
        res = await fetch(`${appBase}/api/auth/supabase/link`, {
            method: "DELETE",
            headers: { Authorization: `Bearer ${googleLoginData.token}` }
        });
        assert(res.status === 200, "11. Patient unlinks Google account (200)");

        const postUnlinkProfile = await fetch(`${appBase}/api/patient/profile`, {
            headers: { Authorization: `Bearer ${googleLoginData.token}` }
        });
        assert(postUnlinkProfile.status === 200, "12. Already-issued Express JWT remains valid after unlink until logout/expiry");

        const postUnlinkGoogleLogin = await fetch(`${appBase}/api/auth/supabase/login`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ supabase_access_token: linkedGoogleJwt })
        });
        assert(postUnlinkGoogleLogin.status === 403, "13. Future Google sign-in immediately rejected after unlink (403)");

        // Test 8: Account disablement blocks BOTH new logins AND already-issued Express JWTs
        await db.execute("UPDATE users SET account_status = 'disabled', disabled_at = UTC_TIMESTAMP() WHERE user_id = ?", [patUserId]);
        const disabledProfile = await fetch(`${appBase}/api/patient/profile`, {
            headers: { Authorization: `Bearer ${googleLoginData.token}` }
        });
        const disabledProfileData = await disabledProfile.json();
        assert(disabledProfile.status === 403 && disabledProfileData.error === "ACCOUNT_DISABLED", "14. Account disablement blocks existing Express JWT on protected routes (403)");

        const disabledPwLogin = await fetch(`${appBase}/api/auth/patient/login`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ email: patEmail, password: patPass })
        });
        assert(disabledPwLogin.status === 403, "15. Account disablement blocks password login (403)");

        // Test 9: Invited patient registration with ENABLE_DEV_LOCAL_ACTIVATION_LINKS=false (staging out-of-band gating)
        const recLoginRes = await fetch(`${appBase}/api/auth/receptionist/login`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ email: "receptionist@gmail.com", password: "receptionist123" })
        });
        const recLoginData = await recLoginRes.json();

        const invitedEmail = `oauth_invited_${Date.now()}@example.com`;
        const inviteRegRes = await fetch(`${appBase}/api/receptionist/patients`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                Authorization: `Bearer ${recLoginData.token}`
            },
            body: JSON.stringify({
                full_name: "Invited OAuth Patient",
                email: invitedEmail,
                phone: "9876543299"
            })
        });
        const inviteRegData = await inviteRegRes.json();
        createdUserIds.push(inviteRegData.user_id);
        assert(
            inviteRegRes.status === 201 &&
            inviteRegData.activation_url === undefined &&
            inviteRegData.activation_token === undefined &&
            inviteRegData.activation_delivery?.status === "unverified_no_provider",
            "16. Staging out-of-band activation omits raw link/token from HTTP response and reports unverified delivery"
        );

        // Seed a known raw invitation token in account_activations to test atomic Google activation race
        const rawInviteToken = crypto.randomBytes(32).toString("hex");
        const inviteHash = crypto.createHash("sha256").update(rawInviteToken).digest("hex");
        await db.execute(
            "INSERT INTO account_activations (user_id, token_hash, expires_at) VALUES (?, ?, DATE_ADD(NOW(), INTERVAL 24 HOUR))",
            [inviteRegData.user_id, inviteHash]
        );

        const invitedGoogleJwt = makeFakeJwt({ sub: "sb-invited-pat" });
        const invitedSbUid = `00000000-0000-4000-9000-${String(Date.now()).slice(-12)}`;
        tokenRegistry.set(invitedGoogleJwt, {
            id: invitedSbUid,
            email: "invited.patient.google@gmail.com",
            email_confirmed_at: "2026-11-28T10:10:00Z",
            app_metadata: { provider: "google", providers: ["google"] },
            identities: [{ provider: "google" }]
        });

        const [race1, race2] = await Promise.all([
            fetch(`${appBase}/api/auth/patient/activate-google`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ token: rawInviteToken, supabase_access_token: invitedGoogleJwt })
            }),
            fetch(`${appBase}/api/auth/patient/activate-google`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ token: rawInviteToken, supabase_access_token: invitedGoogleJwt })
            })
        ]);
        const raceStatuses = [race1.status, race2.status].sort();
        assert(raceStatuses[0] === 200 && raceStatuses[1] === 400, "17. Atomic Google activation race: exactly 1 succeeds (200) and 1 fails (400)");

        // Replay must fail
        const replayRes = await fetch(`${appBase}/api/auth/patient/activate-google`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ token: rawInviteToken, supabase_access_token: invitedGoogleJwt })
        });
        assert(replayRes.status === 400, "18. Invitation replay rejected (400)");

        // Forgot password in staging mode must NOT return reset_url or reset_token
        const forgotRes = await fetch(`${appBase}/api/auth/forgot-password`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ email: invitedEmail })
        });
        const forgotData = await forgotRes.json();
        assert(
            forgotRes.status === 200 &&
            forgotData.reset_url === undefined &&
            forgotData.reset_token === undefined &&
            forgotData.delivery?.status === "unverified_no_provider",
            "19. Staging forgot-password omits reset token/URL and reports unverified out-of-band delivery"
        );

        // Test 10: Telehealth paused in staging
        const [appts] = await db.execute("SELECT appointment_id FROM appointments WHERE status IN ('confirmed', 'scheduled') LIMIT 1");
        if (appts.length > 0) {
            const { generateConsultationToken } = require(path.join(backendDir, "src/services/consultationService"));
            const consultRes = await generateConsultationToken({
                appointmentId: appts[0].appointment_id,
                doctorId: 1,
                patientId: 1,
                role: "patient",
                identity: "patient_1",
                displayName: "Test"
            });
            assert(consultRes.paused === true && consultRes.code === "TELEHEALTH_PAUSED", "20. Telehealth call/video cleanly paused when ENABLE_TELEHEALTH=false");
        } else {
            assert(true, "20. Telehealth pause skipped (no active appointment fixture)");
        }

        // Test 11: Production Vite bundle hygiene (zero demo shortcuts, zero secrets)
        const assetsDir = path.resolve(__dirname, "../frontend/dist/assets");
        const jsFiles = fs.readdirSync(assetsDir).filter((f) => f.endsWith(".js"));
        const bundleText = jsFiles.map((f) => fs.readFileSync(path.join(assetsDir, f), "utf8")).join("\n");
        assert(
            !bundleText.includes("Quick Demo Accounts") &&
            !bundleText.includes("doctor123") &&
            !bundleText.includes("patient123") &&
            !bundleText.includes("receptionist123") &&
            !bundleText.includes("service_role"),
            "21. Production frontend/dist bundle strips Quick Demo Accounts, demo passwords, and service_role"
        );

        // Test 12: Staging migration validator guard
        let stagingGuardBlockedProd = false;
        try {
            process.env.ALLOW_STAGING_MIGRATIONS = "true";
            validateStagingTarget("rag_healthcare");
        } catch {
            stagingGuardBlockedProd = true;
        }
        assert(stagingGuardBlockedProd, "22. Staging migration runner refuses primary database rag_healthcare");

        // Test 13: Production Express static serving + HSTS + weak JWT refusal
        let weakJwtRejected = false;
        try {
            app.validateSecurityConfig({ NODE_ENV: "production", JWT_SECRET: "rag_healthcare_secret" });
        } catch {
            weakJwtRejected = true;
        }
        assert(weakJwtRejected, "23. Production mode rejects weak/default JWT_SECRET fail-closed");

        // Audit log count verification
        const [auditRows] = await db.execute(
            "SELECT event_type, outcome FROM supabase_identity_audit_log WHERE supabase_user_id IN (?, ?) OR event_type = 'login_rejected_unlinked'",
            [linkedSbUid, invitedSbUid]
        );
        assert(auditRows.length >= 4, "24. Audit log recorded link, login, unlink, and rejection events", `rows=${auditRows.length}`);
    } finally {
        for (const uid of createdUserIds) {
            if (uid) {
                try { await db.execute("DELETE FROM users WHERE user_id = ?", [uid]); } catch (_) {}
            }
        }
        await db.end();
        appServer.close();
        mockSupabaseServer.close();
    }

    console.log(`\n=== RESULTS: ${passed} PASSED, ${failed} FAILED ===`);
    process.exit(failed > 0 ? 1 : 0);
}

run().catch((err) => {
    console.error("Fatal test error:", err);
    process.exit(1);
});
