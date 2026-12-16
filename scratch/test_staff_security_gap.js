/**
 * scratch/test_staff_security_gap.js
 *
 * Verifies Section 2.A Security Invariants:
 * 1. Missing operator secret disables secret auth path (predictable fallback removed).
 * 2. Unauthorized caller without administrative credentials is rejected (403).
 * 3. Self-approval is strictly prohibited (403 SELF_APPROVAL_PROHIBITED).
 * 4. Legitimate authorized staff administrator can update approval status (200).
 * 5. Dynamic revocation invalidates active JWT sessions immediately on next request (403 STAFF_REVOKED).
 *
 * Runs strictly against rag_healthcare_test on port 5001.
 * Uses FixtureTracker for targeted cleanup.
 */

const http = require("http");
const fs = require("fs");
const path = require("path");
const bcrypt = require("../Portal Major P/Bhumi/Doctor portal/backend/node_modules/bcrypt");
const { initSafetyGuard } = require("./test_safety_preflight");

function request(options, data) {
    return new Promise((resolve, reject) => {
        const req = http.request(options, (res) => {
            let body = "";
            res.on("data", (chunk) => (body += chunk));
            res.on("end", () => {
                let parsed = body;
                try {
                    parsed = JSON.parse(body);
                } catch (_) {}
                resolve({ status: res.statusCode, data: parsed, headers: res.headers });
            });
        });
        req.on("error", reject);
        if (data) {
            req.write(typeof data === "string" ? data : JSON.stringify(data));
        }
        req.end();
    });
}

const testDbConfig = JSON.parse(
    fs.readFileSync(path.join(__dirname, "test_db_config.json"), "utf8")
);

async function main() {
    console.log("=== SECTION 2.A: STAFF APPROVAL & SESSION REVOCATION SECURITY TEST ===");

    const safety = await initSafetyGuard({
        expectedDbName: "rag_healthcare_test",
        expectedPort: 5001,
        dbConfig: testDbConfig
    });

    const pool = safety.pool;
    const tracker = safety.tracker;
    let passed = 0;
    let failed = 0;

    function assert(cond, name, details) {
        if (cond) {
            console.log(`[PASS] ${name}`);
            passed++;
        } else {
            console.error(`[FAIL] ${name}`);
            if (details) console.error("   Details:", details);
            failed++;
        }
    }

    try {
        const timestamp = Date.now();
        const testDoctorEmail = `test_doc_sec_${timestamp}@hospital.com`;
        const testDoctorPassword = "DoctorPassword123!";
        const hashedPw = await bcrypt.hash(testDoctorPassword, 10);

        // 1. Create a synthetic doctor account with staff_status = 'approved'
        const [docUserRes] = await pool.execute(
            `INSERT INTO users (full_name, email, password, role, staff_status) VALUES (?, ?, ?, 'doctor', 'approved')`,
            [`Dr. Sec Test ${timestamp}`, testDoctorEmail, hashedPw]
        );
        const docUserId = docUserRes.insertId;
        tracker.track("users", "user_id", docUserId);

        const [docRes] = await pool.execute(
            `INSERT INTO doctors (user_id, specialization, qualification, license_number) VALUES (?, 'Cardiology', 'MD', ?)`,
            [docUserId, `LIC-SEC-${timestamp}`]
        );
        const docDoctorId = docRes.insertId;
        tracker.track("doctors", "doctor_id", docDoctorId);

        // 2. Doctor logs in and obtains an active JWT session token
        const loginRes = await request({
            hostname: "localhost",
            port: 5001,
            path: "/api/auth/doctor/login",
            method: "POST",
            headers: { "Content-Type": "application/json" }
        }, { email: testDoctorEmail, password: testDoctorPassword });

        assert(loginRes.status === 200 && loginRes.data?.token, "Doctor successfully logs in and receives active JWT", loginRes.data);
        const doctorToken = loginRes.data?.token;

        // Verify active token can access privileged endpoint
        const accessCheck1 = await request({
            hostname: "localhost",
            port: 5001,
            path: "/api/doctor/patients",
            method: "GET",
            headers: { Authorization: `Bearer ${doctorToken}` }
        });
        assert(accessCheck1.status === 200, "Active doctor session accesses /api/doctor/patients successfully");

        // 3. Security Check A: Predictable operator secret fallback is disabled
        // Attempting to use the old hardcoded fallback "cdss_master_operator_key_2026" without OPERATOR_SECRET configured in env
        const fallbackSecretRes = await request({
            hostname: "localhost",
            port: 5001,
            path: `/api/auth/staff/${docUserId}/approval`,
            method: "PATCH",
            headers: {
                "Content-Type": "application/json",
                "x-operator-secret": "cdss_master_operator_key_2026"
            }
        }, { status: "suspended" });

        assert(fallbackSecretRes.status === 403, "Old hardcoded operator key fallback is rejected with 403 Forbidden", fallbackSecretRes.data);

        // 4. Security Check B: Unauthorized caller (no credentials or arbitrary token)
        const noAuthRes = await request({
            hostname: "localhost",
            port: 5001,
            path: `/api/auth/staff/${docUserId}/approval`,
            method: "PATCH",
            headers: { "Content-Type": "application/json" }
        }, { status: "suspended" });

        assert(noAuthRes.status === 403, "Unauthenticated request to staff approval endpoint is rejected with 403", noAuthRes.data);

        // 5. Security Check C: Self-approval is strictly prohibited
        const selfApprovalRes = await request({
            hostname: "localhost",
            port: 5001,
            path: `/api/auth/staff/${docUserId}/approval`,
            method: "PATCH",
            headers: {
                "Content-Type": "application/json",
                Authorization: `Bearer ${doctorToken}`
            }
        }, { status: "approved" });

        assert(selfApprovalRes.status === 403 && selfApprovalRes.data?.error === "SELF_APPROVAL_PROHIBITED",
            "Doctor self-approval attempt is rejected with 403 SELF_APPROVAL_PROHIBITED",
            selfApprovalRes.data
        );

        // 6. Security Check D: Authorized administrator / receptionist path
        // Login as approved receptionist
        const recLoginRes = await request({
            hostname: "localhost",
            port: 5001,
            path: "/api/auth/receptionist/login",
            method: "POST",
            headers: { "Content-Type": "application/json" }
        }, { email: "receptionist@gmail.com", password: "receptionist123" });

        assert(recLoginRes.status === 200 && recLoginRes.data?.token, "Authorized receptionist logs in", recLoginRes.data);
        const recToken = recLoginRes.data.token;

        // Revoke the test doctor's account
        const revokeRes = await request({
            hostname: "localhost",
            port: 5001,
            path: `/api/auth/staff/${docUserId}/approval`,
            method: "PATCH",
            headers: {
                "Content-Type": "application/json",
                Authorization: `Bearer ${recToken}`
            }
        }, { status: "revoked" });

        assert(revokeRes.status === 200 && revokeRes.data?.staff_status === "revoked",
            "Authorized receptionist revokes staff account to 'revoked'",
            revokeRes.data
        );

        // 7. Security Check E: Old-Session Rejection
        // The doctor still holds an active, unexpired JWT issued before revocation.
        // authMiddleware MUST dynamically check the database and reject the old session!
        const accessCheckAfterRevocation = await request({
            hostname: "localhost",
            port: 5001,
            path: "/api/doctor/patients",
            method: "GET",
            headers: { Authorization: `Bearer ${doctorToken}` }
        });

        assert(accessCheckAfterRevocation.status === 403 && accessCheckAfterRevocation.data?.error === "STAFF_REVOKED",
            "Old active session is rejected with HTTP 403 STAFF_REVOKED immediately after revocation",
            accessCheckAfterRevocation.data
        );

        // 8. Re-login attempt by revoked user must also be rejected
        const revokedLoginRes = await request({
            hostname: "localhost",
            port: 5001,
            path: "/api/auth/doctor/login",
            method: "POST",
            headers: { "Content-Type": "application/json" }
        }, { email: testDoctorEmail, password: testDoctorPassword });

        assert(revokedLoginRes.status === 403 && revokedLoginRes.data?.error === "STAFF_REVOKED",
            "Revoked doctor login is blocked with HTTP 403 STAFF_REVOKED",
            revokedLoginRes.data
        );

        console.log(`\n=== SECTION 2.A RESULTS: ${passed} PASSED, ${failed} FAILED ===`);
        if (failed > 0) {
            process.exitCode = 1;
        }
    } catch (err) {
        console.error("Test execution error:", err);
        process.exitCode = 1;
    } finally {
        if (safety) await safety.cleanup();
    }
}

main();
